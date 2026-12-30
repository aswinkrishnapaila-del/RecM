import ast
import sys
import time
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "backend" / "fetch_posters.py"


def _resp(status: int = 200, payload: object = None, headers: dict | None = None) -> Mock:
    r = Mock()
    r.status_code = status
    r.headers = {} if headers is None else headers
    r.json.return_value = {} if payload is None else payload
    return r


def test_imports_and_line_limit():
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    assert 0 < len(source.splitlines()) < 70
    tree = ast.parse(source)
    has_12_workers = any(
        isinstance(node, ast.Call)
        and getattr(node.func, "id", None) == "ThreadPoolExecutor"
        and any(kw.arg == "max_workers" and isinstance(kw.value, ast.Constant) and kw.value.value == 12 for kw in node.keywords)
        for node in ast.walk(tree)
    )
    assert has_12_workers
    allowed = sys.stdlib_module_names | {"pandas", "requests"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module and node.module.split(".")[0] in allowed


def test_resolve_poster_precedence_encoding_and_edge_cases(monkeypatch: pytest.MonkeyPatch):
    from backend.fetch_posters import resolve_poster

    calls: list[tuple[str, dict | None]] = []
    sleeps: list[float] = []
    monkeypatch.setattr(time, "sleep", sleeps.append)

    def fake_get(url: str, params=None, headers=None, timeout=None):
        calls.append((url, headers))
        if "themoviedb.org" in url:
            if url.endswith("/27205"):
                return _resp(200, {"poster_path": "/tmdb.jpg"})
            if url.endswith("/2"):
                return _resp(200, {"poster_path": "relative.jpg"})
            if url.endswith("/3"):
                return _resp(200, [])
            return _resp(200, {"poster_path": None})
        if "Inception_(2010_film)" in url:
            assert headers and "User-Agent" in headers and "python-requests" not in headers["User-Agent"].lower()
            return _resp(200, {"type": "standard", "thumbnail": {"source": "https://upload.wikimedia.org/inception.jpg"}})
        if "John_Carter_(film)" in url:
            return _resp(200, {"type": "standard", "thumbnail": {"source": "https://upload.wikimedia.org/johncarter.jpg"}})
        if url.endswith("/Face%2FOff"):
            if len([c for c in calls if c[0] == url]) > 2:
                return _resp(404)
            return _resp(429, headers={"Retry-After": "120"}) if len([c for c in calls if c[0] == url]) == 1 else _resp(200, {"thumbnail": {"source": "https://upload.wikimedia.org/faceoff.jpg"}})
        if "Throttled_(2020_film)" in url:
            return _resp(429)
        if "Disambig_(film)" in url:
            return _resp(200, {"type": "disambiguation", "thumbnail": {"source": "https://upload.wikimedia.org/icon.jpg"}})
        if url.endswith("/Disambig"):
            return _resp(200, {"type": "standard", "thumbnail": {"source": "https://upload.wikimedia.org/map.gif"}})
        if "BadJson_(film)" in url:
            r = _resp(200)
            r.json.side_effect = requests.JSONDecodeError("bad json", "<html>", 0)
            return r
        if url.endswith("/BadJson"):
            return _resp(200, {"type": "standard", "thumbnail": {"source": "https://upload.wikimedia.org/badjson_next.jpg"}})
        if "TimeoutFilm_(film)" in url:
            raise requests.Timeout("timed out")
        if "BadThumb_(film)" in url:
            return _resp(200, {"type": "standard", "thumbnail": {"source": "https://[broken"}})
        return _resp(404)

    monkeypatch.setattr(requests, "get", fake_get)
    assert resolve_poster(27205, "Inception", 2010, api_key="secret-k") == "https://image.tmdb.org/t/p/w500/tmdb.jpg"
    assert resolve_poster(27205, "Inception", 2010, api_key="") == "https://upload.wikimedia.org/inception.jpg"
    assert resolve_poster(2, "John Carter", 2012, api_key="secret-k") == "https://upload.wikimedia.org/johncarter.jpg"
    assert resolve_poster(3, "John Carter", 2012, api_key="secret-k") == "https://upload.wikimedia.org/johncarter.jpg"
    assert resolve_poster(754, "Face/Off", 1997, api_key="") == "https://upload.wikimedia.org/faceoff.jpg"
    assert 5.0 in sleeps

    before_throttle = len(calls)
    assert resolve_poster(10, "Throttled", 2020, api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=Throttled"
    throttled_urls = [u for u, _ in calls[before_throttle:]]
    assert len(throttled_urls) == 2 and not any(u.endswith("/Throttled") or "Throttled_(film)" in u for u in throttled_urls)

    assert resolve_poster(11, "Disambig", None, api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=Disambig"
    assert resolve_poster(12, "BadJson", "abc", api_key="") == "https://upload.wikimedia.org/badjson_next.jpg"
    assert resolve_poster(15, "TimeoutFilm", None, api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=TimeoutFilm"
    assert resolve_poster(16, "BadThumb", None, api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=BadThumb"
    assert resolve_poster(13, "Unknown Film", float("inf"), api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=Unknown%20Film"
    assert resolve_poster(14, pd.NA, pd.NA, api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=Film"
    assert resolve_poster(754, "Face/Off", 1997, api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=Face%2FOff"
    assert not any("_(<NA>_film)" in u for u, _ in calls)


def test_backfill_resumable_atomic_checkpoints_and_coverage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    from backend.fetch_posters import backfill_posters

    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    pq = tmp_path / "movies.parquet"
    pd.DataFrame({
        "id": pd.Series([1, 2, 3, 4], dtype="int32"),
        "title": pd.Series(["Existing", "RetryMe", "MissingNA", "Unfound"], dtype="string"),
        "release_year": pd.Series([2000, 2005, pd.NA, 2020], dtype="Int16"),
        "poster_url": pd.Series([
            "https://image.tmdb.org/t/p/w500/keep.jpg",
            "https://placehold.co/500x750/0e1117/e4e4e7?text=RetryMe",
            pd.NA,
            "httpfoo",
        ], dtype="string"),
    }).to_parquet(pq, index=False)

    requested_urls: list[str] = []

    def fake_get(url: str, params=None, headers=None, timeout=None):
        requested_urls.append(url)
        if "RetryMe" in url:
            return _resp(200, {"thumbnail": {"source": "https://upload.wikimedia.org/retry.jpg"}})
        if "MissingNA" in url:
            return _resp(200, {"thumbnail": {"source": "https://upload.wikimedia.org/missing.jpg"}})
        return _resp(404)

    monkeypatch.setattr(requests, "get", fake_get)
    expected_new = {
        "https://upload.wikimedia.org/retry.jpg",
        "https://upload.wikimedia.org/missing.jpg",
        "https://placehold.co/500x750/0e1117/e4e4e7?text=Unfound",
    }
    writes: list[tuple[Path, int]] = []
    orig_to_parquet = pd.DataFrame.to_parquet

    def spy_to_parquet(self, path, *args, **kwargs):
        resolved_new = int(self["poster_url"].fillna("").isin(expected_new).sum())
        writes.append((Path(path), resolved_new))
        return orig_to_parquet(self, path, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_parquet", spy_to_parquet)
    cov = backfill_posters(pq, checkpoint_every=2)

    assert not any("Existing" in u for u in requested_urls)
    assert len(writes) >= 2
    assert all(p.name != pq.name for p, _ in writes)
    assert any(cnt == 2 for _, cnt in writes[:-1])
    assert writes[-1][1] == 3
    assert not pq.with_suffix(".parquet.tmp").exists()
    saved = pd.read_parquet(pq)
    assert list(saved["poster_url"]) == [
        "https://image.tmdb.org/t/p/w500/keep.jpg",
        "https://upload.wikimedia.org/retry.jpg",
        "https://upload.wikimedia.org/missing.jpg",
        "https://placehold.co/500x750/0e1117/e4e4e7?text=Unfound",
    ]
    assert cov == pytest.approx(75.0)
    assert "75.0" in capsys.readouterr().out


def test_backfill_edge_cases_and_crash_flush(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import backend.fetch_posters as fp

    monkeypatch.setenv("TMDB_API_KEY", "env-key")
    calls: list[tuple[str, dict | None]] = []

    def fake_get(url: str, params=None, headers=None, timeout=None):
        calls.append((url, params))
        return _resp(200, {"poster_path": f"/{url.rsplit('/', 1)[-1]}.jpg"})

    monkeypatch.setattr(requests, "get", fake_get)

    empty_pq = tmp_path / "empty.parquet"
    pd.DataFrame({"id": pd.Series([], dtype="int32"), "title": pd.Series([], dtype="string"), "release_year": pd.Series([], dtype="Int16")}).to_parquet(empty_pq, index=False)
    assert fp.backfill_posters(empty_pq, checkpoint_every=0) == 0.0
    assert "poster_url" in pd.read_parquet(empty_pq).columns

    malformed_pq = tmp_path / "malformed.parquet"
    pd.DataFrame({
        "id": pd.Series([501], dtype="int32"),
        "title": pd.Series(["BrokenUrl"], dtype="string"),
        "release_year": pd.Series([2022], dtype="Int16"),
        "poster_url": pd.Series(["https://[broken"], dtype="string"),
    }).to_parquet(malformed_pq, index=False)
    assert fp.backfill_posters(malformed_pq) == pytest.approx(100.0)
    assert pd.read_parquet(malformed_pq).iloc[0]["poster_url"] == "https://image.tmdb.org/t/p/w500/501.jpg"

    calls.clear()
    many_pq = tmp_path / "many.parquet"
    n = 15
    pd.DataFrame({
        "id": pd.Series(list(range(100, 100 + n)), dtype="int32"),
        "title": pd.Series([f"Movie {i}" for i in range(n)], dtype="string"),
        "release_year": pd.Series([2010] * n, dtype="Int16"),
    }).to_parquet(many_pq, index=False)
    assert fp.backfill_posters(many_pq, checkpoint_every=0) == pytest.approx(100.0)
    assert all(p == {"api_key": "env-key"} for _, p in calls)

    calls.clear()
    assert fp.backfill_posters(many_pq) == pytest.approx(100.0)
    assert calls == []

    crash_pq = tmp_path / "crash.parquet"
    pd.DataFrame({
        "id": pd.Series([1, 2], dtype="int32"),
        "title": pd.Series(["OkFilm", "BoomFilm"], dtype="string"),
        "release_year": pd.Series([2020, 2021], dtype="Int16"),
    }).to_parquet(crash_pq, index=False)

    def flaky_resolve(mid: int, title: object, year: object, api_key: str = "") -> str:
        if int(mid) == 2:
            raise RuntimeError("boom")
        return "https://image.tmdb.org/t/p/w500/ok.jpg"

    monkeypatch.setattr(fp, "resolve_poster", flaky_resolve)
    monkeypatch.setattr(fp, "as_completed", lambda futs: [f for f, _ in sorted(futs.items(), key=lambda kv: kv[1])])
    with pytest.raises(RuntimeError, match="boom"):
        fp.backfill_posters(crash_pq, checkpoint_every=10)
    assert not crash_pq.with_suffix(".parquet.tmp").exists()
    flushed = pd.read_parquet(crash_pq)
    assert flushed.iloc[0]["poster_url"] == "https://image.tmdb.org/t/p/w500/ok.jpg"
