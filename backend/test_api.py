from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest

from backend.api import app

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_artifacts_exist_under_10mb():
    files = [ARTIFACTS / "movies.parquet", ARTIFACTS / "top_k_sim.npz"]
    assert all(p.is_file() for p in files)
    assert sum(p.stat().st_size for p in files) < 10 * 1024 * 1024


def test_movies_search_valid_posters(client, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    res = client.get("/movies", params={"q": "Inception"})
    assert res.status_code == 200
    movies = res.json()["movies"]
    assert movies and any(m["title"] == "Inception" for m in movies)
    assert all(m["poster_url"].startswith(("https://", "data:image/svg+xml")) for m in movies)


def test_recommend_inception_fast_and_404(client, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    t0 = time.perf_counter()
    res = client.get("/recommend", params={"title": "Inception", "quality_weight": 0.25})
    assert time.perf_counter() - t0 < 0.05
    assert res.status_code == 200 and len(res.json()["recommendations"]) == 10
    assert client.get("/recommend", params={"title": "NonExistentMovie123"}).status_code == 404
