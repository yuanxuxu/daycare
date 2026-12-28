"""
Zero-dependency production HTTP server for Google Cloud Run (Starter Tier & Standard).

Uses only the Python standard library (plus optional google-cloud-storage if GCS_BUCKET
is configured), so it deploys cleanly with `gcloud alpha run deploy --no-build` from
any OS architecture without compiled wheels.

Features:
- Serves bilingual web UI from web/
- GET  /api/health    Health & dataset freshness status
- GET  /api/daycares  Gzipped Greater Vancouver daycare dataset + filter query params
- POST /api/sync      Protected refresh trigger (for Cloud Scheduler / GitHub Actions)
- Built-in automatic daily refresh after 5:00 AM America/Vancouver (PST/PDT)
"""

from __future__ import annotations

import gzip
import hmac
import json
import logging
import mimetypes
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from daycare_rankings.config import PATH_CONFIG
from daycare_rankings.sync import (
    DEFAULT_DATA_FILE,
    load_dataset_from_gcs,
    run_sync,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

VANCOUVER_TZ = ZoneInfo("America/Vancouver")
GCS_BUCKET = os.environ.get("GCS_BUCKET", "").strip()
GCS_BLOB = os.environ.get("GCS_BLOB", "daycares_gv.json").strip()
SYNC_TOKEN = os.environ.get("SYNC_TOKEN", "").strip()
AUTO_DAILY_SYNC = os.environ.get("AUTO_DAILY_SYNC", "true").lower() not in ("0", "false", "no")
DATA_FILE = Path(os.environ.get("DAYCARE_DATA_FILE", str(DEFAULT_DATA_FILE)))
WEB_DIR = PATH_CONFIG.web_dir

_state_lock = threading.Lock()
_sync_in_progress = False
_cached_dataset: Optional[Dict[str, Any]] = None
_cached_full_json: Optional[bytes] = None
_cached_full_gzip: Optional[bytes] = None
_storage_source: str = "unloaded"


def _set_cache(dataset: Dict[str, Any], source: str) -> None:
    global _cached_dataset, _cached_full_json, _cached_full_gzip, _storage_source
    payload_obj = {
        "meta": dataset["meta"],
        "filtered_count": len(dataset["daycares"]),
        "daycares": dataset["daycares"],
    }
    raw = json.dumps(payload_obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    gz = gzip.compress(raw, compresslevel=6)
    with _state_lock:
        _cached_dataset = dataset
        _cached_full_json = raw
        _cached_full_gzip = gz
        _storage_source = source


def _load_dataset() -> Dict[str, Any]:
    with _state_lock:
        if _cached_dataset is not None:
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

    _set_cache(dataset, source)
    return dataset


def _most_recent_5am_vancouver(now_utc: Optional[datetime] = None) -> datetime:
    """Return the most recent 5:00 AM America/Vancouver timestamp (UTC-aware)."""
    now_local = (now_utc or datetime.now(timezone.utc)).astimezone(VANCOUVER_TZ)
    today_5am = now_local.replace(hour=5, minute=0, second=0, microsecond=0)
    if now_local < today_5am:
        today_5am -= timedelta(days=1)
    return today_5am.astimezone(timezone.utc)


def _needs_daily_sync(dataset: Dict[str, Any]) -> bool:
    synced_str = (dataset.get("meta") or {}).get("synced_at")
    if not synced_str:
        return True
    try:
        synced_dt = datetime.fromisoformat(synced_str.replace("Z", "+00:00"))
        if synced_dt.tzinfo is None:
            synced_dt = synced_dt.replace(tzinfo=timezone.utc)
        return synced_dt < _most_recent_5am_vancouver()
    except ValueError:
        return True


def _run_background_sync(reason: str) -> None:
    global _sync_in_progress
    with _state_lock:
        if _sync_in_progress:
            return
        _sync_in_progress = True
    try:
        logger.info("Starting BC daycare sync (%s)", reason)
        out_path = Path("/tmp/daycares_gv.json") if not os.access(DATA_FILE.parent, os.W_OK) else DATA_FILE
        dataset = run_sync(local_output=out_path, gcs_bucket=GCS_BUCKET or None, gcs_blob=GCS_BLOB)
        source = f"gcs://{GCS_BUCKET}/{GCS_BLOB}" if GCS_BUCKET else str(out_path)
        _set_cache(dataset, source)
        logger.info("BC daycare sync finished: %d records", dataset["meta"]["total_count"])
    except Exception:
        logger.exception("Background BC daycare sync failed")
    finally:
        with _state_lock:
            _sync_in_progress = False


def _maybe_trigger_daily_sync(dataset: Dict[str, Any]) -> None:
    if not AUTO_DAILY_SYNC:
        return
    if _needs_daily_sync(dataset):
        threading.Thread(
            target=_run_background_sync,
            args=("auto_daily_5am_pst",),
            daemon=True,
        ).start()


def _scheduler_loop() -> None:
    """Keep data fresh every day at 5:00 AM America/Vancouver while container stays warm."""
    while True:
        try:
            now_local = datetime.now(VANCOUVER_TZ)
            next_5am = now_local.replace(hour=5, minute=0, second=5, microsecond=0)
            if now_local >= next_5am:
                next_5am += timedelta(days=1)
            sleep_sec = max(10.0, (next_5am - now_local).total_seconds())
            time.sleep(min(sleep_sec, 3600.0))
            ds = _load_dataset()
            if _needs_daily_sync(ds):
                _run_background_sync("daily_5am_pst_timer")
        except Exception:
            logger.exception("Daily scheduler loop error")
            time.sleep(300.0)


def filter_daycares(
    items: List[Dict[str, Any]],
    city: Optional[str] = None,
    age: Optional[str] = None,
    ten_a_day: bool = False,
    open_only: bool = False,
    ccfri_only: bool = False,
    curated_only: bool = False,
    max_price: Optional[int] = None,
    min_rating: Optional[float] = None,
    q: Optional[str] = None,
) -> List[Dict[str, Any]]:
    results = items
    if city and city.lower() != "all":
        cl = city.lower()
        results = [r for r in results if r["city"].lower() == cl]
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


def _bool_param(qs: Dict[str, List[str]], key: str) -> bool:
    vals = qs.get(key)
    return bool(vals and vals[0].lower() in ("1", "true", "yes"))


class DaycareHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        logger.info("%s - %s", self.address_string(), format % args)

    def _send_bytes(
        self,
        body: bytes,
        status: int = 200,
        content_type: str = "application/json; charset=utf-8",
        cache_control: str = "public, max-age=300",
        already_gzipped: bool = False,
    ) -> None:
        accept_enc = self.headers.get("Accept-Encoding", "")
        use_gzip = "gzip" in accept_enc.lower()
        payload = body
        gzipped = False
        if already_gzipped and use_gzip:
            gzipped = True
        elif already_gzipped and not use_gzip:
            payload = gzip.decompress(body)
        elif use_gzip and len(body) > 512:
            payload = gzip.compress(body, compresslevel=6)
            gzipped = True

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", cache_control)
        if gzipped:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, obj: Any, status: int = 200, cache_control: str = "no-cache") -> None:
        raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self._send_bytes(raw, status=status, cache_control=cache_control)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            ds = _load_dataset()
            _maybe_trigger_daily_sync(ds)
            meta = ds.get("meta", {})
            self._send_json(
                {
                    "status": "ok",
                    "storage_source": _storage_source,
                    "auto_daily_sync_5am_pst": AUTO_DAILY_SYNC,
                    "synced_at": meta.get("synced_at"),
                    "total_count": meta.get("total_count", 0),
                    "ten_a_day_count": meta.get("ten_a_day_count", 0),
                    "open_count": meta.get("open_count", 0),
                }
            )
            return

        if path == "/api/daycares":
            ds = _load_dataset()
            _maybe_trigger_daily_sync(ds)
            qs = parse_qs(parsed.query)
            if not qs:
                with _state_lock:
                    gz = _cached_full_gzip
                    raw = _cached_full_json
                if gz is not None and "gzip" in self.headers.get("Accept-Encoding", "").lower():
                    self._send_bytes(gz, already_gzipped=True)
                    return
                if raw is not None:
                    self._send_bytes(raw)
                    return

            max_price = int(qs["max_price"][0]) if "max_price" in qs else None
            min_rating = float(qs["min_rating"][0]) if "min_rating" in qs else None
            filtered = filter_daycares(
                ds["daycares"],
                city=qs.get("city", [None])[0],
                age=qs.get("age", [None])[0],
                ten_a_day=_bool_param(qs, "ten_a_day"),
                open_only=_bool_param(qs, "open_only"),
                ccfri_only=_bool_param(qs, "ccfri_only"),
                curated_only=_bool_param(qs, "curated_only"),
                max_price=max_price,
                min_rating=min_rating,
                q=qs.get("q", [None])[0],
            )
            self._send_json(
                {"meta": ds["meta"], "filtered_count": len(filtered), "daycares": filtered},
                cache_control="public, max-age=300",
            )
            return

        # Static files from web/
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (WEB_DIR / rel).resolve()
        try:
            target.relative_to(WEB_DIR.resolve())
        except ValueError:
            self._send_json({"error": "Forbidden"}, status=403)
            return

        if not target.is_file():
            self._send_json({"error": "Not found"}, status=404)
            return

        ctype, _ = mimetypes.guess_type(str(target))
        if ctype is None:
            ctype = "application/octet-stream"
        elif ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype = f"{ctype}; charset=utf-8"

        cache_hdr = "no-cache" if target.name == "index.html" else "public, max-age=3600"
        self._send_bytes(target.read_bytes(), content_type=ctype, cache_control=cache_hdr)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/sync":
            self._send_json({"error": "Not found"}, status=404)
            return

        if SYNC_TOKEN:
            provided = (self.headers.get("X-Sync-Token") or "").strip()
            if not provided or not hmac.compare_digest(provided, SYNC_TOKEN):
                self._send_json({"error": "Invalid or missing X-Sync-Token"}, status=403)
                return

        try:
            out_path = Path("/tmp/daycares_gv.json") if not os.access(DATA_FILE.parent, os.W_OK) else DATA_FILE
            ds = run_sync(local_output=out_path, gcs_bucket=GCS_BUCKET or None, gcs_blob=GCS_BLOB)
            source = f"gcs://{GCS_BUCKET}/{GCS_BLOB}" if GCS_BUCKET else str(out_path)
            _set_cache(ds, source)
            meta = ds["meta"]
            self._send_json(
                {
                    "status": "synced",
                    "synced_at": meta["synced_at"],
                    "total_count": meta["total_count"],
                    "ten_a_day_count": meta["ten_a_day_count"],
                    "open_count": meta["open_count"],
                    "ccfri_count": meta["ccfri_count"],
                    "duration_sec": meta.get("sync_duration_sec"),
                    "gcs_uri": meta.get("gcs_uri"),
                }
            )
        except Exception as exc:
            logger.exception("Manual/scheduled sync failed")
            self._send_json({"error": f"BC data sync failed: {exc}"}, status=502)


def main() -> None:
    _load_dataset()
    if AUTO_DAILY_SYNC:
        threading.Thread(target=_scheduler_loop, daemon=True).start()

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer((host, port), DaycareHandler)
    logger.info("Greater Vancouver Daycare Explorer listening on http://%s:%d", host, port)
    server.serve_forever()


if __name__ == "__main__":
    main()
