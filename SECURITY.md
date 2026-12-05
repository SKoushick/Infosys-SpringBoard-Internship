# TEDMind Application Security Policy

## 1. Overview
TEDMind is designed with security as an architectural priority. This document outlines the security controls, authentication safeguards, data protection measures, and vulnerability reporting procedures implemented across the platform.

---

## 2. Core Security Controls

### 2.1 Environment Isolation & Secret Management
- **`DEBUG=False` by Default:** Debug mode defaults to `False` unless `DJANGO_DEBUG=True` is explicitly set. Production deployments must never enable debug mode.
- **Environment-based `DJANGO_SECRET_KEY`:** Required when `DEBUG=False`. If absent, application startup terminates immediately.
- **Restricted `ALLOWED_HOSTS`:** Configurable via `DJANGO_ALLOWED_HOSTS` (with optional `RENDER_EXTERNAL_HOSTNAME` auto-appended on Render) to prevent HTTP Host Header poisoning attacks.
- **Credential Protection:** Database credentials, secret keys, and tokens are stored in environment variables (`.env`, Render Dashboard) excluded from version control via `.gitignore` and excluded from Docker images via `.dockerignore`.

### 2.2 Transport & Cookie Security
- **HTTP Strict Transport Security (HSTS):** When `DEBUG=False` and `DJANGO_SECURE_SSL_REDIRECT=True` (default), `SECURE_HSTS_SECONDS = 31536000` (1 year), `SECURE_HSTS_INCLUDE_SUBDOMAINS = True`, and `SECURE_HSTS_PRELOAD = True`.
- **SSL Redirection:** `DJANGO_SECURE_SSL_REDIRECT` defaults to `True` in production (honoring `HTTP_X_FORWARDED_PROTO: https` behind TLS proxies like Render/Nginx) and can be set `False` for plain-HTTP local Docker Compose testing.
- **Cookie Flags:**
  - `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE`: Default `True` when HTTPS redirect is enabled (`DJANGO_SECURE_COOKIES`).
  - `SESSION_COOKIE_HTTPONLY = True` (mitigates client-side XSS cookie extraction)
  - `CSRF_COOKIE_HTTPONLY = False` (allows single-page AJAX components to read CSRF tokens securely from cookies)

### 2.3 Protection Against Web Vulnerabilities
- **Cross-Site Request Forgery (CSRF):** Enforced via Django's `CsrfViewMiddleware`. All state-changing mutations—including talk bookmarking (`toggle_save` requires POST), account logout (`logout` requires POST), saving talks, updating profile preferences, learning paths/goals, feedback/interactions, and heartbeat telemetry API endpoints—require a valid CSRF token. Only `/api/recommendations/generate/` is exempt as a stateless, read-only inference endpoint.
- **Open Redirect Prevention:** Login `next` parameters and `HTTP_REFERER` redirects are strictly validated using `url_has_allowed_host_and_scheme()` against the active request host.
- **Cross-Site Scripting (XSS):**
  - Django template auto-escaping is active across all templates.
  - `SECURE_BROWSER_XSS_FILTER = True`
  - `SECURE_CONTENT_TYPE_NOSNIFF = True` prevents MIME-type sniffing.
- **Clickjacking Protection:** `X_FRAME_OPTIONS = "DENY"` blocks framing of TEDMind in foreign `<frame>`, `<iframe>`, or `<embed>` tags.
- **SQL Injection Prevention:** All database operations utilize Django ORM parameterized queries with `select_related` and `prefetch_related`. Raw SQL string concatenation is strictly prohibited.
- **Telemetry & API Input Validation:** Learning telemetry enforces integer bounds (`1 <= dwell_increment <= 300`), catalog existence, `GoalPathItem` membership when assigned, and per-(user, talk) burst rate limiting (`429`). Unhandled internal exceptions return sanitized 500 JSON responses without exposing stack traces.

### 2.4 Authentication & Access Control
- **Password Hashing:** Django's default PBKDF2 with SHA-256 password hasher with work factor salt rounds.
- **Object-Level Authorization:** Users can only query, modify, or delete their own private bookmarks, profile settings, learning goals/paths, and viewing history.
- **Evaluation Privacy:** Individual participant usernames/names and free-text remarks on the Evaluation Dashboard are restricted to `is_staff` reviewers; public visitors see anonymized aggregate statistics only.
- **Session Protection:** Anonymous sessions are rotated and migrated seamlessly upon user authentication.

---

## 3. Reporting a Security Vulnerability

If you identify a security issue or vulnerability in TEDMind:
1. Do **not** post details in public GitHub issues or discussions.
2. Report the vulnerability privately with steps to reproduce.
3. We will acknowledge receipt within 24 hours and provide an estimated remediation timeline.
