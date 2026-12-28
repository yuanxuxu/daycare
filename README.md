# Greater Vancouver Daycare & $10 a Day Finder

[![Live App](https://img.shields.io/badge/live-vancouver--daycare.cloud.run-brightgreen)](https://vancouver-daycare.cloud.run)
[![Language](https://img.shields.io/badge/language-EN%20%7C%20中文-blue)](#)
[![Hosted on Google Cloud Run](https://img.shields.io/badge/Google%20Cloud-Cloud%20Run-4285F4)](#hosting)

**🌐 Live Web App:** [https://vancouver-daycare.cloud.run](https://vancouver-daycare.cloud.run) *(hosted on Google Cloud Run)*

Interactive bilingual (**English / 中文**) web application covering **all licensed child care facilities** and **official $10 a Day ChildCareBC centres** across **Greater Vancouver (Metro Vancouver), BC**, automatically synced daily at **5:00 AM Pacific Time**.

## Hosting

| Item | Details |
|------|---------|
| **Live URL** | [https://vancouver-daycare.cloud.run](https://vancouver-daycare.cloud.run) *(fallback subdomain: `metrovan-daycare.cloud.run`)* |
| **Hosting Platform** | **Google Cloud Run** (via Google Antigravity Apps / Google Cloud Starter Tier) |
| **Runtime Entrypoint** | `Procfile` → `python3 -m daycare_rankings.cloud_server` (zero-dependency Python stdlib server; `Dockerfile` + FastAPI also included for standard Cloud Run) |
| **Health & Freshness Endpoint** | [`/api/health`](https://vancouver-daycare.cloud.run/api/health) |
| **JSON Data API** | [`/api/daycares`](https://vancouver-daycare.cloud.run/api/daycares) *(gzipped, filterable by `city`, `age`, `ten_a_day`, `open_only`, `max_price`, `min_rating`, `q`)* |
| **Daily Sync Schedule** | Every day at **5:00 AM `America/Vancouver` (PST/PDT)** (built-in auto-refresh + `POST /api/sync` for Cloud Scheduler / GitHub Actions) |
| **Legacy Static Demo** | [https://yuanxuxu.github.io/daycare/](https://yuanxuxu.github.io/daycare/) *(original Richmond Top 10 static page)* |

## Features

- **All Greater Vancouver Municipalities** (**3,414** licensed centres across 19 municipalities: Vancouver, Surrey, Burnaby, Richmond, North/West Vancouver, Coquitlam, Port Coquitlam, Port Moody, New Westminster, Delta, Langley, Maple Ridge, Pitt Meadows, White Rock, Anmore, Belcarra, Bowen Island, Lions Bay)
- **Official BC $10 a Day ChildCareBC Centres** (**191** Metro Vancouver sites with space counts by age group and `$200/mo` cap)
- **Complete Contacts, Official Websites & Direct Application Links**:
  - **3,305** phone numbers (`tel:`), **3,236** real BC contact emails (`mailto:`), **1,299** official/operator/organization websites, and **100%** application/waitlist links (direct portals for UBC, YMCA BC, VSOCC, SFU, Capilano U, CEFA, Kids & Company, Wind & Tide, Willowbrae, Neighbourhood Houses, etc., official websites, pre-filled email applications, or regional BC CCRR hubs)
- **Rich Multi-Criteria Filtering**:
  - **City / Municipality** & live instant search (name, address, postal code, phone, email, website, operator)
  - **Max Monthly Price** (`$200/mo $10/Day`, under `$500` / `$700` / `$900` / `$1,200`)
  - **Age Groups** (`Under 36 Months`, `30 Months – 5 Years`, `Licensed Preschool`, `Kindergarten`, `School Age Gr 1–12`)
  - **$10 a Day Only**, **Open for Registration (BC Vacancies)**, **CCFRI Approved**, **Has Website**, and **Curated Parent-Reviewed Picks**
  - **Rating (Max 10.0)** slider — parent review ratings (`5.0★ → 10.0/10`) for curated Richmond centres + transparent 0–10 BC Official Quality Score for all licensed centres
- **Grid, List & Interactive Map Views** (Leaflet + MarkerCluster, color-coded for `$10 a Day` and Open Spots)
- **Side-by-Side Comparison** (up to 3 daycares) & detailed modal with Health Authority inspection links

---

## System Architecture

### High-Level Architecture

```mermaid
flowchart LR
    SOURCES["Official BC & Open Data<br/>(BC CSV + WFS + $10/Day + OSM)"]
    SCHED["Daily 5:00 AM PST<br/>Scheduler"]
    SYNC["Data Sync &<br/>Enrichment Pipeline"]
    STORE["JSON Cache &<br/>Cloud Storage"]
    CLOUDRUN["Google Cloud Run<br/>(vancouver-daycare.cloud.run)"]
    USERS["Parents & Families<br/>(EN / 中文 Web App + Map)"]

    SCHED -- "Triggers daily" --> SYNC
    SOURCES -- "Pulls 3,400+ centres" --> SYNC
    SYNC -- "Saves snapshot" --> STORE
    STORE -- "Fast gzipped API" --> CLOUDRUN
    CLOUDRUN <--> USERS
```

### Detailed End-to-End Architecture

```mermaid
flowchart TB
    subgraph Sources["Official & Open Data Sources (Live Daily Pull)"]
        CSV["BC Data Catalogue CSV<br/>(childcare_locations.csv)<br/>Vacancies, Ages, CCFRI, ECE/ELF, Inspections"]
        WFS["BC Geographic Warehouse WFS API<br/>(openmaps.gov.bc.ca)<br/>3,400+ Real Emails, Phones, Addresses, Hours"]
        TDAD["Province of BC $10 a Day Directory<br/>(10-a-day-centres-list)<br/>191 GV $10/Day Sites & Space Counts"]
        OSM["OpenStreetMap Overpass API<br/>(+ data/osm_gv_daycares.json fallback)<br/>Community-Verified Websites & Contacts"]
        CUR["Curated Data & Operator Directory<br/>(data.py + operators.py)<br/>Parent Reviews & Direct Waitlist Portals"]
    end

    subgraph Pipeline["Daily Sync & Enrichment Pipeline (daycare_rankings/sync.py)"]
        INGEST["1. Fetch & Parse All Sources<br/>(Graceful fallback if WFS/OSM unavailable)"]
        NORM["2. Canonicalize 19 Metro Vancouver Cities<br/>& Deduplicate CSV + WFS + $10/Day"]
        ENRICH["3. Enrich Contacts, Official Websites<br/>& Application/Waitlist Links (apply_url)"]
        SCORE["4. Compute Price Tiers ($200/mo / CCFRI)<br/>& Transparent 0–10 Quality / Review Ratings"]
        INGEST --> NORM --> ENRICH --> SCORE
    end

    subgraph Storage["Persistence & Caching Layer"]
        LOCAL["Local Seed & Snapshot<br/>(data/daycares_gv.json)"]
        GCS["Google Cloud Storage (Optional)<br/>(gs://&lt;GCS_BUCKET&gt;/daycares_gv.json)"]
        MEM["In-Memory Pre-Gzipped Cache<br/>(~250 KB compressed payload)"]
    end

    subgraph Triggers["Daily 5:00 AM Pacific Refresh Triggers"]
        BUILTIN["Built-in 5:00 AM America/Vancouver<br/>Timer & Stale-Check (Starter Tier)"]
        CSCHED["Google Cloud Scheduler (Optional)<br/>Cron: 0 5 * * * America/Vancouver"]
        GHA["GitHub Actions Workflow (Optional)<br/>.github/workflows/daily-sync.yml"]
    end

    subgraph CloudRun["Google Cloud Run Service (vancouver-daycare.cloud.run)"]
        SERVER["HTTP Server<br/>cloud_server.py (Zero-Dep Starter Tier)<br/>or webapp.py (FastAPI + Uvicorn)"]
        EP_UI["GET / &amp; Static Assets<br/>(web/index.html, app.js, styles.css)"]
        EP_API["GET /api/daycares<br/>(Gzipped JSON + Query Filters)"]
        EP_HEALTH["GET /api/health<br/>(Counts &amp; Freshness Metadata)"]
        EP_SYNC["POST /api/sync<br/>(Protected by X-Sync-Token)"]
        SERVER --- EP_UI
        SERVER --- EP_API
        SERVER --- EP_HEALTH
        SERVER --- EP_SYNC
    end

    subgraph Client["Bilingual Web Browser Client (EN / 中文)"]
        FILTERS["Multi-Filter Engine<br/>City, Price, Age, $10/Day, Open, Website, Rating /10"]
        VIEWS["Views: Grid • List • Leaflet Cluster Map"]
        COMPARE["Side-by-Side Comparison (Up to 3 Centres)"]
        MODAL["Detail Modal<br/>Phone, Email, Website, Apply CTA, Inspections"]
        FILTERS --> VIEWS
        VIEWS --> COMPARE
        VIEWS --> MODAL
    end

    CSV --> INGEST
    WFS --> INGEST
    TDAD --> INGEST
    OSM --> INGEST
    CUR --> ENRICH

    SCORE --> LOCAL
    SCORE -. "If GCS_BUCKET set" .-> GCS
    LOCAL --> MEM
    GCS -. "Preferred if set" .-> MEM
    MEM --> EP_API
    MEM --> EP_HEALTH

    BUILTIN --> INGEST
    CSCHED -- "POST /api/sync" --> EP_SYNC
    GHA -- "POST /api/sync" --> EP_SYNC
    EP_SYNC --> INGEST

    EP_UI --> Client
    EP_API --> FILTERS
```

### Daily Sync & User Request Flow

```mermaid
sequenceDiagram
    participant Sched as Daily Trigger (5:00 AM PST)
    participant CR as Cloud Run Server
    participant BC as BC Gov (CSV + WFS + $10/Day)
    participant Store as Cache / GCS Bucket
    participant User as Parent Browser

    Note over Sched,BC: Daily 5:00 AM America/Vancouver Sync
    Sched->>CR: Trigger sync (Internal Timer / Cloud Scheduler / GitHub Actions)
    CR->>BC: Fetch childcare_locations.csv, WFS JSON, 10-a-day HTML, OSM
    BC-->>CR: Latest Greater Vancouver facilities, vacancies, emails, $10/day list
    CR->>CR: Deduplicate, match operators, compute ratings (/10) & apply links
    CR->>Store: Persist daycares_gv.json & refresh in-memory gzip cache

    Note over User,Store: User Browsing Flow
    User->>CR: GET / (index.html, styles.css, app.js)
    CR-->>User: Bilingual Web UI
    User->>CR: GET /api/daycares (Accept-Encoding: gzip)
    CR->>Store: Read pre-gzipped dataset (~250 KB)
    Store-->>CR: Cached JSON snapshot
    CR-->>User: 3,414 GV daycares + metadata (instant client-side filtering & map)
```

---

## Project Structure

```text
daycare/
├── daycare_rankings/
│   ├── sync.py                 # Multi-source BC CSV + WFS + $10/Day + OSM sync pipeline
│   ├── operators.py            # Verified Metro Vancouver operator websites & waitlist portals
│   ├── cloud_server.py         # Zero-dependency Cloud Run server + built-in 5 AM PST refresh
│   ├── webapp.py               # FastAPI + Uvicorn server (Docker / standard Cloud Run)
│   ├── data.py                 # Curated parent-reviewed Richmond daycares
│   ├── models.py               # Core dataclasses & enums
│   └── config.py               # Configuration & path settings
├── web/
│   ├── index.html              # Bilingual (EN / 中文) single-page web UI
│   ├── styles.css              # Dark glassmorphic responsive styles
│   └── app.js                  # Filtering, Grid/List/Leaflet Map, Compare & Contact Modal
├── data/
│   ├── daycares_gv.json        # Bundled seed dataset (refreshed daily at 5 AM PST)
│   └── osm_gv_daycares.json    # Bundled OSM Overpass fallback cache
├── tests/
│   ├── test_models.py          # Model unit tests
│   ├── test_data.py            # Curated data tests
│   └── test_sync_and_api.py    # Sync, contact enrichment, FastAPI & cloud_server tests
├── .github/workflows/
│   └── daily-sync.yml          # Optional daily GitHub Actions cron hitting POST /api/sync
├── Procfile                    # Entrypoint for Starter Tier (--no-build)
├── Dockerfile                  # Container image for standard Cloud Run
└── requirements.txt            # FastAPI / Uvicorn / google-cloud-storage dependencies
```

---

## Quick Start (Local)

```bash
# Zero-dependency server (same entrypoint used by Procfile / Starter Tier)
python3 -m daycare_rankings.cloud_server
# Open http://localhost:8080

# Or FastAPI + Uvicorn server
pip install -r requirements.txt
python3 -m daycare_rankings.webapp

# Manually run a live sync from official BC Government sources
python3 -m daycare_rankings.sync
```

## Deploy to Google Cloud Run

### Option 1: Antigravity Apps Free Starter Tier (No Billing Required)
Open a **Remote Agent** session at [antigravity.google.com](https://antigravity.google.com) connected to `https://github.com/yuanxuxu/daycare` and deploy directly using the zero-dependency `Procfile` (`web: python3 -m daycare_rankings.cloud_server`) on `python313` / `python314` with `--no-build --run-upload --allow-unauthenticated`, then claim your `*.cloud.run` subdomain (e.g. `vancouver-daycare.cloud.run` or `metrovan-daycare.cloud.run`).

### Option 2: Standard Google Cloud Run + Cloud Storage + Cloud Scheduler
```bash
# 1. Deploy container from Dockerfile
gcloud run deploy vancouver-daycare \
  --source . \
  --region us-west1 \
  --allow-unauthenticated \
  --set-env-vars GCS_BUCKET=<YOUR_BUCKET>,SYNC_TOKEN=<SECRET>

# 2. Schedule daily 5:00 AM PST/PDT sync via Cloud Scheduler
gcloud scheduler jobs create http daycare-daily-sync \
  --location us-west1 \
  --schedule "0 5 * * *" \
  --time-zone "America/Vancouver" \
  --uri "https://<YOUR_CLOUD_RUN_URL>/api/sync" \
  --http-method POST \
  --headers "X-Sync-Token=<SECRET>"
```

## Running Tests

```bash
PYTHONPATH=. python3 -m pytest tests/ -v
```
