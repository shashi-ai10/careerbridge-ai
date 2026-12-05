# Setup & Deployment Guide

## 1. Prerequisites
- **Python 3.11** (64-bit)
- **Node.js 20+** and **npm**
- Valid **Nexus AI** key (`NEXUS_API_KEY`) and gateway URL (`NEXUS_BASE_URL=https://nexusapi.navigatelabs.ai`)

## 2. Environment Setup

```powershell
Copy-Item .env.example .env
# Edit .env and set NEXUS_API_KEY and a strong random JWT_SECRET_KEY
```

## 3. Refresh Official Reference Datasets (O*NET 31.0 & ESCO)

Reference datasets are stored in `data/reference/`. To re-fetch fresh official copies and regenerate `PROVENANCE_MANIFEST.json`:

```powershell
python scripts/fetch_reference_datasets.py
```

## 4. Backend Setup & Launch (FastAPI)

```powershell
python -m pip install -r backend/requirements.txt
$env:PYTHONPATH="backend"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API interactive docs are available at `http://127.0.0.1:8000/docs`.

## 5. Frontend Setup & Production Build (React + Vite)

```powershell
cd frontend
npm install
npm run build
npm run dev
```

Open `http://127.0.0.1:5173`.

## 6. Production Database & Hardening Checklist
1. Switch `DATABASE_URL` in `.env` from SQLite to PostgreSQL (`postgresql+psycopg2://...`).
2. Generate a cryptographically random `JWT_SECRET_KEY` (32+ bytes).
3. Restrict `CORS_ORIGINS` to your production HTTPS frontend origin.
4. Configure object/volume storage for `UPLOAD_DIR` outside web-accessible static roots.
5. Set optional `GITHUB_TOKEN` to raise GitHub REST API rate limits from 60/hr to 5,000/hr.
