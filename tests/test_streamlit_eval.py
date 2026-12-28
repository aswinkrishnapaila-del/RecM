import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "backend" / "streamlit_eval.py"
CONFIG_PATH = ROOT / ".streamlit" / "config.toml"


def _write_artifacts(tmp_path: Path, rows: list[dict], indices: np.ndarray, scores: np.ndarray, report: dict | None = None) -> Path:
    art = tmp_path / "artifacts"
    art.mkdir(parents=True, exist_ok=True)
    cols = ["id", "title", "director", "genres_list", "weighted_score", "vote_count"]
    pd.DataFrame(rows, columns=cols if not rows else None).to_parquet(art / "movies.parquet", index=False)
    np.savez_compressed(art / "top_k_sim.npz", indices=indices.astype(np.int16), scores=scores.astype(np.float16))
    if report is not None:
        (art / "eval_report.json").write_text(json.dumps(report), encoding="utf-8")
    return art


def test_line_limit_and_dark_theme_config():
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    assert 0 < len(source.splitlines()) < 55
    assert "CineMatch ML Evaluation" in source
    assert 'layout="wide"' in source or "layout='wide'" in source
    assert "st.columns(5)" in source
    assert CONFIG_PATH.exists(), ".streamlit/config.toml must configure native dark theme"
    cfg = tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    assert cfg.get("theme", {}).get("base") == "dark"


def test_apptest_loads_report_kpis_and_ablation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    rows = [
        {"id": 1, "title": "SeedFilm", "director": "D0", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 5000},
        {"id": 2, "title": "NanFilm", "director": "D1", "genres_list": ["Comedy"], "weighted_score": float("nan"), "vote_count": 100},
        {"id": 3, "title": "TopFilm", "director": "D2", "genres_list": ["Drama"], "weighted_score": 9.0, "vote_count": 200},
        {"id": 4, "title": "ExtraFilm", "director": "D3", "genres_list": ["Horror"], "weighted_score": 7.0, "vote_count": 50},
        {"id": 5, "title": "SeedFilm", "director": "D4", "genres_list": ["Sci-Fi"], "weighted_score": 6.0, "vote_count": 5},
    ]
    indices = np.array([[2, 1, 3, 4], [0, 2, 3, 4], [0, 1, 3, 4], [0, 1, 2, 4], [3, 2, 1, 0]])
    scores = np.tile(np.array([0.50, 0.80, 0.30, 0.10]), (5, 1))
    report = {"metrics": {"precision_at_5": 0.8123, "recall_at_5": 0.8123, "ndcg_at_5": 0.8456, "catalog_coverage": 0.25, "intra_list_diversity": 0.6111, "avg_query_latency_ms": 0.1234}, "anchors": {}}
    art = _write_artifacts(tmp_path, rows, indices, scores, report)
    monkeypatch.setenv("RECM_ARTIFACTS_DIR", str(art))
    st.cache_data.clear()

    at = AppTest.from_file(str(SCRIPT_PATH)).run()
    assert not at.exception
    assert len(at.metric) == 5
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Precision@5"] == "0.8123"
    assert metrics["NDCG@5"] == "0.8456"
    assert metrics["Catalog Coverage"] == "25.00%"
    assert metrics["Diversity"] == "0.6111"
    assert metrics["Avg Latency (ms)"] == "0.1234"
    assert at.selectbox[0].value == "SeedFilm"
    assert at.slider[0].value == pytest.approx(0.25)
    assert at.slider[0].min == 0.0 and at.slider[0].max == 0.5
    assert len(at.dataframe) == 2
    assert at.dataframe[0].value.iloc[0]["title"] == "NanFilm"
    assert at.dataframe[1].value.iloc[0]["title"] == "TopFilm"

    at.slider[0].set_value(0.0).run()
    assert not at.exception
    assert at.dataframe[1].value.equals(at.dataframe[0].value)

    at.slider[0].set_value(0.5).run()
    assert not at.exception
    assert at.dataframe[1].value.iloc[0]["title"] == "TopFilm"


