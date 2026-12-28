import ast
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "backend" / "build_model.py"


def _write_csvs(tmp_path: Path, movies_rows: list[dict], credits_rows: list[dict]) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(movies_rows).to_csv(data_dir / "tmdb_5000_movies.csv", index=False)
    pd.DataFrame(credits_rows).to_csv(data_dir / "tmdb_5000_credits.csv", index=False)
    return data_dir


def test_imports_and_line_limit():
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    assert len(source.splitlines()) < 75
    tree = ast.parse(source)
    allowed = sys.stdlib_module_names | {"pandas", "numpy", "sklearn"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] in allowed, node.module


def test_extracts_metadata_and_handles_edge_cases(tmp_path: Path):
    from backend.build_model import build_model

    movies = [
        {
            "id": 1,
            "title": "Inception",
            "overview": "A thief steals corporate secrets through dream-sharing.",
            "genres": json.dumps([{"name": "Science Fiction"}, {"name": "Action"}]),
            "keywords": json.dumps([{"name": "dream world"}, {"name": "subconscious"}]),
            "release_date": "2010-07-16",
            "vote_average": 8.1,
            "vote_count": 14000,
        },
        {
            "id": 2,
            "title": "Silent Void",
            "overview": None,
            "genres": "not-valid-json",
            "keywords": "",
            "release_date": None,
            "vote_average": 0.0,
            "vote_count": 0,
        },
        {
            "id": 3,
            "title": "Interstellar",
            "overview": "Explorers travel through a wormhole in space.",
            "genres": json.dumps([{"name": "Science Fiction"}]),
            "keywords": json.dumps([{"name": "wormhole"}]),
            "release_date": "bad-date",
            "vote_average": 8.2,
            "vote_count": 11000,
        },
    ]
    credits = [
        {
            "movie_id": 1,
            "title": "Inception",
            "cast": json.dumps([
                {"name": "Leonardo DiCaprio"},
                {"name": "Joseph Gordon-Levitt"},
                {"name": "Elliot Page"},
                {"name": "Tom Hardy"},
            ]),
            "crew": json.dumps([
                {"job": "Producer", "name": "Emma Thomas"},
                {"job": "Director", "name": "Christopher Nolan"},
            ]),
        },
        {"movie_id": 2, "title": "Silent Void", "cast": None, "crew": "[]"},
        {
            "movie_id": 3,
            "title": "Interstellar",
            "cast": json.dumps([{"name": "Matthew McConaughey"}]),
            "crew": json.dumps([{"job": "Director", "name": "Christopher Nolan"}]),
        },
    ]
    data_dir = _write_csvs(tmp_path, movies, credits)
    out_dir = tmp_path / "artifacts"
    npz_path, parquet_path = build_model(data_dir, out_dir)

    meta = pd.read_parquet(parquet_path)
    expected_cols = [
        "id",
        "title",
        "overview",
        "genres_list",
        "director",
        "release_year",
        "vote_average",
        "vote_count",
        "weighted_score",
    ]
    assert list(meta.columns) == expected_cols
    assert meta.loc[0, "director"] == "Christopher Nolan"
    assert list(meta.loc[0, "genres_list"]) == ["Science Fiction", "Action"]
    assert int(meta.loc[0, "release_year"]) == 2010
    assert pd.isna(meta.loc[1, "release_year"])
    assert pd.isna(meta.loc[2, "release_year"])
    assert meta.loc[1, "overview"] == ""
    assert meta.loc[1, "director"] == ""
    assert np.isfinite(meta["weighted_score"]).all()

    sim = np.load(npz_path)
    assert sim["indices"].dtype == np.int16
    assert sim["scores"].dtype == np.float16
    assert sim["indices"].shape == (3, 2)
    assert sim["scores"].shape == (3, 2)
    for i in range(3):
        assert i not in sim["indices"][i]
        assert sim["scores"][i, 0] >= sim["scores"][i, 1]


