"""
Daily sync pipeline for Greater Vancouver licensed daycares and BC $10 a Day centres.

Pulls live official & open datasets from:
1. BC Data Catalogue - Child Care Map Data (childcare_locations.csv)
2. BC Geographic Warehouse WFS (GSR_CHILD_CARE_PROVIDERS_SVW) - real contact emails,
   phones, addresses, and operating hours for 3,400+ Greater Vancouver facilities
3. Province of BC - $10 a Day ChildCareBC Centres Directory (10-a-day-centres-list)
4. OpenStreetMap Overpass (bundled cache + live refresh) - community-verified websites,
   phones, and emails
5. Verified Greater Vancouver Operator Directory - direct online waitlist/application portals

Merges curated parent-reviewed Richmond daycares, computes transparent pricing tiers and
10-point ratings, and persists the normalized snapshot locally and (optionally) to GCS.
"""

from __future__ import annotations

import csv
import html as html_lib
import io
import json
import logging
import os
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from daycare_rankings.config import PATH_CONFIG
from daycare_rankings.data import get_all_daycares
from daycare_rankings.operators import (
    CITY_CCRR_LINKS,
    derive_website_from_email,
    match_operator,
)

logger = logging.getLogger(__name__)

BC_CSV_URL = (
    "https://catalogue.data.gov.bc.ca/dataset/"
    "4cc207cc-ff03-44f8-8c5f-415af5224646/resource/"
    "9a9f14e1-03ea-4a11-936a-6e77b15eeb39/download/childcare_locations.csv"
)
BC_WFS_URL = (
    "https://openmaps.gov.bc.ca/geo/pub/wfs?"
    + urllib.parse.urlencode(
        {
            "service": "WFS",
            "version": "2.0.0",
            "request": "GetFeature",
            "typeNames": "pub:WHSE_IMAGERY_AND_BASE_MAPS.GSR_CHILD_CARE_PROVIDERS_SVW",
            "outputFormat": "application/json",
            "cql_filter": (
                "LATITUDE>=48.98 AND LATITUDE<=49.55 "
                "AND LONGITUDE>=-123.50 AND LONGITUDE<=-122.35"
            ),
            "propertyName": (
                "FACILITY_ID,SERVICE_TYPE_DESC,OCCUPANT_NAME,LOCALITY,"
                "PHYSICAL_ADDRESS,STREET_ADDRESS,ADDRESS_LINE_2,POSTAL_CODE,"
                "CONTACT_PHONE,CONTACT_EMAIL,WEBSITE_URL,LATITUDE,LONGITUDE,"
                "DESC_HOURS_OF_OPERATION,SRVC_UNDER36_IND,SRVC_30MOS_5YRS_IND,"
                "SRVC_LICPRE_IND,SRVC_OOS_KINDER_IND,SRVC_OOS_GR1_AGE12_IND,"
                "VACANCY_SRVC_UNDER36_IND,VACANCY_SRVC_30MOS_5YRS_IND,"
                "VACANCY_SRVC_LICPRE_IND,VACANCY_SRVC_OOS_GR1_AGE12_IND,"
                "VACANCY_LAST_UPDATE_DATE,IS_CCFRI_AUTH_IND,PROVIDE_MEALS_DESC,"
                "PROVIDE_PICKUP_DESC,ACCOMMODATE_SPECIAL_NEEDS_IND,"
                "ECE_CERTIFICATION_IND,ELF_PROGRAMMING_IND,HA_FAC_INSPEC_RPTS_URL,"
                "LANG_MANDARIN_IND,LANG_CANTONESE_IND,LANG_FRENCH_IND,"
                "LANG_PUNJABI_IND,LANG_SPANISH_IND,LANG_OTHER_IND"
            ),
        }
    )
)
BC_TEN_A_DAY_URL = (
    "https://www2.gov.bc.ca/gov/content/family-social-supports/"
    "caring-for-young-children/childcarebc-programs/"
    "10-a-day-childcarebc-centres/10-a-day-centres-list"
)
OSM_OVERPASS_URL = "https://overpass.kumi.systems/api/interpreter"
OSM_QUERY = (
    '[out:json][timeout:35];'
    '(nwr["amenity"~"childcare|kindergarten"](49.00,-123.45,49.48,-122.40););'
    'out center tags;'
)

DEFAULT_DATA_FILE = PATH_CONFIG.data_dir / "daycares_gv.json"
DEFAULT_OSM_CACHE = PATH_CONFIG.data_dir / "osm_gv_daycares.json"

# Canonical Metro Vancouver municipalities and aliases
METRO_VANCOUVER_ALIASES: Dict[str, str] = {
    "vancouver": "Vancouver",
    "north vancouver": "North Vancouver",
    "city of north vancouver": "North Vancouver",
    "district of north vancouver": "North Vancouver",
    "west vancouver": "West Vancouver",
    "burnaby": "Burnaby",
    "richmond": "Richmond",
    "surrey": "Surrey",
    "south surrey": "Surrey",
    "coquitlam": "Coquitlam",
    "port coquitlam": "Port Coquitlam",
    "port moody": "Port Moody",
    "new westminster": "New Westminster",
    "delta": "Delta",
    "north delta": "Delta",
    "tsawwassen": "Delta",
    "ladner": "Delta",
    "langley": "Langley",
    "langley city": "Langley",
    "langley township": "Langley",
    "township of langley": "Langley",
    "white rock": "White Rock",
    "maple ridge": "Maple Ridge",
    "pitt meadows": "Pitt Meadows",
    "anmore": "Anmore",
    "belcarra": "Belcarra",
    "bowen island": "Bowen Island",
    "lions bay": "Lions Bay",
}

AGE_GROUP_LABELS: Dict[str, str] = {
    "under_36": "Under 36 Months (Infant/Toddler)",
    "30mos_5yrs": "30 Months – 5 Years",
    "preschool": "Licensed Preschool",
    "kindergarten": "Kindergarten (OOS)",
    "school_age": "School Age (Gr 1–12)",
}

ORG_TYPE_RE = re.compile(
    r"\s*\((Not-for-Profit Society|Corporation/Limited Company|Sole Proprietor|"
    r"Indigenous Non-Profit Society|Indigenous Government|Municipality|Public/School Board|"
    r"Public Post-Secondary Institution|Board of Education|Health Authority|"
    r"Partnership|Public Body|Local Government|First Nations Government|"
    r"Co-operative|Charity|Non-Profit[^)]*)\)\s*$",
    re.IGNORECASE,
)

GENERIC_STOPWORDS = {
    "child", "care", "day", "early", "learning", "centre", "center", "academy",
    "preschool", "infant", "toddler", "kids", "children", "childrens", "services",
    "society", "group", "family", "program", "programs", "school", "out", "of",
    "the", "and", "for", "in", "at", "bc", "house", "club", "development",
    "education", "educational", "community", "limited", "ltd", "inc", "corp",
    "richmond", "vancouver", "burnaby", "surrey", "coquitlam", "delta", "langley",
}

