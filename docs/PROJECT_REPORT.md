# Project Analysis & Delivery Report

## AI Stock Market News Sentiment Analyzer

**Date:** 2026-11-18

---

### 1. Missing features found (original ZIP vs brief + user requirements)

| Area | Gap |
|------|-----|
| Authentication | Not present in original code; user required Home → Login/Register → Dashboard flow |
| Protected routes | All data endpoints were public |
| Home / Login / Register pages | Only a single dashboard-style `index.html` |
| User model & JWT | Not implemented |
| Sentiment resilience | Hard failure if FinBERT download/load failed |
| Export button | Backend had `/api/export.csv` but frontend had no UI trigger |
| Index duplication | ORM defined both `index=True` and explicit `Index()` causing startup issues on some SQLite environments |

### 2. Bugs fixed

- Duplicate SQLite index definitions on `articles` (startup `OperationalError`)
- Sentiment service now **falls back** to a finance-aware lexicon scorer when the transformer model cannot be loaded (offline / missing torch / network)
- CORS expanded for common local origins
- Frontend API client now sends `Authorization: Bearer` and redirects to login on 401
- Safe error messages for validation / auth failures

### 3. Features implemented

- **User registration & login** (JWT, bcrypt password hashing)
- **Home page** (`index.html`) as the first entry point
- **Login / Register** pages with form validation
- **Protected Dashboard** (`dashboard.html`) – redirects to login if unauthenticated
- Logout clears token and returns to Home
- KPI cards, distribution chart, trend chart, headline list (existing, wired to auth)
- **CSV export** button on dashboard
- Demo news provider + optional NewsAPI adapter
- Deduplication by canonical URL
- Conservative text cleaning
- Health endpoint, OpenAPI docs
- Responsive CSS for auth + dashboard

### 4. Backend fixes

- Added `User` model, `auth` routes (`/api/auth/register`, `/login`, `/me`)
- `app/core/security.py` – password hash + JWT
- `app/api/deps.py` – `get_current_user` dependency
- Protected: `/api/news`, `/api/news/fetch`, `/api/dashboard/summary`, `/api/export.csv`
- Sentiment fallback-lexicon
- Config: `SECRET_KEY`, `ALLOW_REGISTRATION`, etc.

### 5. Frontend fixes

- Multi-page flow: Home → Auth → Dashboard
- Token storage in `localStorage`
- Auth-aware `api.js`
- Logout, user label, export CSV
- Auth/home styles

### 6. Database changes

- New table: `users` (`id`, `email`, `password_hash`, `full_name`, `is_active`, `created_at`)
- Existing: `sources`, `articles`, `sentiment_results` (unchanged semantics)
- Indexes cleaned to avoid duplicate creation

### 7. Deliverables

1. Complete project under `ai-stock-news-sentiment/`
2. Sample `.env` / `.env.example`
3. This report
4. Updated README with setup instructions

### 8. How to run (summary)

```bash
# Backend
cd ai-stock-news-sentiment
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
cd backend && uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd ai-stock-news-sentiment/frontend
python -m http.server 5500
# Open http://127.0.0.1:5500
```

Register any email/password (≥8 chars) or use `demo@example.com` / `demo12345` after creating that account.

---

**Scope note:** Price forecasting, trade execution, and investment advice remain explicitly out of scope, as required by the original brief.
