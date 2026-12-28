"""
Production FastAPI web application for Greater Vancouver Daycare Finder.

Serves:
- Interactive bilingual (EN / 中文) web UI from web/
- GET  /api/health    Health & dataset freshness status
- GET  /api/daycares  Gzipped Greater Vancouver daycare dataset + server-side filter support
- POST /api/sync      Protected daily sync trigger for Google Cloud Scheduler (5 AM PST)
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from daycare_rankings.config import PATH_CONFIG
from daycare_rankings.sync import (
    DEFAULT_DATA_FILE,
    load_dataset_from_gcs,
    run_sync,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

GCS_BUCKET = os.environ.get("GCS_BUCKET", "").strip()
GCS_BLOB = os.environ.get("GCS_BLOB", "daycares_gv.json").strip()
SYNC_TOKEN = os.environ.get("SYNC_TOKEN", "").strip()
CACHE_TTL_SEC = int(os.environ.get("CACHE_TTL_SEC", "300"))
DATA_FILE = Path(os.environ.get("DAYCARE_DATA_FILE", str(DEFAULT_DATA_FILE)))
WEB_DIR = PATH_CONFIG.web_dir

app = FastAPI(title="Greater Vancouver Daycare Explorer", version="2.0.0")
app.add_middleware(GZipMiddleware, minimum_size=512)

_cache_lock = threading.Lock()
_cached_dataset: Optional[Dict[str, Any]] = None
_cache_loaded_at: float = 0.0
_storage_source: str = "unloaded"


def _load_dataset(force_reload: bool = False) -> Dict[str, Any]:
    """Load dataset from GCS (preferred in Cloud Run) or bundled local JSON cache."""
    global _cached_dataset, _cache_loaded_at, _storage_source

    now = time.monotonic()
    with _cache_lock:
        if (
            not force_reload
            and _cached_dataset is not None
            and (now - _cache_loaded_at) < CACHE_TTL_SEC
        ):
            return _cached_dataset

        dataset: Optional[Dict[str, Any]] = None
        source = "none"

        if GCS_BUCKET:
            dataset = load_dataset_from_gcs(GCS_BUCKET, GCS_BLOB)
            if dataset is not None:
                source = f"gcs://{GCS_BUCKET}/{GCS_BLOB}"

        if dataset is None and DATA_FILE.exists():
            dataset = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            source = str(DATA_FILE)

        if dataset is None:
            logger.info("No cached dataset found; running initial live sync from BC Gov")
            dataset = run_sync(local_output=DATA_FILE, gcs_bucket=GCS_BUCKET or None, gcs_blob=GCS_BLOB)
            source = f"live_sync ({GCS_BUCKET or DATA_FILE})"

        _cached_dataset = dataset
        _cache_loaded_at = now
        _storage_source = source
        return dataset


def filter_daycares(
    items: List[Dict[str, Any]],
    city: Optional[str] = None,
    age: Optional[str] = None,
    ten_a_day: Optional[bool] = None,
    open_only: Optional[bool] = None,
    ccfri_only: Optional[bool] = None,
    curated_only: Optional[bool] = None,
    max_price: Optional[int] = None,
    min_rating: Optional[float] = None,
    q: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Filter daycare records by user criteria."""
    results = items
    if city and city.lower() != "all":
        c_low = city.lower()
        results = [r for r in results if r["city"].lower() == c_low]
    if age and age.lower() != "all":
        results = [r for r in results if age in (r.get("age_groups") or [])]
    if ten_a_day:
        results = [r for r in results if r.get("is_ten_a_day")]
    if open_only:
        results = [r for r in results if r.get("open_for_registration")]
    if ccfri_only:
        results = [r for r in results if r.get("is_ccfri")]
    if curated_only:
        results = [r for r in results if r.get("curated")]
    if max_price is not None:
        results = [r for r in results if r.get("monthly_cost_min", 99999) <= max_price]
    if min_rating is not None:
        results = [r for r in results if r.get("rating_10", 0.0) >= min_rating]
    if q:
        ql = q.strip().lower()
        if ql:
            results = [
                r
                for r in results
                if ql in r.get("name", "").lower()
                or ql in r.get("address", "").lower()
                or ql in r.get("city", "").lower()
                or ql in r.get("postal_code", "").lower()
            ]
    return results