CITY_CENTROIDS: Dict[str, Tuple[float, float]] = {
    "Vancouver": (49.2627, -123.1207),
    "Burnaby": (49.2488, -122.9805),
    "Richmond": (49.1666, -123.1336),
    "Surrey": (49.1913, -122.8490),
    "North Vancouver": (49.3200, -123.0724),
    "West Vancouver": (49.3270, -123.1662),
    "Coquitlam": (49.2838, -122.7932),
    "Port Coquitlam": (49.2625, -122.7811),
    "Port Moody": (49.2849, -122.8678),
    "New Westminster": (49.2057, -122.9110),
    "Delta": (49.0847, -123.0587),
    "Langley": (49.1044, -122.6604),
    "Maple Ridge": (49.2193, -122.5984),
    "Pitt Meadows": (49.2215, -122.6897),
    "White Rock": (49.0253, -122.8029),
    "Anmore": (49.3189, -122.8562),
    "Belcarra": (49.3167, -122.9278),
    "Bowen Island": (49.3833, -123.3667),
    "Lions Bay": (49.4586, -123.2361),
}


def canonicalize_city(city: str) -> Optional[str]:
    """Return canonical Metro Vancouver municipality name, or None if outside GV."""
    cleaned = re.sub(r"\s+", " ", (city or "").strip()).lower()
    return METRO_VANCOUVER_ALIASES.get(cleaned)


def normalize_name(name: str) -> str:
    """Normalize a facility name for fuzzy cross-source matching."""
    text = ORG_TYPE_RE.sub("", name or "").lower()
    text = text.replace("&", " and ")
    text = re.sub(r"['’`]", "", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    replacements = {
        "childcare": "child care",
        "daycare": "day care",
        "center": "centre",
        "cntre": "centre",
        "ctr": "centre",
        "st": "saint",
        "ltd": "",
        "inc": "",
    }
    tokens = []
    for tok in text.split():
        mapped = replacements.get(tok, tok)
        if mapped:
            tokens.extend(mapped.split())
    return " ".join(tokens)


def normalize_phone_digits(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits


def format_phone(phone: str) -> str:
    digits = normalize_phone_digits(phone)
    if len(digits) == 10:
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    return (phone or "").strip()


def clean_url(url: str) -> str:
    val = (url or "").strip()
    if not val:
        return ""
    if not val.startswith(("http://", "https://")):
        val = f"https://{val}"
    return val


def clean_email(email: str) -> str:
    val = (email or "").strip().lower()
    if "@" not in val or " " in val or "." not in val.split("@", 1)[1]:
        return ""
    return val


def clean_address(addr: str) -> str:
    text = re.sub(r"\s*,\s*,+", ", ", addr or "")
    text = re.sub(r"\s+", " ", text).strip(" ,")
    return text


def distinctive_tokens(norm_name: str) -> set[str]:
    return {tok for tok in norm_name.split() if tok not in GENERIC_STOPWORDS and len(tok) > 1}


def names_match_strict(norm_a: str, norm_b: str) -> bool:
    """Strict fuzzy match requiring distinctive token agreement (prevents false positives)."""
    if norm_a == norm_b:
        return True
    toks_a = distinctive_tokens(norm_a)
    toks_b = distinctive_tokens(norm_b)
    if not toks_a or not toks_b:
        return False
    inter = toks_a & toks_b
    if not inter:
        return False
    jaccard = len(inter) / len(toks_a | toks_b)
    if jaccard >= 0.75:
        return True
    if len(inter) >= 2 and (toks_a <= toks_b or toks_b <= toks_a):
        return True
    return False


def parse_ten_a_day_html(raw_html: str) -> List[Dict[str, Any]]:
    """Parse official Province of BC $10 a Day ChildCareBC Centres HTML tables."""
    entries: List[Dict[str, Any]] = []
    for table in re.findall(r"<table.*?</table>", raw_html, re.S | re.I):
        current_city = ""
        for tr in re.findall(r"<tr.*?</tr>", table, re.S | re.I):
            cells = [
                html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)))
                .replace("\xa0", " ")
                .strip()
                for c in re.findall(r"<t[hd].*?</t[hd]>", tr, re.S | re.I)
            ]
            if not cells or cells[0].lower() == "location":
                continue
            if len(cells) == 1:
                current_city = cells[0]
                continue
            if cells[0]:
                current_city = cells[0]
            facility_raw = cells[1] if len(cells) > 1 else ""
            spaces_raw = cells[2] if len(cells) > 2 else ""
            if not facility_raw:
                continue

            canonical_city = canonicalize_city(current_city)
            if not canonical_city:
                continue

            org_match = ORG_TYPE_RE.search(facility_raw)
            org_type = org_match.group(1).strip() if org_match else ""
            facility_name = ORG_TYPE_RE.sub("", facility_raw).strip()

            inferred_ages: List[str] = []
            spaces_lower = spaces_raw.lower()
            if "under 36" in spaces_lower or "infant" in spaces_lower:
                inferred_ages.append("under_36")
            if (
                "3-5" in spaces_lower
                or "3–5" in spaces_lower
                or "multi age" in spaces_lower
                or "family" in spaces_lower
            ):
                inferred_ages.append("30mos_5yrs")
            if "preschool" in spaces_lower:
                inferred_ages.append("preschool")
            if "school age" in spaces_lower:
                inferred_ages.append("school_age")

            entries.append(
                {
                    "city": canonical_city,
                    "raw_city": current_city,
                    "name": facility_name,
                    "norm_name": normalize_name(facility_name),
                    "org_type": org_type,
                    "spaces": re.sub(r"\s+", " ", spaces_raw).strip(),
                    "inferred_ages": inferred_ages,
                }
            )
    return entries