def test_apptest_auto_runs_evaluate_when_report_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from backend.evaluate import evaluate

    rows = [
        {"id": 1, "title": "SeedFilm", "director": "D0", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 500},
        {"id": 2, "title": "MatchFilm", "director": "D0", "genres_list": ["Action"], "weighted_score": 8.0, "vote_count": 300},
        {"id": 3, "title": "OtherFilm", "director": "D2", "genres_list": ["Drama"], "weighted_score": 7.0, "vote_count": 100},
    ]
    indices = np.array([[1, 2], [0, 2], [1, 0]])
    scores = np.array([[0.9, 0.2], [0.9, 0.3], [0.3, 0.2]])
    art = _write_artifacts(tmp_path, rows, indices, scores, report=None)
    expected = evaluate(art)["metrics"]
    monkeypatch.setenv("RECM_ARTIFACTS_DIR", str(art))
    st.cache_data.clear()

    at = AppTest.from_file(str(SCRIPT_PATH)).run()
    assert not at.exception
    assert len(at.metric) == 5
    assert at.metric[0].value == f"{expected['precision_at_5']:.4f}"
    assert at.metric[1].value == f"{expected['ndcg_at_5']:.4f}"
    assert len(at.dataframe) == 2
    assert not (art / "eval_report.json").exists()  # read-only missing-report fallback shouldn't mutate repo disk unless run_cli called


def test_apptest_handles_empty_catalog_gracefully(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    art = _write_artifacts(tmp_path, [], np.empty((0, 0)), np.empty((0, 0)), report=None)
    monkeypatch.setenv("RECM_ARTIFACTS_DIR", str(art))
    st.cache_data.clear()

    at = AppTest.from_file(str(SCRIPT_PATH)).run()
    assert not at.exception
    assert len(at.metric) == 5
    assert len(at.info) == 1 and "No catalog artifacts found." in at.info[0].value
    assert len(at.dataframe) == 0


def test_corrupt_report_fallback_stale_cache_and_nullable_na(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from backend.evaluate import evaluate
    from backend.streamlit_eval import load_eval_state

    # Nullable Float64 pd.NA in weighted_score + corrupt report payloads
    art = tmp_path / "artifacts"
    art.mkdir()
    df = pd.DataFrame({
        "id": pd.Series([1, 2], dtype="int32"),
        "title": pd.Series(["Alpha", "Beta"], dtype="string"),
        "director": pd.Series(["D1", "D1"], dtype="string"),
        "genres_list": [["Action"], ["Action"]],
        "weighted_score": pd.Series([8.0, pd.NA], dtype="Float64"),
        "vote_count": pd.Series([100, 50], dtype="int32"),
    })
    df.to_parquet(art / "movies.parquet", index=False)
    np.savez_compressed(art / "top_k_sim.npz", indices=np.array([[1], [0]], dtype=np.int16), scores=np.array([[0.8], [0.8]], dtype=np.float16))
    expected = evaluate(art)["metrics"]
    monkeypatch.setenv("RECM_ARTIFACTS_DIR", str(art))

    for bad_text in ("", "{bad", "null", "{}", json.dumps({"metrics": {"precision_at_5": 0.5}})):
        (art / "eval_report.json").write_text(bad_text, encoding="utf-8")
        at = AppTest.from_file(str(SCRIPT_PATH)).run()
        assert not at.exception, f"Failed for corrupt payload: {bad_text!r}"
        assert at.metric[0].value == f"{expected['precision_at_5']:.4f}"
        assert pd.isna(at.dataframe[0].value.iloc[0]["weighted_score"])

    # Stale cache must invalidate automatically when eval_report.json updates WITHOUT cache_data.clear()
    (art / "eval_report.json").write_text(json.dumps({"metrics": {**expected, "precision_at_5": 0.9123}}), encoding="utf-8")
    assert load_eval_state(art)[4]["precision_at_5"] == pytest.approx(0.9123)

    # Constant & all-NaN weighted_score render cleanly with 0 exceptions
    for scores_col in (pd.Series([7.0, 7.0], dtype="float32"), pd.Series([np.nan, np.nan], dtype="float32")):
        df_deg = df.copy()
        df_deg["weighted_score"] = scores_col
        df_deg.to_parquet(art / "movies.parquet", index=False)
        at_deg = AppTest.from_file(str(SCRIPT_PATH)).run()
        assert not at_deg.exception and len(at_deg.dataframe) == 2


def test_direct_cli_import_without_repo_root_on_syspath(tmp_path: Path):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    proc = subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path = [{str(ROOT / 'backend')!r}] + [p for p in sys.path if p != {str(ROOT)!r}]; import streamlit_eval; assert callable(streamlit_eval.load_eval_state)"],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
