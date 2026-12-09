"""
FastAPI application entry point.
Creates the app, configures CORS, initializes the database and mounts routers.
"""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, dashboard, news
from app.core.config import get_settings
from app.db.session import init_db
from app.schemas.news import HealthResponse
from app.services.sentiment import is_demo_mode

settings = get_settings()

logging.basicConfig(level=settings.log_level.upper())
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Stock Market News Sentiment Analyzer",
    description=(
        "Fetches financial news, runs finance-domain sentiment analysis "
        "and presents results on a dashboard. Sentiment labels reflect "
        "language tone only – they are not investment advice or price predictions."
    ),
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_origin,
        "null",  # page opened straight from disk (file://)
    ],
    # Any localhost / 127.0.0.1 port (Live Server, http.server, Vite, ...)
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS", "PUT", "DELETE"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(news.router)
app.include_router(dashboard.router)


@app.on_event("startup")
def on_startup() -> None:
    logger.info("Initializing database...")
    init_db()
    logger.info(
        "Startup complete. demo_mode=%s model=%s",
        is_demo_mode(),
        settings.model_name,
    )


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        demo_mode=is_demo_mode(),
        model_name=settings.model_name,
    )


# ---------------------------------------------------------------------------
# Serve the frontend from the same server (http://127.0.0.1:8000/).
# Registered LAST so /api/*, /health and /docs keep priority.
# Same origin => no CORS problems and a single command to run everything.
# ---------------------------------------------------------------------------
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
else:
    logger.warning("Frontend folder not found at %s – API only", FRONTEND_DIR)
