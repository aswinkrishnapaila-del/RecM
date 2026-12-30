import time
from pathlib import Path
from unittest.mock import Mock
import pytest, requests
from fastapi.testclient import TestClient
from backend.api import app, get_trailer_key

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def test_artifacts_exist_under_10mb():
    files = [ARTIFACTS / "movies.parquet", ARTIFACTS / "top_k_sim.npz"]
    assert all(p.is_file() for p in files)
    assert sum(p.stat().st_size for p in files) < 10 * 1024 * 1024

def test_movies_search_and_genre_discovery(client, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    res = client.get("/movies", params={"q": "Inception"})
    assert res.status_code == 200
    movies = res.json()["movies"]
    assert movies and any(m["title"] == "Inception" for m in movies)
    assert all(m["poster_url"].startswith("http") for m in movies)

    genre_res = client.get("/movies", params={"genre": "Sci-Fi"})
    assert genre_res.status_code == 200
    scifi = genre_res.json()["movies"]
    assert len(scifi) == 12 and all("Science Fiction" in m["genres"] for m in scifi)
    scores = [m["weighted_score"] for m in scifi]
    assert scores == sorted(scores, reverse=True)

def test_recommend_inception_fast_and_404(client, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    t0 = time.perf_counter()
    res = client.get("/recommend", params={"title": "Inception", "top_n": 10, "quality_weight": 0.25})
    assert time.perf_counter() - t0 < 0.05
    assert res.status_code == 200 and len(res.json()["recommendations"]) == 10
    assert client.get("/recommend", params={"title": "NonExistentMovie123"}).status_code == 404

def test_trailer_offline_fallback_and_mocked_tmdb(client, monkeypatch):
    get_trailer_key.cache_clear()
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    assert client.get("/trailer/27205").json() == {"key": None}

    get_trailer_key.cache_clear()
    monkeypatch.setenv("TMDB_API_KEY", "test-key")
    payload = {"results": [{"site": "Vimeo", "type": "Trailer", "official": True, "key": "x"}, {"site": "YouTube", "type": "Trailer", "official": True, "key": "YoHD9XEInc0"}]}
    mock_resp = Mock(status_code=200, json=lambda: payload, raise_for_status=lambda: None)
    monkeypatch.setattr(requests, "get", lambda *a, **kw: mock_resp)
    try:
        res = client.get("/trailer/27205")
        assert res.status_code == 200 and res.json() == {"key": "YoHD9XEInc0"}
    finally:
        get_trailer_key.cache_clear()
