"""
Daily sync pipeline for Greater Vancouver licensed daycares and BC $10 a Day centres.

Pulls live official datasets from:
1. BC Data Catalogue - Child Care Map Data (childcare_locations.csv)
2. Province of BC - $10 a Day ChildCareBC Centres Directory (10-a-day-centres-list)

Merges curated parent-reviewed Richmond daycares, computes transparent pricing
tiers and 10-point ratings, and persists the normalized snapshot to local disk
and (when configured) Google Cloud Storage.
"""

from __future__ import annotations

import csv
import difflib
import html as html_lib
import io
import json
import logging
import os
import re
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from daycare_rankings.config import PATH_CONFIG
from daycare_rankings.data import get_all_daycares

logger = logging.getLogger(__name__)

BC_CSV_URL = (
    "https://catalogue.data.gov.bc.ca/dataset/"
    "4cc207cc-ff03-44f8-8c5f-415af5224646/resource/"
    "9a9f14e1-03ea-4a11-936a-6e77b15eeb39/download/childcare_locations.csv"
)
BC_TEN_A_DAY_URL = (
    "https://www2.gov.bc.ca/gov/content/family-social-supports/"
    "caring-for-young-children/childcarebc-programs/"
    "10-a-day-childcarebc-centres/10-a-day-centres-list"
)

DEFAULT_DATA_FILE = PATH_CONFIG.data_dir / "daycares_gv.json"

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
    r"Indigenous Non-Profit Society|Municipality|Public/School Board|"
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

# Approximate municipality centroids for $10 a Day entries absent from BC CSV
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


def distinctive_tokens(norm_name: str) -> set[str]:
    """Return meaningful non-generic tokens from a normalized daycare name."""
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
    # High token Jaccard OR full subset with at least 2 distinctive words
    jaccard = len(inter) / len(toks_a | toks_b)
    if jaccard >= 0.75:
        return True
    if len(inter) >= 2 and (toks_a <= toks_b or toks_b <= toks_a):
        return True
    return False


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
            if "3-5" in spaces_lower or "3–5" in spaces_lower or "multi age" in spaces_lower or "family" in spaces_lower:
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


def _safe_float(value: Optional[str]) -> Optional[float]:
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
    """Return (min_cost, max_cost, display_string, price_source)."""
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

    # Non-CCFRI standard licensed estimates
    if only_preschool:
        return (400, 700, "~$400–$700/mo (est.)", "estimated_standard")
    if only_school:
        return (500, 750, "~$500–$750/mo (est.)", "estimated_standard")
    if has_under36:
        return (1200, 1650, "~$1,200–$1,650/mo (est.)", "estimated_standard")
    return (950, 1400, "~$950–$1,400/mo (est.)", "estimated_standard")


