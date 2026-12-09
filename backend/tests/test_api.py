"""
Basic API and service tests.
Run with: pytest -q
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import Base, get_db
from app.main import app
from app.services.cleaning import clean_article_text, truncate_for_model
from app.services.deduplication import canonical_url, content_hash


# ---------- unit tests for pure helpers ----------

def test_clean_article_text_strips_control_chars():
    dirty = "Hello\x00 World\n\n  "
    assert clean_article_text(dirty) == "Hello World"


def test_truncate_for_model():
    long = "word " * 400
    truncated = truncate_for_model(long, max_chars=50)
    assert len(truncated) <= 50
    assert truncated.endswith("...")


def test_canonical_url_normalizes():
    url = "https://Example.COM/Path/?utm_source=x#frag"
    assert canonical_url(url) == "https://example.com/Path"


def test_content_hash_stable():
    h1 = content_hash("Title", "Desc")
    h2 = content_hash("Title", "Desc")
    assert h1 == h2
    assert len(h1) == 64


# ---------- API tests with in-memory SQLite ----------

@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared in-memory DB across threads
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "demo_mode" in data
    assert "model_name" in data


@pytest.fixture()
def auth(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "test@example.com", "password": "password123", "full_name": "Test"},
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_protected_routes_require_login(client):
    assert client.get("/api/news").status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401


def test_login_wrong_password(client, auth):
    resp = client.post("/api/auth/login", json={"email": "test@example.com", "password": "nope-nope"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Incorrect email or password"


def test_list_news_empty(client, auth):
    resp = client.get("/api/news", headers=auth)
    assert resp.status_code == 200
    data = resp.json()
    assert data["items"] == []
    assert data["total"] == 0


def test_dashboard_summary_empty(client, auth):
    resp = client.get("/api/dashboard/summary", headers=auth)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert len(data["distribution"]) == 3


def test_fetch_then_dashboard_and_filters(client, auth):
    resp = client.post("/api/news/fetch", json={"ticker": "AAPL"}, headers=auth)
    assert resp.status_code == 200, resp.text
    assert resp.json()["fetched"] > 0

    # second fetch is fully de-duplicated
    again = client.post("/api/news/fetch", json={"ticker": "AAPL"}, headers=auth).json()
    assert again["fetched"] == 0

    news = client.get("/api/news", params={"ticker": "AAPL", "page_size": 50}, headers=auth).json()
    assert news["total"] == len(news["items"]) > 0

    summary = client.get("/api/dashboard/summary", params={"ticker": "AAPL"}, headers=auth).json()
    assert summary["total"] == news["total"]

    pos = client.get("/api/news", params={"sentiment": "positive"}, headers=auth).json()
    assert pos["total"] == len(pos["items"])
    assert all(i["sentiment"]["label"] == "positive" for i in pos["items"])

    csv_resp = client.get("/api/export.csv", params={"ticker": "AAPL"}, headers=auth)
    assert csv_resp.status_code == 200 and "AAPL" in csv_resp.text


def test_frontend_is_served(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "<html" in resp.text.lower()
