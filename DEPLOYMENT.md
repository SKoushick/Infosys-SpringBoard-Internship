# TEDMind Production Deployment Guide

This document outlines deployment procedures for production environments using Docker, Gunicorn, Nginx, and PostgreSQL.

---

## 1. Prerequisites
- Docker & Docker Compose
- Python 3.11+
- PostgreSQL 15+ (or Docker managed)

---

## 2. Reproducible ML Artifacts (Required Before Startup)

Before launching in a fresh clone, prepare and verify the serialized TF-IDF and Sentence-BERT artifacts:

```bash
python scripts/prepare_artifacts.py
python scripts/verify_artifacts.py
# Or via Django management commands:
python Module_6_Django_Application/manage.py prepare_artifacts
python Module_6_Django_Application/manage.py check_artifacts
```

---

## 3. Production Environment Configuration (`.env`)

Create `.env` in `Module_6_Django_Application/` or the repository root (or set environment variables on your host):

```ini
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=generate_strong_50_character_random_string_here
DJANGO_ALLOWED_HOSTS=tedmind.yourdomain.com,127.0.0.1
POSTGRES_DB=tedmind_db
POSTGRES_USER=tedmind_user
POSTGRES_PASSWORD=replace_with_strong_database_password
DATABASE_URL=postgresql://tedmind_user:replace_with_strong_database_password@db:5432/tedmind_db
# Behind HTTPS TLS proxy set True; for plain HTTP local Docker testing set False:
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_SECURE_COOKIES=True
HF_HUB_OFFLINE=1
TRANSFORMERS_OFFLINE=1
```

> **Database Fail-Loudly Policy:** If `DATABASE_URL` starts with `postgres://` or `postgresql://` and `dj-database-url` is missing or unparseable, `settings.py` raises `ImproperlyConfigured` rather than silently falling back to SQLite.

---

## 4. Deployment with Docker Compose

Run the entire stack (PostgreSQL with healthcheck + TEDMind Django Gunicorn + WhiteNoise static serving + baked MiniLM model cache):

```bash
# Required before starting Compose
export DJANGO_SECRET_KEY="replace-with-random-production-secret"
export POSTGRES_PASSWORD="replace-with-strong-db-password"

# Build and run in detached mode (migrations and collectstatic run cleanly)
docker compose up -d --build
```

Note that `docker-compose.yml` keeps PostgreSQL internal-only on the container network (not exposed on host port `5432`) and defaults `DJANGO_SECURE_SSL_REDIRECT=False` and `DJANGO_SECURE_COOKIES=False` for local HTTP `http://localhost:8000` evaluation. Set both to `True` behind an HTTPS reverse proxy (Nginx sends `X-Forwarded-Proto: https`).

---

## 5. Manual Deployment with Gunicorn & Nginx

```bash
# 1. Install dependencies (includes gunicorn, whitenoise, dj-database-url, psycopg2-binary, requests)
pip install -r Module_6_Django_Application/requirements.txt

# 2. Run migrations and collectstatic
python Module_6_Django_Application/manage.py migrate
python Module_6_Django_Application/manage.py collectstatic --noinput

# 3. Start Gunicorn
gunicorn --chdir Module_6_Django_Application config.wsgi:application \
  --bind 127.0.0.1:8000 \
  --workers 3 \
  --timeout 120
```

---

## 5. Backup & Restore Procedures

### Database Backup
```bash
# PostgreSQL backup
pg_dump -U tedmind_user -d tedmind_db > backups/tedmind_backup_$(date +%F).sql

# SQLite backup
cp Module_6_Django_Application/db.sqlite3 backups/db_$(date +%F).sqlite3
```

### Database Restore
```bash
# PostgreSQL restore
psql -U tedmind_user -d tedmind_db < backups/tedmind_backup_2026-11-17.sql

# SQLite restore
cp backups/db_2026-11-17.sqlite3 Module_6_Django_Application/db.sqlite3
```
