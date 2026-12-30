import ast
import sys
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "backend" / "fetch_posters.py"


def _resp(status: int = 200, payload: dict | None = None) -> Mock:
    r = Mock()
    r.status_code = status
    r.json.return_value = payload or {}
    return r


def test_imports_and_line_limit():
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    assert 0 < len(source.splitlines()) < 70
    assert "max_workers=12" in source
    allowed = sys.stdlib_module_names | {"pandas", "requests"}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module and node.module.split(".")[0] in allowed


def test_resolve_poster_precedence_encoding_and_na_year(monkeypatch: pytest.MonkeyPatch):
    from backend.fetch_posters import resolve_poster

    calls: list[tuple[str, dict | None]] = []

    def fake_get(url: str, params=None, headers=None, timeout=None):
        calls.append((url, headers))
        if "themoviedb.org" in url:
            return _resp(200, {"poster_path": "/tmdb.jpg"})
        if "Inception_(2010_film)" in url:
            assert headers and "User-Agent" in headers and "python-requests" not in headers["User-Agent"].lower()
            return _resp(200, {"thumbnail": {"source": "https://upload.wikimedia.org/inception.jpg"}})
        if "Face%2FOff_(1997_film)" in url:
            return _resp(404)
        if url.endswith("/Face%2FOff"):
            return _resp(429) if len([c for c in calls if c[0] == url]) == 1 else _resp(200, {"thumbnail": {"source": "https://upload.wikimedia.org/faceoff.jpg"}})
        return _resp(404)

    monkeypatch.setattr(requests, "get", fake_get)
    assert resolve_poster(27205, "Inception", 2010, api_key="secret-k") == "https://image.tmdb.org/t/p/w500/tmdb.jpg"
    assert resolve_poster(27205, "Inception", 2010, api_key="") == "https://upload.wikimedia.org/inception.jpg"
    assert resolve_poster(754, "Face/Off", 1997, api_key="") == "https://upload.wikimedia.org/faceoff.jpg"
    assert resolve_poster(999, "Unknown Film", pd.NA, api_key="") == "https://placehold.co/500x750/0e1117/e4e4e7?text=Unknown%20Film"
    assert not any("_(<NA>_film)" in u for u, _ in calls)


def test_backfill_resumable_checkpoints_and_coverage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    from backend.fetch_posters import backfill_posters

    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    pq = tmp_path / "movies.parquet"
    df = pd.DataFrame({
        "id": pd.Series([1, 2, 3, 4], dtype="int32"),
        "title": pd.Series(["Existing", "RetryMe", "MissingNA", "Unfound"], dtype="string"),
        "release_year": pd.Series([2000, 2005, pd.NA, 2020], dtype="Int16"),
        "poster_url": pd.Series([
            "https://image.tmdb.org/t/p/w500/keep.jpg",
            "https://placehold.co/500x750/0e1117/e4e4e7?text=RetryMe",
            pd.NA,
            "",
        ], dtype="string"),
    })
    df.to_parquet(pq, index=False)

    requested_urls: list[str] = []

    def fake_get(url: str, params=None, headers=None, timeout=None):
        requested_urls.append(url)
        if "RetryMe" in url:
            return _resp(200, {"thumbnail": {"source": "https://upload.wikimedia.org/retry.jpg"}})
        if "MissingNA" in url:
            return _resp(200, {"thumbnail": {"source": "https://upload.wikimedia.org/missing.jpg"}})
        return _resp(404)

    monkeypatch.setattr(requests, "get", fake_get)
    writes: list[int] = []
    orig_to_parquet = pd.DataFrame.to_parquet

    def spy_to_parquet(self, path, *args, **kwargs):
        writes.append(len(self))
        return orig_to_parquet(self, path, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_parquet", spy_to_parquet)
    cov = backfill_posters(pq, checkpoint_every=2)

    assert not any("Existing" in u for u in requested_urls)
    assert len(writes) >= 2  # checkpoint at 2 + final flush
    saved = pd.read_parquet(pq)
    assert list(saved["poster_url"]) == [
        "https://image.tmdb.org/t/p/w500/keep.jpg",
        "https://upload.wikimedia.org/retry.jpg",
        "https://upload.wikimedia.org/missing.jpg",
        "https://placehold.co/500x750/0e1117/e4e4e7?text=Unfound",
    ]
    assert cov == pytest.approx(75.0)
    out = capsys.readouterr().out
    assert "75.0" in out
