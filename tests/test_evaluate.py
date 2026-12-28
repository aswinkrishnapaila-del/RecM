import ast
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "backend" / "evaluate.py"


def _write_artifacts(tmp_path: Path, rows: list[dict], indices: np.ndarray, scores: np.ndarray) -> Path:
    out = tmp_path / "artifacts"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(out / "movies.parquet", index=False)
    np.savez_compressed(out / "top_k_sim.npz", indices=indices.astype(np.int16), scores=scores.astype(np.float16))
    return out


def test_imports_and_line_limit():
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    assert 0 < len(source.splitlines()) < 75
    allowed = sys.stdlib_module_names | {"numpy", "pandas"}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] in allowed, node.module


def test_relevance_rule_guards_empty_and_thresholds():
    from backend.evaluate import is_relevant

    assert not is_relevant("", frozenset(), "", frozenset({"Action", "Drama"}))
    assert not is_relevant("", frozenset(), "", frozenset())
    assert not is_relevant("A", frozenset({"Action", "Adventure", "Sci-Fi"}), "B", frozenset({"Action", "Comedy"}))
    assert is_relevant("A", frozenset({"Action", "Adventure", "Sci-Fi"}), "B", frozenset({"Action", "Sci-Fi"}))
    assert is_relevant("A", frozenset({"Drama"}), "B", frozenset({"Drama", "Crime"}))
    assert is_relevant("Nolan", frozenset({"Sci-Fi"}), "Nolan", frozenset({"Comedy"}))


def test_metrics_hybrid_rerank_ild_and_json_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    from backend.evaluate import evaluate, run_cli

    rows = [
        {"id": 10, "title": "Inception", "director": "Nolan", "genres_list": ["Sci-Fi", "Thriller"], "weighted_score": 8.0, "vote_count": 1000},
        {"id": 20, "title": "Alpha", "director": "Nolan", "genres_list": ["Drama"], "weighted_score": 9.0, "vote_count": 500},
        {"id": 30, "title": "Beta", "director": "Other1", "genres_list": ["Sci-Fi", "Thriller"], "weighted_score": 6.0, "vote_count": 400},
        {"id": 40, "title": "Gamma", "director": "Other2", "genres_list": ["Comedy"], "weighted_score": 9.0, "vote_count": 300},
        {"id": 50, "title": "Delta", "director": "Other3", "genres_list": ["Sci-Fi", "Action"], "weighted_score": 7.5, "vote_count": 200},
        {"id": 60, "title": "Epsilon", "director": "Other4", "genres_list": ["Horror"], "weighted_score": 7.5, "vote_count": 100},
    ]
    indices = np.array(
        [
            [2, 3, 1, 4, 5],
            [0, 2, 3, 4, 5],
            [0, 1, 3, 4, 5],
            [0, 1, 2, 4, 5],
            [0, 1, 2, 3, 5],
            [0, 1, 2, 3, 4],
        ]
    )
    scores = np.array(
        [
            [0.80, 0.72, 0.60, 0.50, 0.40],
            [0.80, 0.70, 0.60, 0.50, 0.40],
            [0.80, 0.70, 0.60, 0.50, 0.40],
            [0.80, 0.70, 0.60, 0.50, 0.40],
            [0.80, 0.70, 0.60, 0.50, 0.40],
            [0.80, 0.70, 0.60, 0.50, 0.40],
        ]
    )
    art = _write_artifacts(tmp_path, rows, indices, scores)
    single = evaluate(art, sample_size=6, random_state=42, top_k=5, quality_weight=0.25)
    assert single["anchors"]["Inception"][0]["title"] == "Gamma"
    assert [r["title"] for r in single["anchors"]["Inception"]] == ["Gamma", "Alpha", "Beta", "Delta", "Epsilon"]
    assert single["metrics"]["catalog_coverage"] == pytest.approx(1.0)
    assert single["metrics"]["avg_query_latency_ms"] >= 0.0

    # Verify exact NDCG@5, Precision@5, Recall@5, and ILD on query 0 alone via 1-query check:
    # For query 0 (relevant catalog items: Alpha, Beta => total_rel=2), reranked: [Gamma(0), Alpha(1), Beta(1), Delta(0), Epsilon(0)]
    q0_dcg = 1.0 / math.log2(3) + 1.0 / math.log2(4)
    q0_idcg = 1.0 / math.log2(2) + 1.0 / math.log2(3)
    pair_jacc = 1.0 / 3.0  # only (Beta={Sci-Fi,Thriller}, Delta={Sci-Fi,Action}) overlaps out of 10 pairs: 1/3
    expected_ild = 1.0 - (pair_jacc / 10.0)
    one_row_art = evaluate(art, sample_size=6, random_state=42, query_indices=[0])
    assert one_row_art["metrics"]["precision_at_5"] == pytest.approx(0.4)
    assert one_row_art["metrics"]["recall_at_5"] == pytest.approx(1.0)
    assert one_row_art["metrics"]["ndcg_at_5"] == pytest.approx(q0_dcg / q0_idcg)
    assert one_row_art["metrics"]["intra_list_diversity"] == pytest.approx(expected_ild)
    assert one_row_art["metrics"]["catalog_coverage"] == pytest.approx(5.0 / 6.0)

    report = run_cli(art)
    captured = capsys.readouterr().out
    assert "Precision@5" in captured and "Inception" in captured and "Gamma" in captured
    saved = json.loads((art / "eval_report.json").read_text(encoding="utf-8"))
    assert saved["metrics"] == report["metrics"]
    assert saved["anchors"] == report["anchors"]


def test_duplicate_anchor_vote_tiebreak_and_constant_weighted_score(tmp_path: Path):
    from backend.evaluate import evaluate

    rows = [
        {"id": 1, "title": "Inception", "director": "Other", "genres_list": [], "weighted_score": 7.0, "vote_count": 5},
        {"id": 2, "title": "Inception", "director": "Nolan", "genres_list": ["Sci-Fi"], "weighted_score": 7.0, "vote_count": 5000},
        {"id": 3, "title": "Followup", "director": "Nolan", "genres_list": ["Sci-Fi"], "weighted_score": 7.0, "vote_count": 900},
        {"id": 4, "title": "Side", "director": "", "genres_list": [], "weighted_score": 7.0, "vote_count": 100},
        {"id": 5, "title": "Extra1", "director": "", "genres_list": [], "weighted_score": 7.0, "vote_count": 50},
        {"id": 6, "title": "Extra2", "director": "X", "genres_list": ["Drama"], "weighted_score": 7.0, "vote_count": 10},
    ]
    indices = np.array([[1, 2, 3, 4, 5], [2, 3, 4, 5, 0], [1, 3, 4, 5, 0], [1, 2, 4, 5, 0], [1, 2, 3, 5, 0], [1, 2, 3, 4, 0]])
    scores = np.full((6, 5), 0.5)
    art = _write_artifacts(tmp_path, rows, indices, scores)
    res = evaluate(art, sample_size=6, query_indices=[1])
    assert "Inception" in res["anchors"] and "Avatar" not in res["anchors"]
    assert res["anchors"]["Inception"][0]["title"] == "Followup"
    assert res["anchors"]["Inception"][0]["hybrid_score"] == pytest.approx(0.75 * 0.5)
    assert res["metrics"]["recall_at_5"] == pytest.approx(1.0)