def _compute_quality_score_10(record: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
    """Compute a transparent 0-10 Program Quality Score from official BC attributes."""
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
    """Find best matching official $10 a Day entry for a CSV facility."""
    candidates = ten_by_city.get(city, [])
    if not candidates:
        return None

    # Pass 1: exact normalized name
    for entry in candidates:
        if id(entry) in matched_ids:
            continue
        if entry["norm_name"] == norm_name:
            matched_ids.add(id(entry))
            return entry

    # Pass 2: strict distinctive-token match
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


def build_dataset_from_sources(
    csv_text: str,
    ten_a_day_html: str,
    synced_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Parse raw BC CSV + $10 a Day HTML and build the normalized GV dataset."""
    ten_entries = parse_ten_a_day_html(ten_a_day_html)
    ten_by_city: Dict[str, List[Dict[str, Any]]] = {}
    for entry in ten_entries:
        ten_by_city.setdefault(entry["city"], []).append(entry)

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

        # Open for registration / vacancies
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

        # Address formatting
        addr_parts = [
            (row.get("ADDRESS_1") or "").strip(),
            (row.get("ADDRESS_2") or "").strip(),
        ]
        street = ", ".join(p for p in addr_parts if p)
        postal = (row.get("POSTAL_CODE") or "").strip()
        full_address = ", ".join(p for p in [street, raw_city or city, "BC", postal] if p)

        website = (row.get("WEBSITE") or "").strip()
        if website and not website.startswith(("http://", "https://")):
            website = f"https://{website}"
        if not website and curated_match and curated_match.get("website"):
            website = curated_match["website"]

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
            "lat": _safe_float(row.get("LATITUDE")),
            "lng": _safe_float(row.get("LONGITUDE")),
            "phone": (row.get("PHONE") or "").strip(),
            "website": website,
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

    # Add any unmatched official $10 a Day centres so 100% of GV $10 a Day sites are represented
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
            "website": BC_TEN_A_DAY_URL,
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
        score_10, breakdown = _compute_quality_score_10(record)
        record["rating_10"] = score_10
        record["rating_source"] = "bc_quality_score"
        record["review_count"] = 0
        record["score_breakdown"] = breakdown
        records.append(record)

    # Add any unmatched curated Richmond centres from yuanxuxu/daycare
    for c in curated_list:
        if c["rank"] in used_curated_ranks:
            continue
        inferred_ages: List[str] = []
        for txt in c["age_groups_text"]:
            low = txt.lower()
            if "0-18" in low or "18-36" in low:
                if "under_36" not in inferred_ages:
                    inferred_ages.append("under_36")
            if "3-5" in low:
                inferred_ages.append("30mos_5yrs")
                inferred_ages.append("preschool")
            if "5+" in low:
                inferred_ages.append("school_age")
        pmin, pmax, pdisp, psrc = _estimate_monthly_price(
            is_ten_a_day=False,
            is_ccfri=True,
            service_type="Licensed Child Care",
            age_groups=inferred_ages,
            curated_cost=c["monthly_cost_range"],
        )
        records.append(
            {
                "id": f"curated-{c['rank']}",
                "name": c["name"],
                "city": "Richmond",
                "community": "",
                "address": c["address"],
                "postal_code": "",
                "lat": None,
                "lng": None,
                "phone": "",
                "website": c["website"] or "",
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
        )

    # Sort: highest rating (/10) desc, $10 a day first, open spots first, name asc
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
            "cities": city_counts,
            "sources": {
                "bc_catalogue_csv": BC_CSV_URL,
                "bc_ten_a_day_list": BC_TEN_A_DAY_URL,
            },
        },
        "daycares": records,
    }


def _fetch_url_text(url: str, timeout: int = 45) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "GreaterVancouverDaycareSync/1.0 (+https://vancouver-daycare.cloud.run)",
            "Accept": "text/html,text/csv,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def save_dataset_to_gcs(dataset: Dict[str, Any], bucket_name: str, blob_name: str = "daycares_gv.json") -> str:
    """Persist JSON dataset to Google Cloud Storage."""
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
    """Load JSON dataset from Google Cloud Storage if present."""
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
    """Save JSON dataset to local filesystem."""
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
) -> Dict[str, Any]:
    """Execute end-to-end sync from official BC sources (or local files for testing)."""
    started = time.monotonic()
    csv_text = csv_path.read_text(encoding="utf-8", errors="replace") if csv_path else _fetch_url_text(BC_CSV_URL)
    ten_html = (
        ten_a_day_path.read_text(encoding="utf-8", errors="replace")
        if ten_a_day_path
        else _fetch_url_text(BC_TEN_A_DAY_URL)
    )

    dataset = build_dataset_from_sources(csv_text=csv_text, ten_a_day_html=ten_html)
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
    """CLI entry point for manual or scheduled sync execution."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    parser = argparse.ArgumentParser(description="Sync Greater Vancouver BC daycare data")
    parser.add_argument("--output", type=Path, default=DEFAULT_DATA_FILE)
    parser.add_argument("--gcs-bucket", default=os.environ.get("GCS_BUCKET", ""))
    parser.add_argument("--gcs-blob", default=os.environ.get("GCS_BLOB", "daycares_gv.json"))
    parser.add_argument("--csv-file", type=Path, default=None, help="Optional local CSV file")
    parser.add_argument("--ten-a-day-file", type=Path, default=None, help="Optional local $10/day HTML")
    args = parser.parse_args()

    result = run_sync(
        local_output=args.output,
        gcs_bucket=args.gcs_bucket or None,
        gcs_blob=args.gcs_blob,
        csv_path=args.csv_file,
        ten_a_day_path=args.ten_a_day_file,
    )
    meta = result["meta"]
    print(
        json.dumps(
            {
                "status": "ok",
                "total_count": meta["total_count"],
                "ten_a_day_count": meta["ten_a_day_count"],
                "open_count": meta["open_count"],
                "ccfri_count": meta["ccfri_count"],
                "synced_at": meta["synced_at"],
                "duration_sec": meta.get("sync_duration_sec"),
                "gcs_uri": meta.get("gcs_uri"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
