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
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    from backend.api import create_app

    artifacts = _make_artifacts(tmp_path)
    with TestClient(create_app(artifacts)) as client:
        res = client.get("/movies", headers={"Origin": "http://localhost:5173"})
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == "*"
        opt = client.options("/movies", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
        assert opt.status_code == 200
        assert opt.headers.get("access-control-allow-origin") == "*"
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

    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:5173, https://cinematch.pages.dev/")
    with TestClient(create_app(artifacts)) as client:
        ok = client.get("/movies", headers={"Origin": "https://cinematch.pages.dev"})
        assert ok.headers.get("access-control-allow-origin") == "https://cinematch.pages.dev"
        denied = client.get("/movies", headers={"Origin": "https://evil.example"})
        assert denied.headers.get("access-control-allow-origin") is None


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
        assert len(client.get("/movies", params={"genre": "Drama"}).json()["movies"]) == 12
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


def test_movies_prioritizes_exact_match_before_prefix_and_rejects_blank_title(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    from backend.api import create_app

    df = pd.DataFrame({
        "id": pd.Series([1, 2, 3, 4], dtype="int32"),
        "title": pd.Series(["Batman", "Batman Begins", "The Batman", ""], dtype="string"),
        "overview": pd.Series(["a", "b", "c", "d"], dtype="string"),
        "genres_list": [["Action"], ["Action"], ["Action"], ["Drama"]],
        "director": pd.Series(["D1", "D2", "D3", "D4"], dtype="string"),
        "release_year": pd.Series([1989, 2005, 2022, 2000], dtype="Int16"),
        "vote_average": pd.Series([7.5, 8.0, 7.9, 5.0], dtype="float32"),
        "vote_count": pd.Series([100, 9000, 9500, 1], dtype="int32"),
        "weighted_score": pd.Series([7.0, 7.5, 7.4, 5.0], dtype="float32"),
    })
    df.to_parquet(tmp_path / "movies.parquet", index=False)
    indices = np.array([[1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2]], dtype=np.int16)
    scores = np.array([[0.8, 0.5, 0.1], [0.8, 0.5, 0.1], [0.8, 0.5, 0.1], [0.1, 0.1, 0.1]], dtype=np.float16)
    np.savez_compressed(tmp_path / "top_k_sim.npz", indices=indices, scores=scores)

    with TestClient(create_app(tmp_path)) as client:
        titles = [m["title"] for m in client.get("/movies", params={"q": "batman"}).json()["movies"]]
        assert titles == ["Batman", "Batman Begins", "The Batman"]
        assert client.get("/recommend", params={"title": "   "}).status_code == 422


def test_poster_transient_timeout_not_cached_and_batch_is_concurrent(tmp_path: Path, monkeypatch):
    import time
    from backend.api import _fetch_tmdb_poster, create_app, fetch_poster_url

    _fetch_tmdb_poster.cache_clear()
    monkeypatch.setenv("TMDB_API_KEY", "retry-key")
    ok_resp = Mock()
    ok_resp.status_code = 200
    ok_resp.json.return_value = {"poster_path": "/recovered.jpg"}
    ok_resp.raise_for_status.return_value = None
    mock_get = Mock(side_effect=[requests.Timeout("slow"), ok_resp])
    monkeypatch.setattr(requests, "get", mock_get)

    assert fetch_poster_url(999) .startswith("data:image/svg+xml")
    assert fetch_poster_url(999) == "https://image.tmdb.org/t/p/w500/recovered.jpg"
    assert mock_get.call_count == 2

    _fetch_tmdb_poster.cache_clear()
    n = 6
    df = pd.DataFrame({
        "id": pd.Series(range(100, 100 + n), dtype="int32"),
        "title": pd.Series([f"Film {i}" for i in range(n)], dtype="string"),
        "overview": pd.Series(["x"] * n, dtype="string"),
        "genres_list": [["Drama"] for _ in range(n)],
        "director": pd.Series(["Dir"] * n, dtype="string"),
        "release_year": pd.Series([2020] * n, dtype="Int16"),
        "vote_average": pd.Series([7.0] * n, dtype="float32"),
        "vote_count": pd.Series(list(range(10, 10 + n)), dtype="int32"),
        "weighted_score": pd.Series([7.0] * n, dtype="float32"),
    })
    df.to_parquet(tmp_path / "movies.parquet", index=False)
    indices = np.tile(np.arange(1, n, dtype=np.int16), (n, 1))
    scores = np.tile(np.linspace(0.9, 0.2, n - 1, dtype=np.float16), (n, 1))
    np.savez_compressed(tmp_path / "top_k_sim.npz", indices=indices, scores=scores)

    def slow_get(url, params=None, timeout=None):
        time.sleep(0.25)
        r = Mock()
        r.status_code = 200
        r.json.return_value = {"poster_path": f"/{url.rsplit('/', 1)[-1]}.jpg"}
        r.raise_for_status.return_value = None
        return r

    monkeypatch.setattr(requests, "get", slow_get)
    with TestClient(create_app(tmp_path)) as client:
        t0 = time.perf_counter()
        res = client.get("/movies")
        elapsed = time.perf_counter() - t0
        assert res.status_code == 200
        assert len(res.json()["movies"]) == n
        assert elapsed < 0.9


def test_movies_filters_by_genre_with_scifi_alias_and_weighted_score_order(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    from backend.api import create_app

    df = pd.DataFrame({
        "id": pd.Series([1, 2, 3, 4], dtype="int32"),
        "title": pd.Series(["Low SciFi", "Top SciFi", "Drama Hit", "Dark SciFi"], dtype="string"),
        "overview": pd.Series(["a", "b", "c", "d"], dtype="string"),
        "genres_list": [["Science Fiction"], ["Science Fiction", "Action"], ["Drama"], ["Science Fiction", "Thriller"]],
        "director": pd.Series(["D1", "D2", "D3", "D4"], dtype="string"),
        "release_year": pd.Series([2001, 2010, 2015, 2014], dtype="Int16"),
        "vote_average": pd.Series([6.0, 8.8, 9.0, 8.1], dtype="float32"),
        "vote_count": pd.Series([9000, 1000, 8000, 2000], dtype="int32"),
        "weighted_score": pd.Series([6.2, 8.6, 8.9, 7.9], dtype="float32"),
    })
    df.to_parquet(tmp_path / "movies.parquet", index=False)
    indices = np.array([[1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2]], dtype=np.int16)
    scores = np.tile(np.array([0.8, 0.5, 0.2], dtype=np.float16), (4, 1))
    np.savez_compressed(tmp_path / "top_k_sim.npz", indices=indices, scores=scores)

    with TestClient(create_app(tmp_path)) as client:
        scifi = client.get("/movies", params={"genre": "Sci-Fi"}).json()["movies"]
        assert [m["title"] for m in scifi] == ["Top SciFi", "Dark SciFi", "Low SciFi"]
        assert [m["title"] for m in client.get("/movies", params={"genre": "sci-fi"}).json()["movies"]] == ["Top SciFi", "Dark SciFi", "Low SciFi"]
        assert [m["title"] for m in client.get("/movies", params={"genre": "Sci-Fi", "q": "dark"}).json()["movies"]] == ["Dark SciFi"]
        assert client.get("/movies", params={"genre": "UnknownGenre"}).json()["movies"] == []


def test_stored_poster_url_bypasses_tmdb_fetch_and_falls_back_when_missing(tmp_path: Path, monkeypatch):
    from backend.api import _fetch_tmdb_poster, create_app

    _fetch_tmdb_poster.cache_clear()
    monkeypatch.setenv("TMDB_API_KEY", "live-key")
    called_ids: list[str] = []

    def fake_get(url: str, params=None, timeout=None):
        mid = url.rsplit("/", 1)[-1]
        called_ids.append(mid)
        r = Mock()
        r.status_code = 200
        r.json.return_value = {"poster_path": f"/fallback-{mid}.jpg"}
        r.raise_for_status.return_value = None
        return r

    monkeypatch.setattr(requests, "get", fake_get)
    df = pd.DataFrame({
        "id": pd.Series([1, 2, 3, 4], dtype="int32"),
        "title": pd.Series(["Stored Film", "Fallback Film", "Whitespace Film", "Placeholder Film"], dtype="string"),
        "overview": pd.Series(["a", "b", "c", "d"], dtype="string"),
        "genres_list": [["Drama"], ["Drama"], ["Drama"], ["Drama"]],
        "director": pd.Series(["D1", "D2", "D3", "D4"], dtype="string"),
        "release_year": pd.Series([2010, 2011, 2012, 2013], dtype="Int16"),
        "vote_average": pd.Series([8.0, 7.5, 7.0, 6.5], dtype="float32"),
        "vote_count": pd.Series([1000, 900, 800, 700], dtype="int32"),
        "weighted_score": pd.Series([8.0, 7.5, 7.0, 6.5], dtype="float32"),
        "poster_url": pd.Series([
            "https://upload.wikimedia.org/stored.jpg",
            "nan",
            "   ",
            "https://placehold.co/500x750/0e1117/e4e4e7?text=Placeholder",
        ], dtype="string"),
    })
    df.to_parquet(tmp_path / "movies.parquet", index=False)
    indices = np.array([[1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2]], dtype=np.int16)
    scores = np.tile(np.array([0.8, 0.5, 0.2], dtype=np.float16), (4, 1))
    np.savez_compressed(tmp_path / "top_k_sim.npz", indices=indices, scores=scores)

    with TestClient(create_app(tmp_path)) as client:
        movies = {m["title"]: m["poster_url"] for m in client.get("/movies").json()["movies"]}
        assert movies["Stored Film"] == "https://upload.wikimedia.org/stored.jpg"
        assert movies["Placeholder Film"] == "https://placehold.co/500x750/0e1117/e4e4e7?text=Placeholder"
        assert movies["Fallback Film"] == "https://image.tmdb.org/t/p/w500/fallback-2.jpg"
        assert movies["Whitespace Film"] == "https://image.tmdb.org/t/p/w500/fallback-3.jpg"
        assert set(called_ids) == {"2", "3"}

        called_ids.clear()
        _fetch_tmdb_poster.cache_clear()
        rec = client.get("/recommend", params={"title": "Stored Film", "top_n": 3}).json()
        assert rec["selected"]["poster_url"] == "https://upload.wikimedia.org/stored.jpg"
        recs = {r["title"]: r["poster_url"] for r in rec["recommendations"]}
        assert recs["Fallback Film"] == "https://image.tmdb.org/t/p/w500/fallback-2.jpg"
        assert recs["Whitespace Film"] == "https://image.tmdb.org/t/p/w500/fallback-3.jpg"
        assert recs["Placeholder Film"] == "https://placehold.co/500x750/0e1117/e4e4e7?text=Placeholder"
        assert set(called_ids) == {"2", "3"}


def test_stored_poster_helpers_and_legacy_parquet_fallback(tmp_path: Path, monkeypatch):
    from backend.api import _fetch_tmdb_poster, _movie_dict, _resolve_posters, create_app

    _fetch_tmdb_poster.cache_clear()
    monkeypatch.setenv("TMDB_API_KEY", "legacy-key")
    monkeypatch.setattr(
        requests,
        "get",
        lambda url, params=None, timeout=None: Mock(status_code=200, json=lambda: {"poster_path": "/legacy.jpg"}, raise_for_status=lambda: None),
    )

    row_stored = pd.Series({
        "id": 9, "title": "Direct", "overview": "o", "genres_list": ["Drama"], "director": "D",
        "release_year": 2020, "vote_average": 7.0, "vote_count": 50, "weighted_score": 6.0,
        "poster_url": "https://upload.wikimedia.org/direct.jpg",
    })
    assert _movie_dict(row_stored)["poster_url"] == "https://upload.wikimedia.org/direct.jpg"

    dup_a = row_stored.copy()
    dup_b = row_stored.copy()
    dup_b["poster_url"] = "https://upload.wikimedia.org/other.jpg"
    assert _resolve_posters([dup_a, dup_b]) == ["https://upload.wikimedia.org/direct.jpg", "https://upload.wikimedia.org/other.jpg"]

    with TestClient(create_app(_make_artifacts(tmp_path))) as client:
        assert all(m["poster_url"] == "https://image.tmdb.org/t/p/w500/legacy.jpg" for m in client.get("/movies").json()["movies"])


def test_get_trailer_key_and_endpoint(tmp_path: Path, monkeypatch):
    from backend.api import create_app, get_trailer_key

    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    get_trailer_key.cache_clear()
    assert get_trailer_key(27205) is None

    with TestClient(create_app(_make_artifacts(tmp_path))) as client:
        assert client.get("/trailer/27205").json() == {"key": None}

    monkeypatch.setenv("TMDB_API_KEY", "trailer-key")
    payload = {
        "results": [
            {"site": "Vimeo", "type": "Trailer", "official": True, "key": "vimeo1"},
            {"site": "YouTube", "type": "Trailer", "official": True, "key": "../../bad?x=1"},
            {"site": "YouTube", "type": "Teaser", "official": True, "key": "teaserKey1"},
            {"site": "YouTube", "type": "Trailer", "official": False, "key": "unoffTr1"},
            {"site": "YouTube", "type": "Trailer", "official": True, "key": "offTr12345"},
        ]
    }
    calls: list[dict] = []

    def fake_get(url: str, params=None, timeout=None):
        calls.append({"url": url, "params": params, "timeout": timeout})
        r = Mock()
        r.status_code = 200
        r.json.return_value = payload
        r.raise_for_status.return_value = None
        return r

    get_trailer_key.cache_clear()
    monkeypatch.setattr(requests, "get", fake_get)
    assert get_trailer_key(27205) == "offTr12345"
    assert get_trailer_key(27205) == "offTr12345"
    assert len(calls) == 1
    assert calls[0]["url"] == "https://api.themoviedb.org/3/movie/27205/videos"
    assert calls[0]["timeout"] == 2.5

    get_trailer_key.cache_clear()
    payload["results"] = [v for v in payload["results"] if v["key"] != "offTr12345"]
    assert get_trailer_key(27205) == "unoffTr1"

    get_trailer_key.cache_clear()
    ok_resp = Mock(status_code=200, json=lambda: payload, raise_for_status=lambda: None)
    nf_resp = Mock(status_code=404)
    monkeypatch.setattr(requests, "get", Mock(side_effect=[requests.Timeout("slow"), ok_resp, nf_resp]))
    assert get_trailer_key(999) is None
    with TestClient(create_app(_make_artifacts(tmp_path))) as client:
        assert client.get("/trailer/999").json() == {"key": "unoffTr1"}
        assert client.get("/trailer/404").json() == {"key": None}


def test_movies_keyword_ranking_word_boundaries_and_metadata_match(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    from backend.api import create_app

    df = pd.DataFrame({
        "id": pd.Series([1, 2, 3, 4, 5, 6, 7, 8], dtype="int32"),
        "title": pd.Series([
            "Avatar",
            "Avengers: Age of Ultron",
            "The Avengers",
            "Captain America: The First Avenger",
            "Gravity",
            "Saving Private Ryan",
            "Brave",
            "Inception",
        ], dtype="string"),
        "overview": pd.Series([
            "pandora alien world",
            "ultron ai threat",
            "earth mightiest heroes",
            "super soldier origin",
            "stranded in orbit",
            "normandy rescue mission",
            "scottish highlands archery",
            "shared dreams heist",
        ], dtype="string"),
        "genres_list": [["Sci-Fi"], ["Action"], ["Action"], ["Action"], ["Sci-Fi"], ["Drama"], ["Animation"], ["Sci-Fi"]],
        "director": pd.Series([
            "James Cameron",
            "Joss Whedon",
            "Joss Whedon",
            "Joe Johnston",
            "Alfonso Cuaron",
            "Steven Spielberg",
            "M. Night Shyamalan",
            "Christopher Nolan",
        ], dtype="string"),
        "release_year": pd.Series([2009, 2015, 2012, 2011, 2013, 1998, 2012, 2010], dtype="Int16"),
        "vote_average": pd.Series([7.2, 7.3, 7.4, 6.6, 7.3, 7.9, 6.7, 8.1], dtype="float32"),
        "vote_count": pd.Series([12000, 6900, 11800, 7000, 5800, 5100, 4700, 13752], dtype="int32"),
        "weighted_score": pd.Series([7.1, 7.2, 7.3, 6.5, 7.2, 7.8, 6.6, 8.0], dtype="float32"),
    })
    df.to_parquet(tmp_path / "movies.parquet", index=False)
    n = len(df)
    np.savez_compressed(
        tmp_path / "top_k_sim.npz",
        indices=np.zeros((n, 2), dtype=np.int16),
        scores=np.zeros((n, 2), dtype=np.float16),
    )

    with TestClient(create_app(tmp_path)) as client:
        av = client.get("/movies", params={"q": "av"})
        assert av.status_code == 200
        assert [m["title"] for m in av.json()["movies"]] == [
            "Avatar",
            "Avengers: Age of Ultron",
            "The Avengers",
            "Captain America: The First Avenger",
        ]

        multi = client.get("/movies", params={"q": "captain avenger"})
        assert multi.status_code == 200
        assert [m["title"] for m in multi.json()["movies"]] == ["Captain America: The First Avenger"]

        director = client.get("/movies", params={"q": "nolan"})
        assert director.status_code == 200
        assert [m["title"] for m in director.json()["movies"]] == ["Inception"]

        dotted_director = client.get("/movies", params={"q": "M. Night Shyamalan"})
        assert dotted_director.status_code == 200
        assert [m["title"] for m in dotted_director.json()["movies"]] == ["Brave"]

        overview = client.get("/movies", params={"q": "dreams"})
        assert overview.status_code == 200
        assert [m["title"] for m in overview.json()["movies"]] == ["Inception"]

        for punctuation_q in ("c++(", "..."):
            safe = client.get("/movies", params={"q": punctuation_q})
            assert safe.status_code == 200
            assert safe.json()["movies"] == []
