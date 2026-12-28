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


def test_nan_weighted_score_and_review_focus_edge_cases(tmp_path: Path):
    from backend.evaluate import evaluate

    # 1) NaN in weighted_score must not collapse finite normalization to 0.0
    rows = [
        {"id": 1, "title": "Inception", "director": "D0", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 10},
        {"id": 2, "title": "NanFilm", "director": "D1", "genres_list": ["Comedy"], "weighted_score": float("nan"), "vote_count": 10},
        {"id": 3, "title": "TopFilm", "director": "D2", "genres_list": ["Drama"], "weighted_score": 9.0, "vote_count": 10},
        {"id": 4, "title": "EmptyA", "director": "", "genres_list": [], "weighted_score": 6.0, "vote_count": 10},
        {"id": 5, "title": "EmptyB", "director": "", "genres_list": [], "weighted_score": 6.0, "vote_count": 10},
        {"id": 6, "title": "ActionHit1", "director": "D3", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 10},
        {"id": 7, "title": "ActionHit2", "director": "D4", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 10},
        {"id": 8, "title": "ActionHit3", "director": "D5", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 10},
        {"id": 9, "title": "ActionHit4", "director": "D6", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 10},
        {"id": 10, "title": "ActionHit5", "director": "D7", "genres_list": ["Action"], "weighted_score": 6.0, "vote_count": 10},
    ]
    # Note: index 0 appears in its own neighbor row -> _rerank must exclude self
    nbrs = np.tile(np.array([0, 2, 1, 3, 4, 5]), (10, 1))
    nbrs[3] = [3, 0, 1, 2, 4, 5]
    sims = np.tile(np.array([0.99, 0.50, 0.80, 0.30, 0.20, 0.10]), (10, 1))
    art = _write_artifacts(tmp_path / "nan_case", rows, nbrs, sims)

    nan_res = evaluate(art, sample_size=10, quality_weight=0.5, query_indices=[0])
    # TopFilm (ws=9.0 -> q_norm=1.0): 0.5*0.50 + 0.5*1.0 = 0.75 vs NanFilm (q_norm=0.0): 0.5*0.80 = 0.40
    assert nan_res["anchors"]["Inception"][0]["title"] == "TopFilm"
    assert nan_res["anchors"]["Inception"][0]["hybrid_score"] == pytest.approx(0.75)
    assert nan_res["metrics"]["precision_at_5"] == pytest.approx(0.2)  # 1 hit (ActionHit1) / 5
    assert nan_res["metrics"]["recall_at_5"] == pytest.approx(0.2)  # total_rel=5 -> min(5,5)=5 -> 1/5
    assert nan_res["metrics"]["intra_list_diversity"] == pytest.approx(1.0)  # disjoint + empty pairs => 0 overlap

    # Non-default quality_weight=0.0 restores raw similarity order (NanFilm=0.80 beats TopFilm=0.50)
    qw0_res = evaluate(art, quality_weight=0.0, query_indices=[0])
    assert qw0_res["anchors"]["Inception"][0]["title"] == "NanFilm"
    assert qw0_res["metrics"]["catalog_coverage"] == pytest.approx(0.5)

    # Zero-relevant query (EmptyA has empty director and genres) -> Precision=0, Recall=0, NDCG=0
    zero_res = evaluate(art, quality_weight=0.5, query_indices=[3])
    assert zero_res["metrics"]["recall_at_5"] == pytest.approx(0.0)
    assert zero_res["metrics"]["ndcg_at_5"] == pytest.approx(0.0)

    # 2) Duplicate equal-vote_count mixed-case anchor tie-break + sampled subset determinism
    tie_rows = [
        {"id": 1, "title": "inception", "director": "FirstDir", "genres_list": ["Drama"], "weighted_score": 8.0, "vote_count": 500},
        {"id": 2, "title": "INCEPTION", "director": "SecondDir", "genres_list": ["Drama"], "weighted_score": 8.0, "vote_count": 500},
        {"id": 3, "title": "CandA", "director": "FirstDir", "genres_list": [], "weighted_score": 8.0, "vote_count": 100},
        {"id": 4, "title": "CandB", "director": "SecondDir", "genres_list": [], "weighted_score": 8.0, "vote_count": 100},
    ]
    tie_nbrs = np.array([[2, 3, 1], [3, 2, 0], [0, 1, 3], [1, 0, 2]])
    tie_sims = np.full((4, 3), 0.5)
    art_tie = _write_artifacts(tmp_path / "tie", tie_rows, tie_nbrs, tie_sims)
    sub_a = evaluate(art_tie, sample_size=2, random_state=42, top_k=3)
    sub_b = evaluate(art_tie, sample_size=2, random_state=42, top_k=3)
    quality_keys = ("precision_at_5", "recall_at_5", "ndcg_at_5", "catalog_coverage", "intra_list_diversity")
    assert {k: sub_a["metrics"][k] for k in quality_keys} == {k: sub_b["metrics"][k] for k in quality_keys}
    # Equal vote_count tie picks row 0 ("FirstDir"); verify TopFilm NaN check cleanly handles constant scores & anchors
    assert sub_a["anchors"]["Inception"][0]["title"] == "CandA"

    # 3) Empty and 1-row catalogs do not fail
    empty_art = _write_artifacts(tmp_path / "empty", [], np.empty((0, 0)), np.empty((0, 0)))
    assert evaluate(empty_art)["metrics"]["precision_at_5"] == 0.0
    one_art = _write_artifacts(tmp_path / "one", [rows[0]], np.array([[0]]), np.array([[1.0]]))
    assert evaluate(one_art)["metrics"]["precision_at_5"] == 0.0
