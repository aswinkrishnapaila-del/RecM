from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest
import requests
from fastapi.testclient import TestClient


def _make_artifacts(tmp_path: Path) -> Path:
    df = pd.DataFrame({
        "id": pd.Series([1, 2, 3, 4, 5], dtype="int32"),
        "title": pd.Series(["Batman", "Batman", "Inception", "Interstellar", "Dunkirk"], dtype="string"),
        "overview": pd.Series(["dark knight", "camp", "dreams", "space", "war"], dtype="string"),
        "genres_list": [["Action", "Crime"], ["Action", "Comedy"], ["Action", "Sci-Fi"], ["Sci-Fi", "Drama"], ["Action", "Drama"]],
        "director": pd.Series(["Christopher Nolan", "Leslie Martinson", "Christopher Nolan", "Christopher Nolan", "Christopher Nolan"], dtype="string"),
        "release_year": pd.Series([1989, 1966, 2010, 2014, pd.NA], dtype="Int16"),
        "vote_average": pd.Series([7.5, 6.2, 8.1, 8.2, 7.5], dtype="float32"),
        "vote_count": pd.Series([2096, 203, 13752, 11000, 7000], dtype="int32"),
        "weighted_score": pd.Series([6.0, 5.0, 8.0, 7.8, 7.0], dtype="float32"),
    })
    df.to_parquet(tmp_path / "movies.parquet", index=False)
    # Row 0 (Batman 1989) neighbors:
    # idx 1 has high similarity (0.90) & low weighted_score (5.0 -> norm 0.0)
    # idx 2 has lower similarity (0.50) & max weighted_score (8.0 -> norm 1.0)
    indices = np.array([
        [1, 2, 3, 4],
        [0, 2, 3, 4],
        [3, 0, 4, 1],
        [2, 0, 4, 1],
        [0, 2, 3, 1],
    ], dtype=np.int16)
    scores = np.array([
        [0.90, 0.50, 0.30, 0.10],
        [0.90, 0.40, 0.20, 0.10],
        [0.85, 0.50, 0.40, 0.20],
        [0.85, 0.30, 0.25, 0.10],
        [0.40, 0.35, 0.25, 0.10],
    ], dtype=np.float16)
    np.savez_compressed(tmp_path / "top_k_sim.npz", indices=indices, scores=scores)
    return tmp_path


