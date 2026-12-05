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
- Email OTP verification for account registration , password resets, and Settings email changes via Resend, Brevo, Google Apps Script webhook relay, or SMTP.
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
                                                                                                                                                  ~Akash_one
