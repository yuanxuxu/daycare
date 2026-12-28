"""Tests for the Greater Vancouver BC data sync pipeline and FastAPI web app."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from daycare_rankings.sync import (
    build_dataset_from_sources,
    canonicalize_city,
    parse_ten_a_day_html,
)
from daycare_rankings.webapp import app, filter_daycares

SAMPLE_CSV = """FAC_PARTY_ID,SERVICE_TYPE_CD,NAME,ADDRESS_1,ADDRESS_2,CITY,POSTAL_CODE,LATITUDE,LONGITUDE,PHONE,WEBSITE,EMAIL,OP_WEEKDAY_YN,OP_WEEKEND_YN,OP_STAT_HOLIDAY_YN,OP_OVERNIGHT_YN,OP_EXT_WEEKDAY_BEFORE6AM_YN,OP_EXT_WEEKDAY_AFTER7PM_YN,SRVC_UNDER36_YN,SRVC_30MOS_5YRS_YN,SRVC_LICPRE_YN,SRVC_OOS_KINDER_YN,SRVC_OOS_GR1_AGE12_YN,LANG_CANTONESE_YN,LANG_PUNJABI_YN,LANG_MANDARIN_YN,LANG_FRENCH_YN,LANG_SPANISH_YN,LANG_OTHER_YN,PROVIDE_CD_MEALS,PROVIDE_CD_PICKUP,PRESCHOOL_MORNING_YN,PRESCHOOL_MIDDAY_YN,PRESCHOOL_AFTERNOON_YN,ABORIGINAL_PROGRAMMING_YN,ACCOMMODATE_SPECIAL_NEEDS,ECE_CERTIFICATION_YN,ELF_PROGRAMMING_YN,VACANCY_SRVC_UNDER36,VACANCY_SRVC_30MOS_5YRS,VACANCY_SRVC_LICPRE,VACANCY_SRVC_OOS_GR1_AGE12,VACANCY_LAST_UPDATE,HA_FAC_INSPEC_RPTS,IS_INCOMPLETE_IND,IS_CCFRI_AUTH,IS_DUPLICATE
101,Licensed Group,Sunshine Early Learning Centre,123 Main St,,Vancouver,V6B 1A1,49.2827,-123.1207,604-555-0101,example.ca,,Y,N,N,N,N,N,Y,Y,N,N,N,N,N,Y,N,N,N,Included in fee,Not offered,N,N,N,N,Y,Y,Y,Y,N,N,N,2026/12/01,https://inspections.vcha.ca/ChildCare/Table,N,Y,N
102,Licensed Family,Maple Family Daycare,456 Oak Ave,,Burnaby,V5H 2B2,49.2488,-122.9805,604-555-0102,,,Y,N,N,N,N,N,N,Y,N,N,N,N,N,N,N,N,N,Not offered,Not offered,N,N,N,N,N,N,N,N,N,N,N,,https://healthspace.ca,N,Y,N
103,Licensed Group,Victoria Island Care,789 Douglas St,,Victoria,V8W 2B5,48.4284,-123.3656,250-555-0103,,,Y,N,N,N,N,N,Y,Y,N,N,N,N,N,N,N,N,N,Not offered,Not offered,N,N,N,N,N,Y,N,Y,N,N,N,2026/12/01,,N,Y,N
104,Licensed Group,Duplicate Row,123 Main St,,Vancouver,V6B 1A1,49.2827,-123.1207,604-555-0101,,,Y,N,N,N,N,N,Y,N,N,N,N,N,N,N,N,N,N,Not offered,Not offered,N,N,N,N,N,N,N,N,N,N,N,,,N,Y,Y
"""

SAMPLE_10_A_DAY_HTML = """
<table>
  <tr><th>Location</th><th>Facility</th><th>Spaces</th></tr>
  <tr><td>Vancouver</td></tr>
  <tr><td>&nbsp;</td><td>Sunshine Early Learning Centre (Not-for-Profit Society)</td><td>12 (Under 36 Months) 25 (Age 3-5 Years)</td></tr>
  <tr><td>Surrey</td></tr>
  <tr><td>&nbsp;</td><td>Surrey Community Kids Hub (Not-for-Profit Society)</td><td>20 (Age 3-5 Years)</td></tr>
  <tr><td>Victoria</td></tr>
  <tr><td>&nbsp;</td><td>Victoria Only Care (Not-for-Profit Society)</td><td>15 (Age 3-5 Years)</td></tr>