def test_tag_weighting_prioritizes_director_and_strips_spaces(tmp_path: Path):
    from backend.build_model import build_model

    movies = [
        {
            "id": 10,
            "title": "Target",
            "overview": "alphacue",
            "genres": json.dumps([{"name": "Beta Genre"}]),
            "keywords": json.dumps([{"name": "gamma kw"}]),
            "release_date": "2020-01-01",
            "vote_average": 7.0,
            "vote_count": 100,
        },
        {
            "id": 11,
            "title": "SameDirector",
            "overview": "uniqueone",
            "genres": json.dumps([{"name": "Unrelated One"}]),
            "keywords": json.dumps([{"name": "kwone"}]),
            "release_date": "2020-01-01",
            "vote_average": 7.0,
            "vote_count": 100,
        },
        {
            "id": 12,
            "title": "SameGenre",
            "overview": "uniquetwo",
            "genres": json.dumps([{"name": "Beta Genre"}]),
            "keywords": json.dumps([{"name": "kwtwo"}]),
            "release_date": "2020-01-01",
            "vote_average": 7.0,
            "vote_count": 100,
        },
        {
            "id": 13,
            "title": "SameOverview",
            "overview": "alphacue",
            "genres": json.dumps([{"name": "Unrelated Three"}]),
            "keywords": json.dumps([{"name": "kwthree"}]),
            "release_date": "2020-01-01",
            "vote_average": 7.0,
            "vote_count": 100,
        },
        {
            "id": 14,
            "title": "FourthCastExcluded",
            "overview": "uniquefour",
            "genres": json.dumps([{"name": "Unrelated Four"}]),
            "keywords": json.dumps([{"name": "kwfour"}]),
            "release_date": "2020-01-01",
            "vote_average": 7.0,
            "vote_count": 100,
        },
    ]
    credits = [
        {
            "movie_id": 10,
            "title": "Target",
            "cast": json.dumps([
                {"name": "Actor One"},
                {"name": "Actor Two"},
                {"name": "Actor Three"},
                {"name": "Fourth Actor"},
            ]),
            "crew": json.dumps([{"job": "Director", "name": "Christopher Nolan"}]),
        },
        {
            "movie_id": 11,
            "title": "SameDirector",
            "cast": json.dumps([{"name": "Someone A"}]),
            "crew": json.dumps([{"job": "Director", "name": "Christopher Nolan"}]),
        },
        {
            "movie_id": 12,
            "title": "SameGenre",
            "cast": json.dumps([{"name": "Someone B"}]),
            "crew": json.dumps([{"job": "Director", "name": "Director B"}]),
        },
        {
            "movie_id": 13,
            "title": "SameOverview",
            "cast": json.dumps([{"name": "Someone C"}]),
            "crew": json.dumps([{"job": "Director", "name": "Director C"}]),
        },
        {
            "movie_id": 14,
            "title": "FourthCastExcluded",
            "cast": json.dumps([{"name": "Fourth Actor"}]),
            "crew": json.dumps([{"job": "Director", "name": "Director D"}]),
        },
    ]
    data_dir = _write_csvs(tmp_path, movies, credits)
    npz_path, _ = build_model(data_dir, tmp_path / "artifacts")
    sim = np.load(npz_path)

    ranked = list(sim["indices"][0])
    assert ranked.index(1) < ranked.index(2) < ranked.index(3)
    assert float(sim["scores"][0, ranked.index(4)]) == pytest.approx(0.0, abs=1e-3)


def test_deduplicates_ids_and_guards_int16_overflow(tmp_path: Path):
    from backend.build_model import build_model

    movies = [
        {
            "id": 100,
            "title": "Dup",
            "overview": "hello world",
            "genres": "[]",
            "keywords": "[]",
            "release_date": "2019-01-01",
            "vote_average": 6.0,
            "vote_count": 50,
        },
        {
            "id": 100,
            "title": "Dup",
            "overview": "hello world",
            "genres": "[]",
            "keywords": "[]",
            "release_date": "2019-01-01",
            "vote_average": 6.0,
            "vote_count": 50,
        },
        {
            "id": 101,
            "title": "Other",
            "overview": "hello cosmos",
            "genres": "[]",
            "keywords": "[]",
            "release_date": "2020-01-01",
            "vote_average": 7.0,
            "vote_count": 60,
        },
    ]
    credits = [
        {"movie_id": 100, "title": "Dup", "cast": "[]", "crew": "[]"},
        {"movie_id": 101, "title": "Other", "cast": "[]", "crew": "[]"},
    ]
    data_dir = _write_csvs(tmp_path, movies, credits)
    npz_path, parquet_path = build_model(data_dir, tmp_path / "artifacts")
    meta = pd.read_parquet(parquet_path)
    sim = np.load(npz_path)
    assert len(meta) == 2
    assert sim["indices"].shape == (2, 1)

    too_many_m = [
        {
            "id": i,
            "title": f"M{i}",
            "overview": "x",
            "genres": "[]",
            "keywords": "[]",
            "release_date": "2020-01-01",
            "vote_average": 5.0,
            "vote_count": 10,
        }
        for i in range(32768)
    ]
    too_many_c = [{"movie_id": i, "title": f"M{i}", "cast": "[]", "crew": "[]"} for i in range(32768)]
    big_dir = _write_csvs(tmp_path / "big", too_many_m, too_many_c)
    with pytest.raises(ValueError, match="int16"):
        build_model(big_dir, tmp_path / "big_out")