def test_cors_and_movies_endpoints(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    from backend.api import create_app

    app = create_app(_make_artifacts(tmp_path))
    with TestClient(app) as client:
        res = client.get("/movies", headers={"Origin": "http://localhost:5173"})
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
        opt = client.options("/movies", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
        assert opt.status_code == 200
        assert opt.headers.get("access-control-allow-origin") == "http://localhost:5173"
        movies = res.json()["movies"]
        assert len(movies) == 5
        assert [m["id"] for m in movies] == [3, 4, 5, 1, 2]
        assert movies[2]["release_year"] is None
        assert movies[0]["poster_url"].startswith("data:image/svg+xml")

        q_res = client.get("/movies", params={"q": "BAT"})
        assert q_res.status_code == 200
        assert [m["id"] for m in q_res.json()["movies"]] == [1, 2]

        # Regex metacharacters in q must not crash
        safe_res = client.get("/movies", params={"q": "c++("})
        assert safe_res.status_code == 200
        assert safe_res.json()["movies"] == []


def test_recommend_hybrid_rerank_shared_genres_and_validation(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    from backend.api import create_app

    app = create_app(_make_artifacts(tmp_path))
    with TestClient(app) as client:
        # Duplicate "Batman" resolves to highest vote_count (id=1, 1989)
        pure_sim = client.get("/recommend", params={"title": "batman", "top_n": 3, "quality_weight": 0.0})
        assert pure_sim.status_code == 200
        body0 = pure_sim.json()
        assert body0["selected"]["id"] == 1
        assert len(body0["recommendations"]) == 3
        assert body0["recommendations"][0]["id"] == 2
        assert body0["recommendations"][0]["shared_genres"] == ["Action"]

        # With normalized quality_weight=0.5:
        # id=3: 0.5*0.50 + 0.5*1.00 = 0.750; id=4: 0.5*0.30 + 0.5*0.933 = 0.617; id=2: 0.5*0.90 + 0.5*0.00 = 0.450
        hybrid = client.get("/recommend", params={"title": "Batman", "top_n": 3, "quality_weight": 0.5})
        assert hybrid.status_code == 200
        assert [r["id"] for r in hybrid.json()["recommendations"]] == [3, 4, 2]

        assert client.get("/recommend", params={"title": "Unknown Movie"}).status_code == 404
        assert client.get("/recommend", params={"title": "Batman", "top_n": 0}).status_code == 422
        assert client.get("/recommend", params={"title": "Batman", "quality_weight": 1.5}).status_code == 422


def test_movies_limits_12_popular_and_15_search_plus_uniform_quality(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    from backend.api import create_app

    n = 20
    df = pd.DataFrame({
        "id": pd.Series(range(1, n + 1), dtype="int32"),
        "title": pd.Series([f"Movie {i}" for i in range(n)], dtype="string"),
        "overview": pd.Series(["text"] * n, dtype="string"),
        "genres_list": [["Drama"] for _ in range(n)],
        "director": pd.Series(["Dir"] * n, dtype="string"),
        "release_year": pd.Series([2020] * n, dtype="Int16"),
        "vote_average": pd.Series([7.0] * n, dtype="float32"),
        "vote_count": pd.Series(list(range(10, 10 + n)), dtype="int32"),
        "weighted_score": pd.Series([7.0] * n, dtype="float32"),
    })
    df.to_parquet(tmp_path / "movies.parquet", index=False)
    indices = np.tile(np.arange(1, n, dtype=np.int16)[:20], (n, 1))
    scores = np.tile(np.linspace(0.9, 0.1, n - 1, dtype=np.float16), (n, 1))
    np.savez_compressed(tmp_path / "top_k_sim.npz", indices=indices, scores=scores)

    with TestClient(create_app(tmp_path)) as client:
        assert len(client.get("/movies").json()["movies"]) == 12
        assert len(client.get("/movies", params={"q": "movie"}).json()["movies"]) == 15
        rec = client.get("/recommend", params={"title": "Movie 0", "top_n": 5, "quality_weight": 0.25})
        assert rec.status_code == 200
        assert len(rec.json()["recommendations"]) == 5


def test_poster_fetch_uses_tmdb_cache_and_fallback_on_timeout(monkeypatch):
    from backend.api import _fetch_tmdb_poster, fetch_poster_url

    _fetch_tmdb_poster.cache_clear()
    monkeypatch.setenv("TMDB_API_KEY", "test-key-123")
    mock_resp = Mock()
    mock_resp.json.return_value = {"poster_path": "/abc123.jpg"}
    mock_resp.raise_for_status.return_value = None
    mock_get = Mock(return_value=mock_resp)
    monkeypatch.setattr(requests, "get", mock_get)

    url1 = fetch_poster_url(27205)
    url2 = fetch_poster_url(27205)
    assert url1 == "https://image.tmdb.org/t/p/w500/abc123.jpg"
    assert url2 == url1
    assert mock_get.call_count == 1
    assert mock_get.call_args.kwargs["timeout"] == 2.5

    _fetch_tmdb_poster.cache_clear()
    monkeypatch.setattr(requests, "get", Mock(side_effect=requests.Timeout("timed out")))
    fallback = fetch_poster_url(27205)
    assert fallback.startswith("data:image/svg+xml")


def test_streamlit_eval_precision_at_5(tmp_path: Path):
    from backend.streamlit_eval import precision_at_k

    artifacts = _make_artifacts(tmp_path)
    df = pd.read_parquet(artifacts / "movies.parquet")
    indices = np.load(artifacts / "top_k_sim.npz")["indices"]
    # Anchor 0 ("Batman", genres=["Action", "Crime"]) neighbors [1(Action), 2(Action), 3(no overlap), 4(Action)] -> 3/4 = 0.75
    assert precision_at_k(df, indices, anchor_idx=0, k=5) == pytest.approx(0.75)
    assert precision_at_k(df, indices, anchor_idx=0, k=2) == pytest.approx(1.0)
