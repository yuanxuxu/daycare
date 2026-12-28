"""
Verified official websites, contacts, and online waitlist/application portals
for major Greater Vancouver multi-site child care operators, plus email-domain
classification helpers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class OperatorInfo:
    name: str
    website: str
    apply_url: str
    apply_label: str = "Online Waitlist / Application"
    phone: str = ""
    email: str = ""


# Major Greater Vancouver operators indexed by canonical email domain
OPERATOR_BY_DOMAIN: Dict[str, OperatorInfo] = {
    "bc.ymca.ca": OperatorInfo(
        name="YMCA BC",
        website="https://www.ymcabc.ca/child-care",
        apply_url="https://www.ymcabc.ca/child-care",
        apply_label="YMCA Child Care Registration",
        phone="604-939-9622",
        email="childcare@gv.ymca.ca",
    ),
    "gv.ymca.ca": OperatorInfo(
        name="YMCA BC",
        website="https://www.ymcabc.ca/child-care",
        apply_url="https://www.ymcabc.ca/child-care",
        apply_label="YMCA Child Care Registration",
        phone="604-939-9622",
        email="childcare@gv.ymca.ca",
    ),
    "ubc.ca": OperatorInfo(
        name="UBC Child Care Services",
        website="https://childcare.ubc.ca/",
        apply_url="https://childcare.ubc.ca/admissions/how-to-apply/",
        apply_label="UBC Online Waitlist Application",
        phone="604-822-5343",
        email="childcare@housing.ubc.ca",
    ),
    "housing.ubc.ca": OperatorInfo(
        name="UBC Child Care Services",
        website="https://childcare.ubc.ca/",
        apply_url="https://childcare.ubc.ca/admissions/how-to-apply/",
        apply_label="UBC Online Waitlist Application",
        phone="604-822-5343",
        email="childcare@housing.ubc.ca",
    ),
    "vsocc.org": OperatorInfo(
        name="VSOCC (Vancouver Society of Children's Centres)",
        website="https://www.vsocc.org/",
        apply_url="https://www.vsocc.org/waitlist-enrollment-fees/",
        apply_label="VSOCC Waitlist & Enrollment",
        phone="604-718-6555",
        email="info@vsocc.org",
    ),
    "sfu.ca": OperatorInfo(
        name="SFU Childcare Society",
        website="https://www.sfu.ca/childcare.html",
        apply_url="https://www.sfu.ca/childcare/waitlist.html",
        apply_label="SFU Childcare Waitlist",
        phone="778-782-4569",
        email="ccsinfo@sfu.ca",
    ),
    "sfuchildcare.ca": OperatorInfo(
        name="SFU Childcare Society",
        website="https://www.sfu.ca/childcare.html",
        apply_url="https://www.sfu.ca/childcare/waitlist.html",
        apply_label="SFU Childcare Waitlist",
        phone="778-782-4569",
        email="ccsinfo@sfu.ca",
    ),
    "capilanou.ca": OperatorInfo(
        name="Capilano University Children's Centre",
        website="https://www.capilanou.ca/student-life/campus-community/childrens-centre/",
        apply_url="https://www.capilanou.ca/student-life/campus-community/childrens-centre/",
        apply_label="Capilano U Waitlist Application",
        phone="604-984-4950",
        email="sarasutherland@capilanou.ca",
    ),
    "cefa.ca": OperatorInfo(
        name="CEFA Early Learning",
        website="https://cefa.ca/",
        apply_url="https://cefa.ca/cefa-find-a-school/",
        apply_label="CEFA School Application",
    ),
    "kidsandcompany.com": OperatorInfo(
        name="Kids & Company",
        website="https://kidsandcompany.com/",
        apply_url="https://kidsandcompany.com/",
        apply_label="Kids & Company Registration",
    ),
    "windandtide.com": OperatorInfo(
        name="Wind & Tide",
        website="https://www.windandtide.com/",
        apply_url="https://parents.windandtide.com/",
        apply_label="Wind & Tide Parent Portal",
    ),
    "willowbraechildcare.com": OperatorInfo(
        name="Willowbrae Childcare Academy",
        website="https://willowbraechildcare.com/",
        apply_url="https://willowbraechildcare.com/",
        apply_label="Willowbrae Enrollment Request",
    ),
    "beehavenkids.com": OperatorInfo(
        name="Bee Haven Childcare",
        website="https://beehavenkids.com/",
        apply_url="https://beehavenkids.com/",
        apply_label="Bee Haven Registration",
    ),
    "rothewood.com": OperatorInfo(
        name="Rothewood Academy",
        website="https://rothewood.com/",
        apply_url="https://rothewood.com/",
        apply_label="Rothewood Academy Inquiry",
    ),
    "nsnh.bc.ca": OperatorInfo(
        name="North Shore Neighbourhood House",
        website="https://www.nsnh.bc.ca/child-care/",
        apply_url="https://www.nsnh.bc.ca/child-care/",
        apply_label="NSNH Childcare Application",
        phone="604-987-8138",
        email="frontdesk@nsnh.bc.ca",
    ),
    "burnabynh.ca": OperatorInfo(
        name="Burnaby Neighbourhood House",
        website="https://burnabynh.ca/",
        apply_url="https://burnabynh.ca/",
        apply_label="Burnaby NH Childcare Inquiry",
        phone="604-431-0400",
        email="receptiona@burnabynh.ca",
    ),
    "cnh.bc.ca": OperatorInfo(
        name="Collingwood Neighbourhood House",
        website="https://www.cnh.bc.ca/",
        apply_url="https://www.cnh.bc.ca/",
        apply_label="Collingwood NH Waitlist",
        phone="604-435-0323",
        email="collingwoodchildcare@cnh.bc.ca",
    ),
    "froghollow.bc.ca": OperatorInfo(
        name="Frog Hollow Neighbourhood House",
        website="https://www.froghollow.bc.ca/",
        apply_url="https://www.froghollow.bc.ca/",
        apply_label="Frog Hollow Waitlist Form",
        phone="604-251-1225",
        email="contact@froghollow.bc.ca",
    ),
    "kiwassa.ca": OperatorInfo(
        name="Kiwassa Neighbourhood House",
        website="https://www.kiwassa.ca/",
        apply_url="https://www.kiwassa.ca/",
        apply_label="Kiwassa Waitlist Form",
        phone="604-254-5401",
        email="childcare@kiwassa.ca",
    ),
    "kitshouse.org": OperatorInfo(
        name="Kitsilano Neighbourhood House",
        website="https://www.kitshouse.org/",
        apply_url="https://www.kitshouse.org/",
        apply_label="Kits House Childcare Info",
    ),
    "alexhouse.net": OperatorInfo(
        name="Alexandra Neighbourhood House",
        website="https://www.alexhouse.net/",
        apply_url="https://www.alexhouse.net/",
        apply_label="Alex House Childcare Info",
    ),
    "anhbc.org": OperatorInfo(
        name="Association of Neighbourhood Houses BC",
        website="https://anhbc.org/",
        apply_url="https://anhbc.org/",
        apply_label="ANHBC Childcare Info",
    ),
    "purposesociety.org": OperatorInfo(
        name="Lower Mainland Purpose Society",
        website="https://purposesociety.org/",
        apply_url="https://purposesociety.org/",
        apply_label="Purpose Society Childcare",
    ),
    "twigandowl.ca": OperatorInfo(
        name="Twig and Owl",
        website="https://twigandowl.ca/",
        apply_url="https://twigandowl.ca/",
        apply_label="Twig & Owl Registration",
    ),
    "academicsprek.com": OperatorInfo(
        name="Academics PreKindergarten",
        website="https://academicsprek.com/",
        apply_url="https://academicsprek.com/",
        apply_label="Academics PreK Registration",
    ),
    "vancouver.ca": OperatorInfo(
        name="City of Vancouver / Park Board",
        website="https://vancouver.ca/people-programs/child-care.aspx",
        apply_url="https://vancouver.ca/people-programs/child-care.aspx",
        apply_label="City of Vancouver Child Care",
    ),
    "richmond.ca": OperatorInfo(
        name="City of Richmond Child Care",
        website="https://www.richmond.ca/parks-recreation/child-care.htm",
        apply_url="https://www.richmond.ca/parks-recreation/child-care.htm",
        apply_label="City of Richmond Child Care",
    ),
    "surrey.ca": OperatorInfo(
        name="City of Surrey Child Care",
        website="https://www.surrey.ca/activities-parks-recreation",
        apply_url="https://www.surrey.ca/activities-parks-recreation",
        apply_label="City of Surrey Registration",
    ),
}

# Known VSOCC downtown Vancouver $10 a Day centre names
VSOCC_SITE_KEYWORDS = (
    "atelier children",
    "bayshore gardens children",
    "charleson children",
    "coal harbour",
    "international village children",
    "library square children",
    "quayside children",
    "sapphire children",
    "sea star children",
    "the junction children",
    "the mark children",
    "waterfront children",
    "west village children",
    "yaletown",
    "creekside",
    "elsie roy",
    "florence nightingale",
)

# Regional Child Care Resource & Referral (CCRR) hubs for fallback directory links
CITY_CCRR_LINKS: Dict[str, Tuple[str, str]] = {
    "Vancouver": ("https://www.wstcoast.org/choosing-child-care", "Westcoast CCRR (Vancouver)"),
    "Richmond": ("https://www.rcrg.org/WhatWeDo/RichmondChildCareResourceReferral", "Richmond CCRR"),
    "Burnaby": ("https://www.ymcabc.ca/child-care/child-care-resource-and-referral", "YMCA CCRR (Burnaby/New West)"),
    "New Westminster": ("https://www.ymcabc.ca/child-care/child-care-resource-and-referral", "YMCA CCRR (Burnaby/New West)"),
    "Coquitlam": ("https://www.ymcabc.ca/child-care/child-care-resource-and-referral", "YMCA CCRR (Tri-Cities)"),
    "Port Coquitlam": ("https://www.ymcabc.ca/child-care/child-care-resource-and-referral", "YMCA CCRR (Tri-Cities)"),
    "Port Moody": ("https://www.ymcabc.ca/child-care/child-care-resource-and-referral", "YMCA CCRR (Tri-Cities)"),
    "Anmore": ("https://www.ymcabc.ca/child-care/child-care-resource-and-referral", "YMCA CCRR (Tri-Cities)"),
    "Belcarra": ("https://www.ymcabc.ca/child-care/child-care-resource-and-referral", "YMCA CCRR (Tri-Cities)"),
    "North Vancouver": ("https://www.nscr.ca/child-care-resource-and-referral/", "North Shore CCRR"),
    "West Vancouver": ("https://www.nscr.ca/child-care-resource-and-referral/", "North Shore CCRR"),
    "Bowen Island": ("https://www.nscr.ca/child-care-resource-and-referral/", "North Shore CCRR"),
    "Lions Bay": ("https://www.nscr.ca/child-care-resource-and-referral/", "North Shore CCRR"),
    "Surrey": ("https://www.options.bc.ca/program/child-care-resource-and-referral", "Surrey / Delta / White Rock CCRR"),
    "Delta": ("https://www.options.bc.ca/program/child-care-resource-and-referral", "Surrey / Delta / White Rock CCRR"),
    "White Rock": ("https://www.options.bc.ca/program/child-care-resource-and-referral", "Surrey / Delta / White Rock CCRR"),
    "Langley": ("https://www.lcss.ca/programs-services/child-care-resource-referral/", "Langley CCRR"),
    "Maple Ridge": ("https://www.comservice.bc.ca/programs-services/child-care-resource-referral", "Maple Ridge / Pitt Meadows CCRR"),
    "Pitt Meadows": ("https://www.comservice.bc.ca/programs-services/child-care-resource-referral", "Maple Ridge / Pitt Meadows CCRR"),
}

# Consumer / ISP email domains that should NOT be treated as an official daycare website
PERSONAL_EMAIL_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "yahoo.ca",
    "ymail.com",
    "hotmail.com",
    "hotmail.ca",
    "outlook.com",
    "outlook.ca",
    "live.com",
    "live.ca",
    "msn.com",
    "icloud.com",
    "me.com",
    "mac.com",
    "shaw.ca",
    "telus.net",
    "telus.com",
    "rogers.com",
    "bell.net",
    "sympatico.ca",
    "aol.com",
    "protonmail.com",
    "proton.me",
    "mail.com",
    "gmx.com",
    "qq.com",
    "163.com",
    "126.com",
    "sina.com",
    "foxmail.com",
    "naver.com",
    "daum.net",
    "hanmail.net",
    "comcast.net",
    "sbcglobal.net",
    "fastmail.com",
    "zoho.com",
    "hey.com",
    "eastlink.ca",
    "dccnet.com",
    "uniserve.com",
    "novuscom.net",
}


def extract_email_domain(email: str) -> str:
    """Return lowercased domain from an email address, or empty string."""
    cleaned = (email or "").strip().lower()
    if "@" not in cleaned or " " in cleaned:
        return ""
    domain = cleaned.split("@", 1)[1].strip(".")
    return domain if "." in domain else ""


def match_operator(
    name: str,
    city: str,
    email: str = "",
    org_type: str = "",
) -> Optional[OperatorInfo]:
    """Identify a verified Greater Vancouver multi-site operator."""
    domain = extract_email_domain(email)
    if domain:
        if domain in OPERATOR_BY_DOMAIN:
            return OPERATOR_BY_DOMAIN[domain]
        # Subdomain match (e.g., housing.ubc.ca -> ubc.ca)
        parts = domain.split(".")
        if len(parts) >= 3:
            parent = ".".join(parts[-2:])
            if parent in OPERATOR_BY_DOMAIN:
                return OPERATOR_BY_DOMAIN[parent]

    low_name = (name or "").lower()
    low_org = (org_type or "").lower()

    if "ymca" in low_name or "seasong child care" in low_name:
        return OPERATOR_BY_DOMAIN["bc.ymca.ca"]
    if "ubc" in low_name or (city == "Vancouver" and "post-secondary" in low_org):
        return OPERATOR_BY_DOMAIN["ubc.ca"]
    if "sfu childcare" in low_name or "simon fraser" in low_name:
        return OPERATOR_BY_DOMAIN["sfu.ca"]
    if "capilano university" in low_name:
        return OPERATOR_BY_DOMAIN["capilanou.ca"]
    if "vsocc" in low_name or (city == "Vancouver" and any(k in low_name for k in VSOCC_SITE_KEYWORDS)):
        return OPERATOR_BY_DOMAIN["vsocc.org"]
    if "nsnh" in low_name or "north shore neighbourhood house" in low_name:
        return OPERATOR_BY_DOMAIN["nsnh.bc.ca"]
    if "burnaby neighbourhood house" in low_name:
        return OPERATOR_BY_DOMAIN["burnabynh.ca"]
    if "collingwood neighbourhood house" in low_name:
        return OPERATOR_BY_DOMAIN["cnh.bc.ca"]
    if "frog hollow" in low_name:
        return OPERATOR_BY_DOMAIN["froghollow.bc.ca"]
    if "kiwassa" in low_name:
        return OPERATOR_BY_DOMAIN["kiwassa.ca"]
    if "kitsilano neighbourhood house" in low_name or "kits house" in low_name:
        return OPERATOR_BY_DOMAIN["kitshouse.org"]
    if "cefa" in low_name:
        return OPERATOR_BY_DOMAIN["cefa.ca"]
    if "kids & company" in low_name or "kids and company" in low_name:
        return OPERATOR_BY_DOMAIN["kidsandcompany.com"]
    if "wind & tide" in low_name or "wind and tide" in low_name:
        return OPERATOR_BY_DOMAIN["windandtide.com"]
    if "willowbrae" in low_name:
        return OPERATOR_BY_DOMAIN["willowbraechildcare.com"]
    if "bee haven" in low_name:
        return OPERATOR_BY_DOMAIN["beehavenkids.com"]
    if "rothewood" in low_name:
        return OPERATOR_BY_DOMAIN["rothewood.com"]
    if "purpose society" in low_name:
        return OPERATOR_BY_DOMAIN["purposesociety.org"]

    return None


def derive_website_from_email(email: str) -> Optional[str]:
    """Return https://<domain> if email uses a custom organization domain."""
    domain = extract_email_domain(email)
    if not domain or domain in PERSONAL_EMAIL_DOMAINS:
        return None
    # Skip obvious non-website mail relays / cloud mail domains
    if domain.endswith((".gov.bc.ca", ".sd36.bc.ca", ".sd38.bc.ca", ".sd39.bc.ca", ".sd41.bc.ca", ".sd43.bc.ca")):
        return None
    return f"https://{domain}"