@app.get("/api/health")
def health() -> Dict[str, Any]:
    """Health check and data freshness summary."""
    dataset = _load_dataset()
    meta = dataset.get("meta", {})
    return {
        "status": "ok",
        "storage_source": _storage_source,
        "synced_at": meta.get("synced_at"),
        "total_count": meta.get("total_count", 0),
        "ten_a_day_count": meta.get("ten_a_day_count", 0),
        "open_count": meta.get("open_count", 0),
    }


@app.get("/api/daycares")
def get_daycares(
    city: Optional[str] = Query(default=None),
    age: Optional[str] = Query(default=None),
    ten_a_day: Optional[bool] = Query(default=None),
    open_only: Optional[bool] = Query(default=None),
    ccfri_only: Optional[bool] = Query(default=None),
    curated_only: Optional[bool] = Query(default=None),
    max_price: Optional[int] = Query(default=None, ge=0),
    min_rating: Optional[float] = Query(default=None, ge=0.0, le=10.0),
    q: Optional[str] = Query(default=None),
) -> JSONResponse:
    """Return Greater Vancouver daycares (optionally filtered)."""
    dataset = _load_dataset()
    filtered = filter_daycares(
        dataset["daycares"],
        city=city,
        age=age,
        ten_a_day=ten_a_day,
        open_only=open_only,
        ccfri_only=ccfri_only,
        curated_only=curated_only,
        max_price=max_price,
        min_rating=min_rating,
        q=q,
    )
    return JSONResponse(
        content={"meta": dataset["meta"], "filtered_count": len(filtered), "daycares": filtered},
        headers={"Cache-Control": "public, max-age=300"},
    )


@app.post("/api/sync")
def trigger_sync(
    request: Request,
    x_sync_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """
    Trigger a fresh pull from BC Data Catalogue and BC $10 a Day directory.

    Invoked daily at 5:00 AM America/Vancouver by Google Cloud Scheduler.
    Protected by X-Sync-Token header when SYNC_TOKEN is configured.
    """
    global _cached_dataset, _cache_loaded_at, _storage_source

    if SYNC_TOKEN:
        provided = (x_sync_token or "").strip()
        if not provided or not hmac.compare_digest(provided, SYNC_TOKEN):
            raise HTTPException(status_code=403, detail="Invalid or missing X-Sync-Token")

    logger.info("Starting scheduled/manual BC daycare data sync (remote=%s)", request.client)
    try:
        dataset = run_sync(
            local_output=DATA_FILE,
            gcs_bucket=GCS_BUCKET or None,
            gcs_blob=GCS_BLOB,
        )
    except Exception as exc:
        logger.exception("Sync failed")
        raise HTTPException(status_code=502, detail=f"BC data sync failed: {exc}") from exc

    with _cache_lock:
        _cached_dataset = dataset
        _cache_loaded_at = time.monotonic()
        _storage_source = f"gcs://{GCS_BUCKET}/{GCS_BLOB}" if GCS_BUCKET else str(DATA_FILE)

    meta = dataset["meta"]
    return {
        "status": "synced",
        "synced_at": meta["synced_at"],
        "total_count": meta["total_count"],
        "ten_a_day_count": meta["ten_a_day_count"],
        "open_count": meta["open_count"],
        "ccfri_count": meta["ccfri_count"],
        "duration_sec": meta.get("sync_duration_sec"),
        "gcs_uri": meta.get("gcs_uri"),
    }


@app.get("/")
def serve_index() -> FileResponse:
    """Serve the main single-page web UI."""
    return FileResponse(WEB_DIR / "index.html")


# Serve static frontend assets (CSS, JS)
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="static")


def main() -> None:
    """Run Uvicorn server locally or on Cloud Run."""
    import uvicorn

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run("daycare_rankings.webapp:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
