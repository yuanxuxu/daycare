# Greater Vancouver Daycare & $10 a Day Finder

[![Language](https://img.shields.io/badge/language-EN%20%7C%20中文-blue)](#)
[![Hosted on Google Cloud Run](https://img.shields.io/badge/Google%20Cloud-Cloud%20Run-4285F4)](#deploy-to-google-cloud-run)

Interactive bilingual (**English / 中文**) web application covering **all licensed child care facilities** and **official $10 a Day ChildCareBC centres** across **Greater Vancouver (Metro Vancouver), BC**, automatically synced daily at **5:00 AM Pacific Time**.

## Features

- **All Greater Vancouver Municipalities** (3,100+ licensed centres across Vancouver, Surrey, Burnaby, Richmond, North/West Vancouver, Coquitlam, Port Coquitlam, Port Moody, New Westminster, Delta, Langley, Maple Ridge, Pitt Meadows, White Rock, Anmore, Belcarra, Bowen Island, Lions Bay)
- **Official BC $10 a Day ChildCareBC Centres** (191+ Metro Vancouver sites with space counts by age group and `$200/mo` cap)
- **Rich Multi-Criteria Filtering**:
  - **City / Municipality** & live instant search (name, address, postal code)
  - **Max Monthly Price** (`$200/mo $10/Day`, under `$500` / `$700` / `$900` / `$1,200`)
  - **Age Groups** (`Under 36 Months`, `30 Months – 5 Years`, `Licensed Preschool`, `Kindergarten`, `School Age Gr 1–12`)
  - **$10 a Day Only**, **Open for Registration (BC Vacancies)**, **CCFRI Approved**, and **Curated Parent-Reviewed Picks**
  - **Rating (Max 10.0)** slider — parent review ratings (`5.0★ → 10.0/10`) for curated Richmond centres + transparent 0–10 BC Official Quality Score for all licensed centres
- **Grid, List & Interactive Map Views** (Leaflet + MarkerCluster, color-coded for `$10 a Day` and Open Spots)
- **Side-by-Side Comparison** (up to 3 daycares) & detailed modal with Health Authority inspection links
- **Daily 5:00 AM PST Automated Sync**:
  - Pulls live from [BC Data Catalogue — Child Care Map Data](https://catalogue.data.gov.bc.ca/dataset/child-care-map-data) and [Province of BC — $10 a Day Centres List](https://www2.gov.bc.ca/gov/content/family-social-supports/caring-for-young-children/childcarebc-programs/10-a-day-childcarebc-centres/10-a-day-centres-list)
  - Built-in daily 5:00 AM `America/Vancouver` auto-refresh inside `cloud_server.py` (works on no-billing **Starter Tier** with zero extra services!)
  - Protected `POST /api/sync` endpoint for **Google Cloud Scheduler** or **GitHub Actions** (`.github/workflows/daily-sync.yml`) + optional **Google Cloud Storage** (`GCS_BUCKET`) persistence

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
Open a **Remote Agent** session at [antigravity.google.com](https://antigravity.google.com) connected to `https://github.com/yuanxuxu/daycare` and deploy directly using the zero-dependency `Procfile` (`web: python3 -m daycare_rankings.cloud_server`) on `python313` / `python314` with `--no-build --run-upload`, then map your `*.cloud.run` subdomain (e.g. `vancouver-daycare.cloud.run` or `metrovan-daycare.cloud.run`).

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