</table>
"""


def test_canonicalize_city():
    assert canonicalize_city("Vancouver") == "Vancouver"
    assert canonicalize_city("tsawwassen") == "Delta"
    assert canonicalize_city("South Surrey") == "Surrey"
    assert canonicalize_city("Victoria") is None


def test_parse_ten_a_day_html_filters_gv_only():
    entries = parse_ten_a_day_html(SAMPLE_10_A_DAY_HTML)
    cities = {e["city"] for e in entries}
    assert cities == {"Vancouver", "Surrey"}
    assert len(entries) == 2


def test_build_dataset_merges_sources_and_scores_out_of_10():
    dataset = build_dataset_from_sources(SAMPLE_CSV, SAMPLE_10_A_DAY_HTML, synced_at="2026-12-27T13:00:00Z")
    daycares = dataset["daycares"]
    by_name = {d["name"]: d for d in daycares}

    # Victoria and duplicate row excluded
    assert "Victoria Island Care" not in by_name
    assert "Duplicate Row" not in by_name

    # Matched $10 a Day centre gets $200/mo cap + open registration + <= 10.0 rating
    sunshine = by_name["Sunshine Early Learning Centre"]
    assert sunshine["is_ten_a_day"] is True
    assert sunshine["monthly_cost_min"] == 200
    assert sunshine["monthly_cost_max"] == 200
    assert sunshine["open_for_registration"] is True
    assert "under_36" in sunshine["open_age_groups"]
    assert 0.0 <= sunshine["rating_10"] <= 10.0

    # Unmatched GV $10 a Day centre is still preserved
    assert "Surrey Community Kids Hub" in by_name
    assert by_name["Surrey Community Kids Hub"]["is_ten_a_day"] is True

    # All ratings capped at 10.0
    assert all(0.0 <= d["rating_10"] <= 10.0 for d in daycares)


def test_filter_daycares():
    dataset = build_dataset_from_sources(SAMPLE_CSV, SAMPLE_10_A_DAY_HTML)
    items = dataset["daycares"]

    ten_only = filter_daycares(items, ten_a_day=True)
    assert all(d["is_ten_a_day"] for d in ten_only)
    assert len(ten_only) == 2

    open_only = filter_daycares(items, open_only=True)
    assert len(open_only) == 1
    assert open_only[0]["name"] == "Sunshine Early Learning Centre"

    cheap_only = filter_daycares(items, max_price=250)
    assert all(d["monthly_cost_min"] <= 250 for d in cheap_only)

    high_rated = filter_daycares(items, min_rating=9.0)
    assert all(d["rating_10"] >= 9.0 for d in high_rated)


def test_fastapi_endpoints():
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert body["total_count"] > 1000
    assert body["ten_a_day_count"] >= 150

    r_list = client.get("/api/daycares?city=Vancouver&ten_a_day=true&max_price=200")
    assert r_list.status_code == 200
    data = r_list.json()
    assert data["filtered_count"] > 50
    assert all(d["city"] == "Vancouver" and d["is_ten_a_day"] for d in data["daycares"])

    r_root = client.get("/")
    assert r_root.status_code == 200
    assert "Greater Vancouver" in r_root.text


def test_cloud_server_endpoints_and_daily_sync_check():
    import io
    from datetime import datetime, timezone

    from daycare_rankings.cloud_server import (
        DaycareHandler,
        _load_dataset,
        _needs_daily_sync,
    )

    ds = _load_dataset()
    assert ds["meta"]["total_count"] > 1000
    assert _needs_daily_sync({"meta": {"synced_at": "2020-01-01T00:00:00+00:00"}}) is True
    assert _needs_daily_sync({"meta": {"synced_at": datetime.now(timezone.utc).isoformat()}}) is False

    # Exercise DaycareHandler in-memory without binding a TCP socket
    def run_get(path: str) -> tuple[int, bytes]:
        captured: dict[str, object] = {}

        class FakeHandler(DaycareHandler):
            def __init__(self) -> None:
                self.path = path
                self.headers = {"Accept-Encoding": "identity"}
                self.wfile = io.BytesIO()
                self._status = 0

            def send_response(self, code: int, message=None) -> None:
                self._status = code

            def send_header(self, keyword: str, value: str) -> None:
                pass

            def end_headers(self) -> None:
                pass

        h = FakeHandler()
        h.do_GET()
        captured["status"] = h._status
        return h._status, h.wfile.getvalue()

    status, body = run_get("/api/health")
    assert status == 200
    health = json.loads(body.decode("utf-8"))
    assert health["status"] == "ok"
    assert health["ten_a_day_count"] >= 150

    status, body = run_get("/api/daycares?city=Richmond&open_only=true&min_rating=7.0")
    assert status == 200
    payload = json.loads(body.decode("utf-8"))
    assert payload["filtered_count"] > 0
    assert all(
        d["city"] == "Richmond" and d["open_for_registration"] and d["rating_10"] >= 7.0
        for d in payload["daycares"]
    )

    status, body = run_get("/")
    assert status == 200
    assert b"Greater Vancouver" in body


def test_contacts_websites_and_application_links_populated():
    data_path = Path(__file__).parent.parent / "data" / "daycares_gv.json"
    dataset = json.loads(data_path.read_text(encoding="utf-8"))
    meta = dataset["meta"]
    rows = dataset["daycares"]

    assert meta["with_phone_count"] >= 3000
    assert meta["with_email_count"] >= 3000
    assert meta["with_website_count"] >= 1000
    assert meta["with_apply_count"] == len(rows)

    # Verify UBC and VSOCC $10/day centres get verified operator portals
    ubc_rows = [r for r in rows if "UBC" in r.get("operator", "")]
    assert len(ubc_rows) >= 15
    assert all(r["apply_url"].startswith("https://childcare.ubc.ca") for r in ubc_rows)
    assert all(r["email"] for r in ubc_rows)

    # Verify every record has an application link
    assert all(r.get("apply_url") and r.get("apply_label") for r in rows)



