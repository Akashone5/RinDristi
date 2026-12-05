# RinDristi FairLend

Retail credit underwriting and loan decisioning web application with separate Applicant and Loan Officer portals, explainable factor attribution, counterfactual scenario simulation, and demographic parity auditing.

Live deployment: https://rindristi-fairlend-production.up.railway.app

## Overview

RinDristi FairLend evaluates retail loan applications in INR and breaks down approval decisions into plain-language contributing and risk factors rather than returning an opaque score. The application runs as a FastAPI backend backed by SQLite (with optional Supabase sync) and a vanilla HTML/CSS/JavaScript frontend supporting English and Hindi (`en` / `hi`), standalone desktop/mobile wrappers, and printable RBI Key Fact Statement (KFS) decision letters.

### Portals and Roles

- **Applicant Portal (`/applicant`)**
  - Submit retail loan applications directly in INR (1 to 30 years tenure, CIBIL scoring, income proof toggle).
  - Inspect plain-language positive drivers, risk barriers, and interactive What-If sliders to test how tenure, loan amount, co-applicant income, or CIBIL changes affect eligibility.
  - Print or save a clean single-flow Decision Letter / KFS notice and Adverse Action notice.
  - Manage profile display name and email in Settings (changing email requires 6-digit OTP verification on the new email address).

- **Loan Officer Portal (`/officer`)**
  - Review and sanction submitted applications in the Underwriting Cockpit with additive SHAP feature attribution and Debt-to-Income (DTI) metrics.
  - Browse and filter the historical portfolio (`cleaned_loan_data.csv`, 614 records), check holdout model accuracy metrics (`/api/accuracy`), and audit four-fifths (80%) disparate impact fairness ratios across gender and geography (`/api/fairness`).
  - View, create, and delete Applicant and Officer user accounts directly from **Settings -> User Account Management** (`/api/auth/users`).
  - Toggle public maintenance mode (`/api/system/availability`), inspect audit logs, and export vault records as CSV, JSON, or an atomic SQLite `.db` snapshot.

### Security and Session Controls

- PBKDF2-HMAC-SHA256 password hashing with per-user random salts.
- Server-persisted bearer sessions that expire automatically after 10 minutes (`600` seconds) of inactivity across backend endpoints and frontend activity listeners.
- Role-based route isolation (`401` / `403` enforcement between Applicant and Officer routes).
- Email OTP verification for account registration (when enabled), password resets, and Settings email changes via Resend, Brevo, Google Apps Script webhook relay, or SMTP.
- IP rate limiting on authentication, passkey, and OTP endpoints.

## Project Structure

```text
.
├── main.py                      FastAPI entry point, clean URL routing, SEO metadata, static delivery
├── backend.py                   Scoring pipeline facade, SHAP factor attribution, What-If & fairness helpers
├── database.py                  Database interface re-exporting operations and migrations
├── app.py / server.py           Auxiliary dashboard / server entry points
├── index.html                   Single-page shell for Applicant & Officer workspaces and modals
├── 404.html                     Custom 404 fallback page
├── app.js                       Client state management, charts, i18n dictionary (en/hi), Settings UI
├── styles.css                   Light/dark themes, responsive layout, print rules
├── dataset_data.js              Lazy-loaded portfolio sample data for client views
├── sw.js / manifest.webmanifest Service worker and standalone web app manifest
├── src/
│   ├── preprocess.py            Feature normalization, EMI and DTI calculation
│   ├── train.py                 L2-regularized logistic regression training logic
│   ├── explain.py               Per-feature factor attribution and roadmap generation
│   ├── fairness.py              Demographic parity / 80% disparate impact auditor
│   ├── api/
│   │   ├── schemas.py           Pydantic request and response models
│   │   ├── rate_limit.py        Sliding-window rate limiter
│   │   ├── email_service.py     OTP email transport (Resend, Brevo, Apps Script webhook, SMTP)
│   │   └── routes/
│   │       ├── auth.py          Signup, signin, OTP, session check, profile update, officer user CRUD
│   │       ├── underwriting.py  Predict, apply, what-if, vault queries, sanctions, audit logs, backups
│   │       ├── analytics.py     Fairness audit, model accuracy, portfolio sample endpoints
│   │       └── system.py        Health probe and public availability (maintenance mode) toggle
│   └── database/
│       ├── database_operations.py  SQLite schema, idempotent migrations, session & OTP store
│       ├── supabase_client.py      Optional Supabase REST sync client
│       └── migration.py            Data normalization helpers
├── desktop/RinDristiWindows.cs  Windows WebView2 standalone desktop shell source
├── downloads/                   Built standalone installers (Windows EXE, macOS ZIP, Android APK)
├── icons/                       Favicon, app icons, and Open Graph preview image
├── test_backend.py              19 core engine, database, migration, and security tests
├── test_fastapi.py              44 end-to-end FastAPI endpoint and policy validation tests
├── Dockerfile                   Container image definition for production hosting
├── railway.json                 Railway build and healthcheck configuration
├── requirements-api.txt         Runtime dependencies for the FastAPI server image
└── requirements.txt             Full workspace Python dependencies
```

## Local Setup

Requirements: Python 3.11+

1. Clone the repository and create a virtual environment:

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements-api.txt
```

3. Configure environment variables by copying `.env.example` to `.env`:

```bash
cp .env.example .env
```

4. Start the FastAPI server:

```bash
uvicorn main:app --host 0.0.0.0 --port 5000 --reload
```

Open `http://localhost:5000` in a browser, or `http://localhost:5000/docs` for the OpenAPI specification.

## Environment Variables

| Variable | Description |
| --- | --- |
| `PORT` | HTTP server port (defaults to `5000`). |
| `ENVIRONMENT` | Set to `production` to disable development defaults for officer passkeys. |
| `SQLITE_DB_PATH` | Optional path to SQLite database file (useful with persistent volumes such as `/app/data/rindristi_loans.db`). |
| `DB_PROVIDER` | `sqlite` (default) or dual-sync with Supabase when configured. |
| `OFFICER_REGISTRATION_KEY` | Clearance key required to register a new Loan Officer through public signup. |
| `OFFICER_ADMIN_PASSWORD` | Password synchronized to the default `officer@rindristi.in` account at startup when set. |
| `EMAIL_PROVIDER` / `EMAIL_FROM` | Email delivery provider (`resend`, `brevo`, `webhook`, `smtp`) and sender address. |
| `RESEND_API_KEY` / `BREVO_API_KEY` | API key for transactional OTP email dispatch. |
| `EMAIL_WEBHOOK_URL` / `EMAIL_WEBHOOK_SECRET` | HTTPS relay endpoint (e.g., Google Apps Script) and shared secret for OTP mail delivery. |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` | Optional direct SMTP fallback settings. |
| `SUPABASE_URL` / `SUPABASE_ANON_KEY` / `SUPABASE_SERVICE_ROLE_KEY` | Optional Supabase backend credentials for dual-sync mode. |

## Running Tests

Core domain, scoring, fairness, migration, session timeout, and user management tests:

```bash
python test_backend.py
```

Full FastAPI integration suite (routes, auth isolation, OTP lifecycle, PDF/SEO checks, and officer user CRUD):

```bash
python test_fastapi.py
```

## Deployment

The included `Dockerfile` and `railway.json` run the API server via Uvicorn behind reverse-proxy headers:

```bash
uvicorn main:app --host 0.0.0.0 --port ${PORT:-5000} --proxy-headers --forwarded-allow-ips='*'
```

For persistent storage across deploys, mount a volume (for example at `/app/data`) and point `SQLITE_DB_PATH` to that directory.