def parse_osm_json(osm_data: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extract normalized contact entries from an OpenStreetMap Overpass JSON response."""
    if not osm_data:
        return []
    out: List[Dict[str, Any]] = []
    for el in osm_data.get("elements", []):
        tags = el.get("tags") or {}
        name = (tags.get("name") or "").strip()
        if not name:
            continue
        website = clean_url(tags.get("website") or tags.get("contact:website") or "")
        phone = format_phone(tags.get("phone") or tags.get("contact:phone") or "")
        email = clean_email(tags.get("email") or tags.get("contact:email") or "")
        if not (website or phone or email):
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lng = el.get("lon") or (el.get("center") or {}).get("lon")
        out.append(
            {
                "name": name,
                "norm_name": normalize_name(name),
                "city": canonicalize_city(tags.get("addr:city") or ""),
                "phone": phone,
                "phone_digits": normalize_phone_digits(phone),
                "email": email,
                "website": website,
                "lat": float(lat) if lat is not None else None,
                "lng": float(lng) if lng is not None else None,
            }
        )
    return out


def _safe_float(value: Any) -> Optional[float]:
    try:
        if value is None or str(value).strip() == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_cost_range(cost_str: str) -> Tuple[int, int]:
    nums = [int(n.replace(",", "")) for n in re.findall(r"\$?(\d[\d,]*)", cost_str or "")]
    if not nums:
        return (750, 1000)
    if len(nums) == 1:
        return (nums[0], nums[0])
    return (min(nums), max(nums))


def _estimate_monthly_price(
    is_ten_a_day: bool,
    is_ccfri: bool,
    service_type: str,
    age_groups: List[str],
    curated_cost: Optional[str] = None,
) -> Tuple[int, int, str, str]:
    if is_ten_a_day:
        return (200, 200, "$200/mo ($10/day cap)", "official_10_a_day")
    if curated_cost:
        cmin, cmax = _parse_cost_range(curated_cost)
        return (cmin, cmax, f"{curated_cost}/mo", "curated")

    is_family = "family" in (service_type or "").lower()
    has_under36 = "under_36" in age_groups
    has_30_5 = "30mos_5yrs" in age_groups
    only_preschool = bool(age_groups) and set(age_groups) <= {"preschool"}
    only_school = bool(age_groups) and set(age_groups) <= {"kindergarten", "school_age"}

    if is_ccfri:
        if only_preschool:
            return (250, 450, "~$250–$450/mo (est. CCFRI)", "estimated_ccfri")
        if only_school:
            return (350, 550, "~$350–$550/mo (est. CCFRI)", "estimated_ccfri")
        if is_family:
            return (550, 800, "~$550–$800/mo (est. CCFRI)", "estimated_ccfri")
        if has_under36:
            return (650, 950, "~$650–$950/mo (est. CCFRI)", "estimated_ccfri")
        if has_30_5:
            return (550, 850, "~$550–$850/mo (est. CCFRI)", "estimated_ccfri")
        return (550, 900, "~$550–$900/mo (est. CCFRI)", "estimated_ccfri")

    if only_preschool:
        return (400, 700, "~$400–$700/mo (est.)", "estimated_standard")
    if only_school:
        return (500, 750, "~$500–$750/mo (est.)", "estimated_standard")
    if has_under36:
        return (1200, 1650, "~$1,200–$1,650/mo (est.)", "estimated_standard")
    return (950, 1400, "~$950–$1,400/mo (est.)", "estimated_standard")


def _compute_quality_score_10(record: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
    breakdown: Dict[str, float] = {"BC Licensed Base": 5.0}
    if record["is_ten_a_day"]:
        breakdown["$10 a Day ChildCareBC"] = 1.2
    elif record["is_ccfri"]:
        breakdown["CCFRI Fee Reduction"] = 0.7

    if record["ece_certified"]:
        breakdown["ECE Certified Staff"] = 1.0
    if record["elf_program"]:
        breakdown["BC Early Learning Framework"] = 0.8

    meals_val = (record.get("meals") or "").lower()
    if "included" in meals_val:
        breakdown["Meals Included"] = 0.6
    elif "extra" in meals_val:
        breakdown["Meals Offered"] = 0.3

    if record["special_needs"]:
        breakdown["Special Needs Support"] = 0.5

    if record["open_for_registration"]:
        breakdown["Open Spots Reported"] = 0.5
    elif record.get("vacancy_last_update"):
        breakdown["Updated Vacancy Status"] = 0.2

    pickup_val = (record.get("pickup") or "").lower()
    if "include" in pickup_val or "extra" in pickup_val or record["extended_hours"]:
        breakdown["Pickup / Extended Hours"] = 0.4

    if record.get("languages"):
        breakdown["Multilingual Care"] = 0.3

    total = round(min(sum(breakdown.values()), 9.5), 1)
    return total, breakdown


def _match_ten_a_day(
    city: str,
    norm_name: str,
    ten_by_city: Dict[str, List[Dict[str, Any]]],
    matched_ids: set[int],
) -> Optional[Dict[str, Any]]:
    candidates = ten_by_city.get(city, [])
    if not candidates:
        return None
    for entry in candidates:
        if id(entry) in matched_ids:
            continue
        if entry["norm_name"] == norm_name:
            matched_ids.add(id(entry))
            return entry
    for entry in candidates:
        if id(entry) in matched_ids:
            continue
        if names_match_strict(norm_name, entry["norm_name"]):
            matched_ids.add(id(entry))
            return entry
    return None


def _build_curated_lookup() -> List[Dict[str, Any]]:
    curated = []
    for dc in get_all_daycares():
        curated.append(
            {
                "rank": dc.rank,
                "name": dc.name,
                "norm_name": normalize_name(dc.name),
                "address": dc.address,
                "rating_5": dc.rating,
                "rating_10": round(dc.rating * 2.0, 1),
                "review_count": dc.num_reviews,
                "age_groups_text": [ag.value for ag in dc.age_groups],
                "curriculum": dc.curriculum.value,
                "monthly_cost_range": dc.monthly_cost_range,
                "website": dc.website,
                "pros": dc.pros,
                "cons": dc.cons,
                "special_features": dc.special_features,
                "why_ranked": dc.why_ranked.strip(),
            }
        )
    return curated


def _match_curated(
    city: str,
    norm_name: str,
    curated_list: List[Dict[str, Any]],
    used_ranks: set[int],
) -> Optional[Dict[str, Any]]:
    if city != "Richmond":
        return None
    for c in curated_list:
        if c["rank"] in used_ranks:
            continue
        if names_match_strict(norm_name, c["norm_name"]):
            used_ranks.add(c["rank"])
            return c
    return None


def _index_wfs(
    wfs_data: Optional[Dict[str, Any]],
) -> Tuple[
    Dict[Tuple[str, str], List[Dict[str, Any]]],
    Dict[Tuple[str, str], List[Dict[str, Any]]],
    List[Dict[str, Any]],
]:
    """Index BC WFS features by (city, norm_name) and (city, phone_digits)."""
    by_name: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    by_phone: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    all_gv: List[Dict[str, Any]] = []
    if not wfs_data:
        return by_name, by_phone, all_gv

    for feat in wfs_data.get("features", []):
        p = feat.get("properties") or {}
        city = canonicalize_city(p.get("LOCALITY") or "")
        name = re.sub(r"\s+", " ", (p.get("OCCUPANT_NAME") or "").strip())
        if not city or not name:
            continue
        norm = normalize_name(name)
        phone_digits = normalize_phone_digits(p.get("CONTACT_PHONE") or "")
        item = {
            "city": city,
            "raw_city": (p.get("LOCALITY") or "").strip(),
            "name": name,
            "norm_name": norm,
            "phone": format_phone(p.get("CONTACT_PHONE") or ""),
            "phone_digits": phone_digits,
            "email": clean_email(p.get("CONTACT_EMAIL") or ""),
            "website": clean_url(p.get("WEBSITE_URL") or ""),
            "address": clean_address(p.get("PHYSICAL_ADDRESS") or ""),
            "postal_code": (p.get("POSTAL_CODE") or "").strip(),
            "lat": _safe_float(p.get("LATITUDE")),
            "lng": _safe_float(p.get("LONGITUDE")),
            "hours": (p.get("DESC_HOURS_OF_OPERATION") or "").strip(),
            "props": p,
        }
        by_name.setdefault((city, norm), []).append(item)
        if phone_digits:
            by_phone.setdefault((city, phone_digits), []).append(item)
        all_gv.append(item)
    return by_name, by_phone, all_gv


def _match_wfs_for_record(
    city: str,
    norm_name: str,
    phone_digits: str,
    postal_code: str,
    wfs_by_name: Dict[Tuple[str, str], List[Dict[str, Any]]],
    wfs_by_phone: Dict[Tuple[str, str], List[Dict[str, Any]]],
    used_wfs: set[int],
) -> Optional[Dict[str, Any]]:
    matched: Optional[Dict[str, Any]] = None
    name_hits = wfs_by_name.get((city, norm_name), [])
    if name_hits:
        matched = name_hits[0]
        for h in name_hits:
            used_wfs.add(id(h))
        return matched
    if phone_digits:
        candidates = wfs_by_phone.get((city, phone_digits), [])
        postal_clean = (postal_code or "").replace(" ", "").upper()
        for cand in candidates:
            if id(cand) in used_wfs:
                continue
            cand_postal = (cand.get("postal_code") or "").replace(" ", "").upper()
            if (
                names_match_strict(norm_name, cand["norm_name"])
                or (postal_clean and cand_postal == postal_clean)
                or len(candidates) == 1
            ):
                matched = cand
                used_wfs.add(id(cand))
                # Also mark duplicate WFS rows with same city+norm_name as consumed
                for dup in wfs_by_name.get((city, cand["norm_name"]), []):
                    used_wfs.add(id(dup))
                return matched
    return None


def _match_osm_for_record(
    record: Dict[str, Any],
    norm_name: str,
    osm_by_name: Dict[str, List[Dict[str, Any]]],
    osm_by_phone: Dict[str, Dict[str, Any]],
    osm_list: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    pdig = normalize_phone_digits(record.get("phone") or "")
    if pdig and pdig in osm_by_phone:
        return osm_by_phone[pdig]

    rlat, rlng = record.get("lat"), record.get("lng")

    def _is_geographically_compatible(item: Dict[str, Any]) -> bool:
        if item["city"] and item["city"] != record["city"]:
            return False
        if rlat is not None and rlng is not None and item["lat"] is not None and item["lng"] is not None:
            return abs(rlat - item["lat"]) < 0.015 and abs(rlng - item["lng"]) < 0.02
        return True

    for item in osm_by_name.get(norm_name, []):
        if _is_geographically_compatible(item):
            return item

    for item in osm_list:
        if not _is_geographically_compatible(item):
            continue
        if names_match_strict(norm_name, item["norm_name"]):
            return item
        if (
            rlat is not None
            and rlng is not None
            and item["lat"] is not None
            and item["lng"] is not None
            and abs(rlat - item["lat"]) < 0.0006
            and abs(rlng - item["lng"]) < 0.0008
        ):
            if distinctive_tokens(norm_name) & distinctive_tokens(item["norm_name"]):
                return item
    return None


def _enrich_contacts_and_application(
    record: Dict[str, Any],
    osm_hit: Optional[Dict[str, Any]],
) -> None:
    """Attach verified official website, email, phone, and direct application/waitlist link."""
    # 1. Apply OpenStreetMap verified contacts if missing
    if osm_hit:
        if not record["website"] and osm_hit["website"]:
            record["website"] = osm_hit["website"]
            record["website_source"] = "osm"
        if not record["phone"] and osm_hit["phone"]:
            record["phone"] = osm_hit["phone"]
        if not record["email"] and osm_hit["email"]:
            record["email"] = osm_hit["email"]

    # 2. Match major Metro Vancouver multi-site operator
    op = match_operator(
        name=record["name"],
        city=record["city"],
        email=record.get("email", ""),
        org_type=record.get("org_type", ""),
    )
    if op:
        record["operator"] = op.name
        if not record["website"]:
            record["website"] = op.website
            record["website_source"] = "operator"
        if not record["phone"] and op.phone:
            record["phone"] = op.phone
        if not record["email"] and op.email:
            record["email"] = op.email

    # 3. Derive organization website from custom business email domain if still blank
    if not record["website"] and record.get("email"):
        derived = derive_website_from_email(record["email"])
        if derived:
            record["website"] = derived
            record["website_source"] = "email_domain"

    # 4. Build best Application / Waitlist link (apply_url, apply_label, apply_type)
    if op and op.apply_url:
        record["apply_url"] = op.apply_url
        record["apply_label"] = op.apply_label
        record["apply_type"] = "portal"
    elif record["website"] and record["website"] != BC_TEN_A_DAY_URL:
        record["apply_url"] = record["website"]
        record["apply_label"] = "Apply / Inquire on Official Site"
        record["apply_type"] = "website"
    elif record.get("email"):
        subject = urllib.parse.quote(f"Childcare Inquiry / Waitlist Application - {record['name']}")
        body = urllib.parse.quote(
            f"Hello {record['name']} team,\n\n"
            f"I found your centre in the Greater Vancouver Daycare Directory and would like to inquire "
            f"about current availability, waitlist registration, and monthly fees.\n\nThank you!"
        )
        record["apply_url"] = f"mailto:{record['email']}?subject={subject}&body={body}"
        record["apply_label"] = "Email to Apply / Join Waitlist"
        record["apply_type"] = "email"
    else:
        ccrr_url, ccrr_label = CITY_CCRR_LINKS.get(
            record["city"],
            (BC_TEN_A_DAY_URL, "BC Child Care Directory"),
        )
        record["apply_url"] = BC_TEN_A_DAY_URL if record["is_ten_a_day"] else ccrr_url
        record["apply_label"] = "BC $10/Day Info" if record["is_ten_a_day"] else f"Inquire via {ccrr_label}"
        record["apply_type"] = "referral"


def build_dataset_from_sources(
    csv_text: str,
    ten_a_day_html: str,
    wfs_data: Optional[Dict[str, Any]] = None,
    osm_data: Optional[Dict[str, Any]] = None,
    synced_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Merge BC CSV + BC WFS + Official $10/day HTML + OSM + Curated picks."""
    ten_entries = parse_ten_a_day_html(ten_a_day_html)
    ten_by_city: Dict[str, List[Dict[str, Any]]] = {}
    for entry in ten_entries:
        ten_by_city.setdefault(entry["city"], []).append(entry)

    wfs_by_name, wfs_by_phone, wfs_all_gv = _index_wfs(wfs_data)
    used_wfs_ids: set[int] = set()

    osm_list = parse_osm_json(osm_data)
    osm_by_name: Dict[str, List[Dict[str, Any]]] = {}
    for o in osm_list:
        osm_by_name.setdefault(o["norm_name"], []).append(o)
    osm_by_phone = {o["phone_digits"]: o for o in osm_list if o["phone_digits"]}

    curated_list = _build_curated_lookup()
    matched_ten_ids: set[int] = set()
    used_curated_ranks: set[int] = set()

    records: List[Dict[str, Any]] = []
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))

    for row in reader:
        if (row.get("IS_DUPLICATE") or "").strip().upper() == "Y":
            continue
        raw_city = (row.get("CITY") or "").strip()
        city = canonicalize_city(raw_city)
        if not city:
            continue

        name = re.sub(r"\s+", " ", (row.get("NAME") or "").strip())
        if not name:
            continue
        norm_name = normalize_name(name)
        phone_formatted = format_phone(row.get("PHONE") or "")
        phone_digits = normalize_phone_digits(phone_formatted)

        wfs_hit = _match_wfs_for_record(
            city,
            norm_name,
            phone_digits,
            (row.get("POSTAL_CODE") or "").strip(),
            wfs_by_name,
            wfs_by_phone,
            used_wfs_ids,
        )
        ten_match = _match_ten_a_day(city, norm_name, ten_by_city, matched_ten_ids)
        curated_match = _match_curated(city, norm_name, curated_list, used_curated_ranks)

        # Age groups
        age_groups: List[str] = []
        if row.get("SRVC_UNDER36_YN") == "Y":
            age_groups.append("under_36")
        if row.get("SRVC_30MOS_5YRS_YN") == "Y":
            age_groups.append("30mos_5yrs")
        if row.get("SRVC_LICPRE_YN") == "Y":
            age_groups.append("preschool")
        if row.get("SRVC_OOS_KINDER_YN") == "Y":
            age_groups.append("kindergarten")
        if row.get("SRVC_OOS_GR1_AGE12_YN") == "Y":
            age_groups.append("school_age")
        if not age_groups and ten_match:
            age_groups = list(ten_match["inferred_ages"])

        # Vacancies
        open_age_groups: List[str] = []
        if row.get("VACANCY_SRVC_UNDER36") == "Y":
            open_age_groups.append("under_36")
        if row.get("VACANCY_SRVC_30MOS_5YRS") == "Y":
            open_age_groups.append("30mos_5yrs")
        if row.get("VACANCY_SRVC_LICPRE") == "Y":
            open_age_groups.append("preschool")
        if row.get("VACANCY_SRVC_OOS_GR1_AGE12") == "Y":
            open_age_groups.append("school_age")
        open_for_registration = len(open_age_groups) > 0

        # Languages
        languages: List[str] = []
        for col, label in [
            ("LANG_MANDARIN_YN", "Mandarin"),
            ("LANG_CANTONESE_YN", "Cantonese"),
            ("LANG_FRENCH_YN", "French"),
            ("LANG_PUNJABI_YN", "Punjabi"),
            ("LANG_SPANISH_YN", "Spanish"),
            ("LANG_OTHER_YN", "Other"),
        ]:
            if row.get(col) == "Y":
                languages.append(label)

        # Address & Contacts
        addr_parts = [
            (row.get("ADDRESS_1") or "").strip(),
            (row.get("ADDRESS_2") or "").strip(),
        ]
        street = ", ".join(p for p in addr_parts if p)
        postal = (row.get("POSTAL_CODE") or "").strip() or (wfs_hit["postal_code"] if wfs_hit else "")
        full_address = clean_address(", ".join(p for p in [street, raw_city or city, "BC", postal] if p))
        if not full_address and wfs_hit:
            full_address = wfs_hit["address"]

        email = clean_email(row.get("EMAIL") or "") or (wfs_hit["email"] if wfs_hit else "")
        phone = phone_formatted or (wfs_hit["phone"] if wfs_hit else "")

        website = clean_url(row.get("WEBSITE") or "")
        website_source = "official" if website else ""
        if not website and wfs_hit and wfs_hit["website"]:
            website = wfs_hit["website"]
            website_source = "official"
        if not website and curated_match and curated_match.get("website"):
            website = clean_url(curated_match["website"])
            website_source = "official"

        hours = ""
        if wfs_hit and wfs_hit["hours"] and wfs_hit["hours"].lower() != "no opening hours":
            hours = wfs_hit["hours"]

        is_ten_a_day = ten_match is not None
        is_ccfri = (row.get("IS_CCFRI_AUTH") or "").strip().upper() == "Y" or is_ten_a_day
        service_type = (row.get("SERVICE_TYPE_CD") or "").strip() or "Licensed Child Care"
        meals = (row.get("PROVIDE_CD_MEALS") or "").strip()
        pickup = (row.get("PROVIDE_CD_PICKUP") or "").strip()
        extended_hours = (
            row.get("OP_EXT_WEEKDAY_BEFORE6AM_YN") == "Y"
            or row.get("OP_EXT_WEEKDAY_AFTER7PM_YN") == "Y"
            or row.get("OP_WEEKEND_YN") == "Y"
            or row.get("OP_OVERNIGHT_YN") == "Y"
        )

        price_min, price_max, price_display, price_source = _estimate_monthly_price(
            is_ten_a_day=is_ten_a_day,
            is_ccfri=is_ccfri,
            service_type=service_type,
            age_groups=age_groups,
            curated_cost=curated_match["monthly_cost_range"] if curated_match else None,
        )

        record: Dict[str, Any] = {
            "id": f"bc-{row.get('FAC_PARTY_ID') or len(records) + 1}",
            "name": name,
            "city": city,
            "community": raw_city if raw_city and raw_city != city else "",
            "address": full_address,
            "postal_code": postal,
            "lat": _safe_float(row.get("LATITUDE")) or (wfs_hit["lat"] if wfs_hit else None),
            "lng": _safe_float(row.get("LONGITUDE")) or (wfs_hit["lng"] if wfs_hit else None),
            "phone": phone,
            "email": email,
            "website": website,
            "website_source": website_source,
            "hours": hours,
            "service_type": service_type,
            "age_groups": age_groups,
            "is_ten_a_day": is_ten_a_day,
            "ten_a_day_spaces": ten_match["spaces"] if ten_match else "",
            "org_type": ten_match["org_type"] if ten_match else "",
            "is_ccfri": is_ccfri,
            "open_for_registration": open_for_registration,
            "open_age_groups": open_age_groups,
            "vacancy_last_update": (row.get("VACANCY_LAST_UPDATE") or "").strip(),
            "monthly_cost_min": price_min,
            "monthly_cost_max": price_max,
            "monthly_cost_display": price_display,
            "price_source": price_source,
            "languages": languages,
            "meals": meals,
            "pickup": pickup,
            "special_needs": row.get("ACCOMMODATE_SPECIAL_NEEDS") == "Y",
            "ece_certified": row.get("ECE_CERTIFICATION_YN") == "Y",
            "elf_program": row.get("ELF_PROGRAMMING_YN") == "Y",
            "aboriginal_program": row.get("ABORIGINAL_PROGRAMMING_YN") == "Y",
            "extended_hours": extended_hours,
            "inspection_url": (row.get("HA_FAC_INSPEC_RPTS") or "").strip(),
            "curated": curated_match is not None,
        }

        osm_hit = _match_osm_for_record(record, norm_name, osm_by_name, osm_by_phone, osm_list)
        _enrich_contacts_and_application(record, osm_hit)

        if curated_match:
            record["rating_10"] = curated_match["rating_10"]
            record["rating_source"] = "parent_reviews"
            record["review_count"] = curated_match["review_count"]
            record["score_breakdown"] = {
                f"Parent Rating ({curated_match['rating_5']}/5.0 ★ × 2)": curated_match["rating_10"]
            }
            record["curated_rank"] = curated_match["rank"]
            record["curriculum"] = curated_match["curriculum"]
            record["pros"] = curated_match["pros"]
            record["cons"] = curated_match["cons"]
            record["special_features"] = curated_match["special_features"]
            record["why_ranked"] = curated_match["why_ranked"]
        else:
            score_10, breakdown = _compute_quality_score_10(record)
            record["rating_10"] = score_10
            record["rating_source"] = "bc_quality_score"
            record["review_count"] = 0
            record["score_breakdown"] = breakdown

        records.append(record)

    # Add newer/additional GV facilities present in BC WFS but absent from CSV snapshot
    seen_wfs_keys: set[Tuple[str, str, str]] = set()
    for witem in wfs_all_gv:
        if id(witem) in used_wfs_ids:
            continue
        wkey = (witem["city"], witem["norm_name"], (witem["postal_code"] or "").replace(" ", "").upper())
        if wkey in seen_wfs_keys:
            continue
        seen_wfs_keys.add(wkey)
        p = witem["props"]
        city = witem["city"]
        name = witem["name"]
        norm_name = witem["norm_name"]
        ten_match = _match_ten_a_day(city, norm_name, ten_by_city, matched_ten_ids)
        curated_match = _match_curated(city, norm_name, curated_list, used_curated_ranks)

        age_groups = []
        if p.get("SRVC_UNDER36_IND") == "Y":
            age_groups.append("under_36")
        if p.get("SRVC_30MOS_5YRS_IND") == "Y":
            age_groups.append("30mos_5yrs")
        if p.get("SRVC_LICPRE_IND") == "Y":
            age_groups.append("preschool")
        if p.get("SRVC_OOS_KINDER_IND") == "Y":
            age_groups.append("kindergarten")
        if p.get("SRVC_OOS_GR1_AGE12_IND") == "Y":
            age_groups.append("school_age")
        if not age_groups and ten_match:
            age_groups = list(ten_match["inferred_ages"])

        open_age_groups = []
        if p.get("VACANCY_SRVC_UNDER36_IND") == "Y":
            open_age_groups.append("under_36")
        if p.get("VACANCY_SRVC_30MOS_5YRS_IND") == "Y":
            open_age_groups.append("30mos_5yrs")
        if p.get("VACANCY_SRVC_LICPRE_IND") == "Y":
            open_age_groups.append("preschool")
        if p.get("VACANCY_SRVC_OOS_GR1_AGE12_IND") == "Y":
            open_age_groups.append("school_age")

        languages = []
        for col, label in [
            ("LANG_MANDARIN_IND", "Mandarin"),
            ("LANG_CANTONESE_IND", "Cantonese"),
            ("LANG_FRENCH_IND", "French"),
            ("LANG_PUNJABI_IND", "Punjabi"),
            ("LANG_SPANISH_IND", "Spanish"),
            ("LANG_OTHER_IND", "Other"),
        ]:
            if p.get(col) == "Y":
                languages.append(label)

        is_ten_a_day = ten_match is not None
        is_ccfri = (p.get("IS_CCFRI_AUTH_IND") or "").upper() == "Y" or is_ten_a_day
        service_type = (p.get("SERVICE_TYPE_DESC") or "").strip() or "Licensed Child Care"
        website = witem["website"] or (clean_url(curated_match["website"]) if curated_match and curated_match.get("website") else "")
        website_source = "official" if website else ""

        pmin, pmax, pdisp, psrc = _estimate_monthly_price(
            is_ten_a_day=is_ten_a_day,
            is_ccfri=is_ccfri,
            service_type=service_type,
            age_groups=age_groups,
            curated_cost=curated_match["monthly_cost_range"] if curated_match else None,
        )
        vac_date = (p.get("VACANCY_LAST_UPDATE_DATE") or "")[:10]
        if len(vac_date) == 8 and vac_date.isdigit():
            vac_date = f"{vac_date[:4]}/{vac_date[4:6]}/{vac_date[6:8]}"

        record = {
            "id": f"wfs-{p.get('FACILITY_ID') or len(records) + 1}",
            "name": name,
            "city": city,
            "community": witem["raw_city"] if witem["raw_city"] and witem["raw_city"] != city else "",
            "address": witem["address"] or f"{city}, BC",
            "postal_code": witem["postal_code"],
            "lat": witem["lat"],
            "lng": witem["lng"],
            "phone": witem["phone"],
            "email": witem["email"],
            "website": website,
            "website_source": website_source,
            "hours": "" if witem["hours"].lower() == "no opening hours" else witem["hours"],
            "service_type": service_type,
            "age_groups": age_groups,
            "is_ten_a_day": is_ten_a_day,
            "ten_a_day_spaces": ten_match["spaces"] if ten_match else "",
            "org_type": ten_match["org_type"] if ten_match else "",
            "is_ccfri": is_ccfri,
            "open_for_registration": len(open_age_groups) > 0,
            "open_age_groups": open_age_groups,
            "vacancy_last_update": vac_date,
            "monthly_cost_min": pmin,
            "monthly_cost_max": pmax,
            "monthly_cost_display": pdisp,
            "price_source": psrc,
            "languages": languages,
            "meals": (p.get("PROVIDE_MEALS_DESC") or "").strip(),
            "pickup": (p.get("PROVIDE_PICKUP_DESC") or "").strip(),
            "special_needs": p.get("ACCOMMODATE_SPECIAL_NEEDS_IND") == "Y",
            "ece_certified": p.get("ECE_CERTIFICATION_IND") == "Y",
            "elf_program": p.get("ELF_PROGRAMMING_IND") == "Y",
            "aboriginal_program": False,
            "extended_hours": False,
            "inspection_url": (p.get("HA_FAC_INSPEC_RPTS_URL") or "").strip(),
            "curated": curated_match is not None,
        }
        osm_hit = _match_osm_for_record(record, norm_name, osm_by_name, osm_by_phone, osm_list)
        _enrich_contacts_and_application(record, osm_hit)

        if curated_match:
            record["rating_10"] = curated_match["rating_10"]
            record["rating_source"] = "parent_reviews"
            record["review_count"] = curated_match["review_count"]
            record["score_breakdown"] = {
                f"Parent Rating ({curated_match['rating_5']}/5.0 ★ × 2)": curated_match["rating_10"]
            }
            record["curated_rank"] = curated_match["rank"]
            record["curriculum"] = curated_match["curriculum"]
            record["pros"] = curated_match["pros"]
            record["cons"] = curated_match["cons"]
            record["special_features"] = curated_match["special_features"]
            record["why_ranked"] = curated_match["why_ranked"]
        else:
            score_10, breakdown = _compute_quality_score_10(record)
            record["rating_10"] = score_10
            record["rating_source"] = "bc_quality_score"
            record["review_count"] = 0
            record["score_breakdown"] = breakdown

        records.append(record)

    # Add remaining official $10 a Day centres not yet in CSV/WFS
    for idx, entry in enumerate(ten_entries):
        if id(entry) in matched_ten_ids:
            continue
        age_groups = list(entry["inferred_ages"])
        price_min, price_max, price_display, price_source = _estimate_monthly_price(
            is_ten_a_day=True,
            is_ccfri=True,
            service_type="Licensed Group",
            age_groups=age_groups,
        )
        centroid = CITY_CENTROIDS.get(entry["city"])
        lat = round(centroid[0] + ((idx % 11) - 5) * 0.0025, 6) if centroid else None
        lng = round(centroid[1] + (((idx // 11) % 11) - 5) * 0.0035, 6) if centroid else None
        record = {
            "id": f"tdad-{len(records) + 1}",
            "name": entry["name"],
            "city": entry["city"],
            "community": "",
            "address": f"{entry['city']}, BC (Official $10 a Day Site)",
            "postal_code": "",
            "lat": lat,
            "lng": lng,
            "coords_approximate": True,
            "phone": "",
            "email": "",
            "website": "",
            "website_source": "",
            "hours": "",
            "service_type": "Licensed Child Care ($10 a Day)",
            "age_groups": age_groups,
            "is_ten_a_day": True,
            "ten_a_day_spaces": entry["spaces"],
            "org_type": entry["org_type"],
            "is_ccfri": True,
            "open_for_registration": False,
            "open_age_groups": [],
            "vacancy_last_update": "",
            "monthly_cost_min": price_min,
            "monthly_cost_max": price_max,
            "monthly_cost_display": price_display,
            "price_source": price_source,
            "languages": [],
            "meals": "",
            "pickup": "",
            "special_needs": False,
            "ece_certified": True,
            "elf_program": False,
            "aboriginal_program": False,
            "extended_hours": False,
            "inspection_url": "",
            "curated": False,
        }
        osm_hit = _match_osm_for_record(record, entry["norm_name"], osm_by_name, osm_by_phone, osm_list)
        _enrich_contacts_and_application(record, osm_hit)
        score_10, breakdown = _compute_quality_score_10(record)
        record["rating_10"] = score_10
        record["rating_source"] = "bc_quality_score"
        record["review_count"] = 0
        record["score_breakdown"] = breakdown
        records.append(record)

    # Add any unmatched curated Richmond centres
    for c in curated_list:
        if c["rank"] in used_curated_ranks:
            continue
        inferred_ages = []
        for txt in c["age_groups_text"]:
            low = txt.lower()
            if ("0-18" in low or "18-36" in low) and "under_36" not in inferred_ages:
                inferred_ages.append("under_36")
            if "3-5" in low:
                inferred_ages.extend(["30mos_5yrs", "preschool"])
            if "5+" in low:
                inferred_ages.append("school_age")
        pmin, pmax, pdisp, psrc = _estimate_monthly_price(
            is_ten_a_day=False,
            is_ccfri=True,
            service_type="Licensed Child Care",
            age_groups=inferred_ages,
            curated_cost=c["monthly_cost_range"],
        )
        record = {
            "id": f"curated-{c['rank']}",
            "name": c["name"],
            "city": "Richmond",
            "community": "",
            "address": c["address"],
            "postal_code": "",
            "lat": None,
            "lng": None,
            "phone": "",
            "email": "",
            "website": clean_url(c["website"] or ""),
            "website_source": "official" if c["website"] else "",
            "hours": "",
            "service_type": "Licensed Child Care",
            "age_groups": inferred_ages,
            "is_ten_a_day": False,
            "ten_a_day_spaces": "",
            "org_type": "",
            "is_ccfri": True,
            "open_for_registration": False,
            "open_age_groups": [],
            "vacancy_last_update": "",
            "monthly_cost_min": pmin,
            "monthly_cost_max": pmax,
            "monthly_cost_display": pdisp,
            "price_source": psrc,
            "languages": [],
            "meals": "",
            "pickup": "",
            "special_needs": "inclusive" in c["curriculum"].lower(),
            "ece_certified": True,
            "elf_program": True,
            "aboriginal_program": False,
            "extended_hours": False,
            "inspection_url": "",
            "curated": True,
            "curated_rank": c["rank"],
            "curriculum": c["curriculum"],
            "pros": c["pros"],
            "cons": c["cons"],
            "special_features": c["special_features"],
            "why_ranked": c["why_ranked"],
            "rating_10": c["rating_10"],
            "rating_source": "parent_reviews",
            "review_count": c["review_count"],
            "score_breakdown": {
                f"Parent Rating ({c['rating_5']}/5.0 ★ × 2)": c["rating_10"]
            },
        }
        osm_hit = _match_osm_for_record(record, c["norm_name"], osm_by_name, osm_by_phone, osm_list)
        _enrich_contacts_and_application(record, osm_hit)
        records.append(record)

    records.sort(
        key=lambda r: (
            -r["rating_10"],
            not r["curated"],
            not r["is_ten_a_day"],
            not r["open_for_registration"],
            r["name"].lower(),
        )
    )

    city_counts = dict(sorted(Counter(r["city"] for r in records).items(), key=lambda kv: (-kv[1], kv[0])))
    now_iso = synced_at or datetime.now(timezone.utc).isoformat()

    return {
        "meta": {
            "synced_at": now_iso,
            "total_count": len(records),
            "ten_a_day_count": sum(1 for r in records if r["is_ten_a_day"]),
            "open_count": sum(1 for r in records if r["open_for_registration"]),
            "ccfri_count": sum(1 for r in records if r["is_ccfri"]),
            "curated_count": sum(1 for r in records if r["curated"]),
            "with_phone_count": sum(1 for r in records if r.get("phone")),
            "with_email_count": sum(1 for r in records if r.get("email")),
            "with_website_count": sum(1 for r in records if r.get("website")),
            "with_apply_count": sum(1 for r in records if r.get("apply_url")),
            "cities": city_counts,
            "sources": {
                "bc_catalogue_csv": BC_CSV_URL,
                "bc_wfs_api": "https://openmaps.gov.bc.ca/geo/pub/wfs",
                "bc_ten_a_day_list": BC_TEN_A_DAY_URL,
                "osm_overpass": OSM_OVERPASS_URL,
            },
        },
        "daycares": records,
    }


def _fetch_url_text(url: str, timeout: int = 45, data: Optional[bytes] = None) -> str:
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": "GreaterVancouverDaycareSync/2.0 (+https://vancouver-daycare.cloud.run)",
            "Accept": "application/json,text/html,text/csv,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _fetch_wfs_optional() -> Optional[Dict[str, Any]]:
    try:
        raw = _fetch_url_text(BC_WFS_URL, timeout=50)
        return json.loads(raw)
    except Exception as exc:
        logger.warning("BC WFS fetch skipped/failed (%s); continuing with CSV", exc)
        return None


def _fetch_osm_optional(cache_path: Path = DEFAULT_OSM_CACHE) -> Optional[Dict[str, Any]]:
    try:
        body = urllib.parse.urlencode({"data": OSM_QUERY}).encode("utf-8")
        raw = _fetch_url_text(OSM_OVERPASS_URL, timeout=30, data=body)
        parsed = json.loads(raw)
        if parsed.get("elements"):
            return parsed
    except Exception as exc:
        logger.info("Live OSM Overpass skipped (%s); falling back to cached OSM data", exc)
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def save_dataset_to_gcs(dataset: Dict[str, Any], bucket_name: str, blob_name: str = "daycares_gv.json") -> str:
    from google.cloud import storage  # type: ignore

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_name)
    payload = json.dumps(dataset, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    blob.cache_control = "public, max-age=300"
    blob.upload_from_string(payload, content_type="application/json; charset=utf-8")
    uri = f"gs://{bucket_name}/{blob_name}"
    logger.info("Uploaded %d bytes to %s", len(payload), uri)
    return uri


def load_dataset_from_gcs(bucket_name: str, blob_name: str = "daycares_gv.json") -> Optional[Dict[str, Any]]:
    try:
        from google.cloud import storage  # type: ignore

        client = storage.Client()
        blob = client.bucket(bucket_name).blob(blob_name)
        if not blob.exists():
            return None
        raw = blob.download_as_bytes()
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        logger.warning("Failed to load dataset from GCS bucket %s: %s", bucket_name, exc)
        return None


def save_dataset_locally(dataset: Dict[str, Any], path: Path = DEFAULT_DATA_FILE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(dataset, separators=(",", ":"), ensure_ascii=False)
    path.write_text(payload, encoding="utf-8")
    logger.info("Saved %d records to %s", dataset["meta"]["total_count"], path)
    return path


def run_sync(
    local_output: Path = DEFAULT_DATA_FILE,
    gcs_bucket: Optional[str] = None,
    gcs_blob: str = "daycares_gv.json",
    csv_path: Optional[Path] = None,
    ten_a_day_path: Optional[Path] = None,
    wfs_path: Optional[Path] = None,
    osm_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute end-to-end sync from official BC sources + OSM (or local files)."""
    started = time.monotonic()
    csv_text = csv_path.read_text(encoding="utf-8", errors="replace") if csv_path else _fetch_url_text(BC_CSV_URL)
    ten_html = (
        ten_a_day_path.read_text(encoding="utf-8", errors="replace")
        if ten_a_day_path
        else _fetch_url_text(BC_TEN_A_DAY_URL)
    )
    wfs_data = (
        json.loads(wfs_path.read_text(encoding="utf-8"))
        if wfs_path
        else _fetch_wfs_optional()
    )
    osm_data = (
        json.loads(osm_path.read_text(encoding="utf-8"))
        if osm_path
        else _fetch_osm_optional()
    )

    dataset = build_dataset_from_sources(
        csv_text=csv_text,
        ten_a_day_html=ten_html,
        wfs_data=wfs_data,
        osm_data=osm_data,
    )
    save_dataset_locally(dataset, local_output)

    bucket = gcs_bucket or os.environ.get("GCS_BUCKET", "").strip()
    gcs_uri = None
    if bucket:
        gcs_uri = save_dataset_to_gcs(dataset, bucket, gcs_blob)

    elapsed = round(time.monotonic() - started, 2)
    dataset["meta"]["sync_duration_sec"] = elapsed
    dataset["meta"]["gcs_uri"] = gcs_uri
    return dataset


def main() -> None:
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    parser = argparse.ArgumentParser(description="Sync Greater Vancouver BC daycare data")
    parser.add_argument("--output", type=Path, default=DEFAULT_DATA_FILE)
    parser.add_argument("--gcs-bucket", default=os.environ.get("GCS_BUCKET", ""))
    parser.add_argument("--gcs-blob", default=os.environ.get("GCS_BLOB", "daycares_gv.json"))
    parser.add_argument("--csv-file", type=Path, default=None)
    parser.add_argument("--ten-a-day-file", type=Path, default=None)
    parser.add_argument("--wfs-file", type=Path, default=None)
    parser.add_argument("--osm-file", type=Path, default=None)
    args = parser.parse_args()

    result = run_sync(
        local_output=args.output,
        gcs_bucket=args.gcs_bucket or None,
        gcs_blob=args.gcs_blob,
        csv_path=args.csv_file,
        ten_a_day_path=args.ten_a_day_file,
        wfs_path=args.wfs_file,
        osm_path=args.osm_file,
    )
    meta = result["meta"]
    print(
        json.dumps(
            {
                "status": "ok",
                "total_count": meta["total_count"],
                "ten_a_day_count": meta["ten_a_day_count"],
                "open_count": meta["open_count"],
                "with_phone_count": meta["with_phone_count"],
                "with_email_count": meta["with_email_count"],
                "with_website_count": meta["with_website_count"],
                "with_apply_count": meta["with_apply_count"],
                "synced_at": meta["synced_at"],
                "duration_sec": meta.get("sync_duration_sec"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
