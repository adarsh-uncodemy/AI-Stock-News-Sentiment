# AI Stock Market News Sentiment Analyzer

Full-stack application that fetches financial news, runs sentiment analysis (positive / neutral / negative), and presents interactive dashboard charts and a filterable headline feed.

**Sentiment labels measure language tone only.** They are **not** investment advice, price predictions, or statements about the truth or market impact of a story.

## Features

- **Authentication**: Home page → Register / Log in → protected Dashboard
- **News ingestion**: Demo sample data (no API key) or NewsAPI.org
- **Sentiment analysis**: ProsusAI/finbert with automatic lexicon fallback
- **Dashboard**: KPI cards, distribution donut, trend chart, filterable headlines
- **CSV export** of filtered results
- **Responsive UI** (desktop / tablet / mobile)

## Prerequisites

- Python 3.10+ (3.11+ recommended)
- A modern browser

## Quick start (demo mode – no news API key)

The backend now serves the frontend too, so **one command runs everything**.

```bash
cd ai-stock-news-sentiment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env     # Windows: copy backend\.env.example backend\.env

cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** and:

1. Sign up (or log in) – you land on the Dashboard
2. Type a ticker (e.g. `AAPL`) → **Fetch latest**
3. Explore the KPI cards, charts and headlines; try the filters and **Export CSV**

Other URLs: API docs http://127.0.0.1:8000/docs · health http://127.0.0.1:8000/health

**Sentiment engine.** By default a built-in finance lexicon scorer is used, so the install is small and fast.
For the real FinBERT model run `pip install -r backend/requirements-ml.txt` (large download; Python 3.10–3.12 recommended for torch).
Set `USE_FINBERT=false` in `backend/.env` to force the lexicon scorer.

**Running the frontend separately (optional).** `cd frontend && python -m http.server 5500` also works
(any localhost port is allowed by CORS); the API is expected at `http://<same host>:8000`.
To point somewhere else, add `<script>window.API_BASE_URL="http://host:port"</script>` before `js/api.js`.

### Test credentials

After registering once you can reuse the same account. Example:

| Field    | Value             |
|----------|-------------------|
| Email    | `demo@example.com` |
| Password | `demo12345`        |

(Create this account via the Sign up form on first run.)

## Environment variables (`backend/.env`)

| Variable | Default | Meaning |
|----------|---------|---------|
| `DATABASE_URL` | `sqlite:///./sentiment.db` | SQLite path or PostgreSQL URL |
| `NEWS_PROVIDER` | `demo` | `demo` \| `newsapi` |
| `NEWS_API_KEY` | *(empty)* | Required only for NewsAPI.org |
| `MODEL_NAME` | `ProsusAI/finbert` | Hugging Face model id |
| `FRONTEND_ORIGIN` | `http://127.0.0.1:8000` | Extra CORS origin (localhost ports are always allowed) |
| `USE_FINBERT` | `true` | `false` = lexicon scorer only |
| `SECRET_KEY` | *(change me)* | JWT signing key – **must** be changed for production |
| `ALLOW_REGISTRATION` | `true` | Set `false` to disable new sign-ups |

## Project structure

```
ai-stock-news-sentiment/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          # config, security
│   │   ├── db/            # models, session
│   │   ├── schemas/       # Pydantic
│   │   ├── api/routes/    # auth, news, dashboard
│   │   └── services/      # provider, sentiment, cleaning, dedup
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html         # Home
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html     # Protected dashboard
│   ├── css/styles.css
│   └── js/                # api.js, charts.js, app.js
├── docs/
├── .gitignore
└── README.md
```

## Running tests

```bash
cd backend
# with venv active
pytest -q
```

## Production notes

- Change `SECRET_KEY` to a long random value.
- Prefer PostgreSQL (`DATABASE_URL=postgresql+psycopg2://…`).
- Serve the frontend behind a real static server or reverse proxy.
- Keep API keys and secrets only in environment variables / secret manager.
- Respect news-provider terms, quotas and attribution.

## Model

Default: **[ProsusAI/finbert](https://huggingface.co/ProsusAI/finbert)**  
BERT fine-tuned on financial text. See the model card for license and limitations.  
Configurable via `MODEL_NAME`. Fallback lexicon is used when the model is unavailable.

## License & attribution

Educational / portfolio use. Respect licenses of third-party packages, the FinBERT model, and any news provider you connect.
