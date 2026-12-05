# TEDMind Production & Render Deployment Guide

This guide documents containerized deployment for **TEDMind** using `Dockerfile`, `docker-compose.yml`, Gunicorn, WhiteNoise, and PostgreSQL (local Docker Compose or managed **Neon PostgreSQL** on **Render**).

> **Verification Notice:** Build-time ML artifact generation, verification (`scripts/prepare_artifacts.py` + `scripts/verify_artifacts.py`), Django system/static checks, and all 178 automated tests have been verified locally in Python `venv`. Because Docker CLI / daemon is unavailable on the local Windows development host, the Linux `docker build` and live Render deployment remain **pending live container verification**.

---

## 1. Prerequisites

- Python `3.11+` (for local runs / verification)
- Docker & Docker Compose (for containerized runs)
- Managed PostgreSQL `15+` (e.g., Neon PostgreSQL) or the `postgres:15-alpine` service in `docker-compose.yml`

---

## 2. How the Docker Build Solves the Missing Dataset & Artifacts

In Git (`feature/phase2-learning-platform`), `Module_3_Feature_Engineering_Vectorization/features/ted_talks_features.csv` (~152 MB, above GitHub's 100 MB file limit) and generated `.npy` matrices are excluded via [.gitignore](.gitignore). Only the canonical preprocessed CSV (`Module_1_Data_Collection/Scraped/Data/Processed/ted_talks_preprocessed.csv`, `2,550 × 43`) is tracked.

`.dockerignore` also excludes `docs/`, local `*.npy`, `Module_3_Feature_Engineering_Vectorization/embeddings/`, `ted_talks_features.csv`, and local `collaborative_model.pkl` so every `docker build` constructs clean artifacts identically from source data:

1. **Base & Dependencies ([Dockerfile](Dockerfile)):** Uses `python:3.11-slim`, installs `build-essential`, `libpq-dev`, and `curl`, installs **CPU-only PyTorch** (`--index-url https://download.pytorch.org/whl/cpu "torch>=2.2.0"`) before `Module_6_Django_Application/requirements.txt` (avoiding multi-GB CUDA GPU downloads).
2. **Offline Model Pre-Caching:** Downloads `sentence-transformers/all-MiniLM-L6-v2` into `HF_HOME="/app/.cache/huggingface"`, then enables `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`.
3. **Config, Code & Source Data Copy:** Copies `requirements.txt`, `config/`, `src/`, `scripts/`, and `Module_1`, `Module_3`, `Module_4`, `Module_5`, `Module_6`.
4. **Build-Time ML Dataset & Artifact Generation:**
   ```bash
   python scripts/prepare_artifacts.py --force --batch-size 16
   python scripts/verify_artifacts.py
   ```
   Using conservative `--batch-size 16` and freeing the transformer before reloading verification minimizes peak build memory while creating:
   - `Module_3_Feature_Engineering_Vectorization/features/ted_talks_features.csv` (`2,550 × 60`)
   - `Module_3_Feature_Engineering_Vectorization/features/combined_tfidf_matrix.npz` (`2,550 × 44,609`)
   - `Module_3_Feature_Engineering_Vectorization/features/talk_ids_manifest.npy` (`2,550,`)
   - `Module_3_Feature_Engineering_Vectorization/features/vectorization_manifest.json` (`dataset_fingerprint: "4f3dafa046320710"`)
   - `Module_3_Feature_Engineering_Vectorization/models/{title,description,tags,transcript}_tfidf_vectorizer.joblib`
   - `Module_3_Feature_Engineering_Vectorization/embeddings/ted_semantic_embeddings.npy` (`2,550 × 384`)
   - Mirrored copies under `Module_4_Recommendation_Engine/models/`
5. **Static Assets & Django Verification:** Runs `DJANGO_DEBUG=True` for build-time-only `manage.py collectstatic --noinput` and `manage.py check_artifacts` (no secrets are baked into the image).

---

## 3. Environment Configuration (Render + Neon / Local `.env`)

Configure these variables in the **Render Dashboard** (or local gitignored `Module_6_Django_Application/.env`). **Never hardcode credentials or commit `.env` files.**

| Variable | Render Value / Safe Placeholder | Notes |
| :--- | :--- | :--- |
| `DJANGO_DEBUG` | `False` | Mandatory in production; requires `DJANGO_SECRET_KEY` |
| `DJANGO_SECRET_KEY` | `<generate-50+-char-random-secret>` | Generate with `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_ALLOWED_HOSTS` | `<your-service>.onrender.com,localhost,127.0.0.1` | `settings.py` also appends `RENDER_EXTERNAL_HOSTNAME` automatically when present |
| `DATABASE_URL` | `postgresql://<USER>:<PASSWORD>@<NEON_HOST>/<DB_NAME>?sslmode=require` | Parsed via `dj-database-url` with `conn_max_age=600` and `CONN_HEALTH_CHECKS=True`; PostgreSQL URLs fail loudly via `ImproperlyConfigured` if misconfigured |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` | Honors Render proxy header `HTTP_X_FORWARDED_PROTO: https`; set `False` for plain HTTP local Compose |
| `DJANGO_SECURE_COOKIES` | `True` | Enables `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` |
| `HF_HUB_OFFLINE` | `1` | Prevents external Hugging Face API calls at runtime |
| `TRANSFORMERS_OFFLINE` | `1` | Uses baked `/app/.cache/huggingface` cache |

---

## 4. Gunicorn Startup, Migrations & Health Checks

At container boot, `Dockerfile` executes:
```sh
python Module_6_Django_Application/manage.py migrate --noinput && \
exec gunicorn --chdir Module_6_Django_Application config.wsgi:application \
  --bind 0.0.0.0:${PORT:-8000} \
  --workers 1 \
  --threads 4 \
  --timeout 120 \
  --max-requests 500 \
  --max-requests-jitter 50
```

- **Dynamic Port Binding:** Honors Render's assigned `$PORT`, falling back to `8000` for Docker Compose / local containers.
- **Database Migrations:** `manage.py migrate --noinput` runs automatically against `DATABASE_URL` (Neon PostgreSQL) before accepting requests.
- **Single-Worker Threaded Configuration:** Uses `--workers 1 --threads 4` so only one process loads the `RecommenderService` singleton (`--workers 3` would triple memory usage). `RecommenderService` uses thread locks (`_lock`, `_cf_refresh_lock`) for safe concurrent read/sync access.
- **Health Check Endpoint:** Set Render's Health Check Path to `/api/health/`. It returns:
  - `200 OK`: `{"status": "healthy", "service": "TEDMind Recommender Engine", "catalog_size": 2550, "models_loaded": {...}}`
  - `503 Service Unavailable`: `{"status": "degraded", ...}` if dataset or ML artifacts failed to initialize.

---

## 5. Render Redeployment Checklist (`feature/phase2-learning-platform`)

1. Push tested commits to `origin/feature/phase2-learning-platform`.
2. In Render Web Service settings:
   - **Environment:** Docker (uses root `Dockerfile`).
   - **Branch:** `feature/phase2-learning-platform`.
   - **Environment Variables:** Confirm `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DATABASE_URL` (Neon `?sslmode=require`), `DJANGO_ALLOWED_HOSTS`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`.
3. Click **Manual Deploy → Clear build cache & deploy**.
4. Verify logs show:
   - `prepare_artifacts.py` generating `2550` records (`fingerprint=4f3dafa046320710`, `tfidf=[2550, 44609]`, `embeddings=[2550, 384]`).
   - `verify_artifacts.py` and `manage.py check_artifacts` exiting `0`.
   - `manage.py collectstatic` and `manage.py migrate` succeeding.
   - `GET https://<your-service>.onrender.com/api/health/` returning `200 OK`.

---

## 6. Realistic Memory Assessment (Render Free 512 MB RAM Risk)

Measured locally on Windows (`.\venv\Scripts\python.exe`) during initialization and live query execution:

| Stage | Measured Process Working Set |
| :--- | :---: |
| After `django.setup()` | `170.3 MB` |
| After `RecommenderService._initialize()` (loads 152 MB `ted_talks_features.csv` + matrices + search index) | `653.5 MB` |
| After first free-text semantic query (loads PyTorch + `all-MiniLM-L6-v2` weights) | `958.9 MB` |

**Important Engineering Assessment:**
- These are **local Windows measurements**, not live Render Linux container measurements.
- Even with `--workers 1 --threads 4` and CPU-only PyTorch wheels, **the full ML + Sentence-BERT runtime stack exceeds Render Free's 512 MB RAM limit locally**, creating a high risk of OOM kills (`SIGKILL` / exit `137`) at startup or on first semantic query.
- **Recommended Options:** Deploy on a tier with **>= 2 GB RAM** (e.g., Render Standard), or keep Render Free **unverified/unsupported** until tested directly with live metrics (future mitigation would require slimming retained dataframe columns in RAM or offloading PyTorch query inference).

---

## 7. Local Docker Compose & Manual Launch

### Docker Compose (Local PostgreSQL 15 + Web)

```bash
export DJANGO_SECRET_KEY="replace-with-strong-random-key"
export POSTGRES_PASSWORD="replace-with-strong-db-password"
docker compose up -d --build
```

`docker-compose.yml` keeps PostgreSQL internal on the Compose network and defaults `DJANGO_SECURE_SSL_REDIRECT=False` and `DJANGO_SECURE_COOKIES=False` for plain `http://localhost:8000` local testing.

### Local Artifact Build & Gunicorn Run (Linux/macOS)

```bash
pip install -r requirements.txt -r Module_6_Django_Application/requirements.txt
python scripts/prepare_artifacts.py --batch-size 16
python scripts/verify_artifacts.py
python Module_6_Django_Application/manage.py migrate --noinput
python Module_6_Django_Application/manage.py collectstatic --noinput
gunicorn --chdir Module_6_Django_Application config.wsgi:application \
  --bind 127.0.0.1:${PORT:-8000} --workers 1 --threads 4 --timeout 120
```

---

## 8. Troubleshooting

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| `Engine Offline: Dataset not found at .../ted_talks_features.csv` | Running from a clean clone without executing `prepare_artifacts.py` | Run `python scripts/prepare_artifacts.py --batch-size 16` and `verify_artifacts.py`, or clear Render Docker build cache and redeploy |
| Container killed (`Exit 137` / OOM) on Render Free | 512 MB container ceiling exceeded by 152 MB CSV + PyTorch weights (~654–959 MB locally) | Upgrade Render instance RAM (>= 2 GB) or reduce runtime memory footprint before redeploying |
| `ValueError: DJANGO_SECRET_KEY environment variable MUST be set when DEBUG=False` | Missing `DJANGO_SECRET_KEY` in Render env | Set `DJANGO_SECRET_KEY` in Render Environment Variables |
| `DisallowedHost` on `.onrender.com` | Host header missing from `DJANGO_ALLOWED_HOSTS` | Set `DJANGO_ALLOWED_HOSTS=<service>.onrender.com` (or ensure Render injects `RENDER_EXTERNAL_HOSTNAME`) |
| `ImproperlyConfigured` on PostgreSQL `DATABASE_URL` | Missing `dj-database-url` / `psycopg2-binary` or malformed URL | Verify `postgresql://...?sslmode=require` format and rebuild with `Module_6_Django_Application/requirements.txt` |

---

## 9. Backup & Restore Procedures

```bash
# PostgreSQL backup / restore
pg_dump -U tedmind_user -d tedmind_db > backups/tedmind_backup_$(date +%F).sql
psql -U tedmind_user -d tedmind_db < backups/tedmind_backup_YYYY-MM-DD.sql

# Local SQLite backup / restore
cp Module_6_Django_Application/db.sqlite3 backups/db_$(date +%F).sqlite3
cp backups/db_YYYY-MM-DD.sqlite3 Module_6_Django_Application/db.sqlite3
```
