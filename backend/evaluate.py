import json
import math
import time
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
ANCHORS = ("Inception", "The Dark Knight", "Toy Story", "Interstellar", "Avatar")
METRICS = ("precision_at_5", "recall_at_5", "ndcg_at_5", "catalog_coverage", "intra_list_diversity", "avg_query_latency_ms")


def is_relevant(q_dir: str, q_genres: frozenset[str], c_dir: str, c_genres: frozenset[str]) -> bool:
    """Return True if candidate shares non-empty director or min(2, len(q_genres)) genres."""
    return bool(q_dir and q_dir == c_dir) or (bool(q_genres) and len(q_genres & c_genres) >= min(2, len(q_genres)))


def _rerank(idx: int, indices: np.ndarray, scores: np.ndarray, q_norm: np.ndarray, qw: float, k: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mask = indices[idx] != idx
    nbrs, sims = indices[idx][mask], scores[idx][mask].astype(float)
    hyb = (1.0 - qw) * sims + qw * q_norm[nbrs]
    order = np.argsort(-hyb, kind="stable")[:k]
    return nbrs[order], sims[order], hyb[order]


def evaluate(artifacts_dir: Path = ARTIFACTS, quality_weight: float = 0.25, sample_size: int = 200, random_state: int = 42, top_k: int = 5, query_indices: list[int] | None = None) -> dict:
    """Evaluate top-k hybrid recommendations across sampled queries and anchor titles."""
    df = pd.read_parquet(artifacts_dir / "movies.parquet").reset_index(drop=True)
    if df.empty:
        return {"metrics": dict.fromkeys(METRICS, 0.0), "anchors": {}}
    with np.load(artifacts_dir / "top_k_sim.npz") as sim:
        indices, scores = sim["indices"], sim["scores"]
    ws = df["weighted_score"].astype(float).to_numpy()
    lo, hi = (float(fin.min()), float(fin.max())) if len(fin := ws[np.isfinite(ws)]) else (0.0, 0.0)
    q_norm = np.where(np.isfinite(ws) & (hi > lo), (ws - lo) / (hi - lo if hi > lo else 1.0), 0.0)
    dirs, titles, ids = df["director"].fillna("").astype(str).tolist(), df["title"].fillna("").astype(str).tolist(), [int(x) for x in df["id"]]
    genres = [frozenset(str(g) for g in val) if isinstance(val, (list, tuple, np.ndarray)) else frozenset() for val in df["genres_list"]]
    q_idxs = list(query_indices) if query_indices is not None else [int(i) for i in df.sample(n=min(sample_size, len(df)), random_state=random_state).index]
    stats, covered = [], set()
    for qi in q_idxs:
        t0 = time.perf_counter()
        top_idx, _, _ = _rerank(qi, indices, scores, q_norm, quality_weight, top_k)
        lat_ms = (time.perf_counter() - t0) * 1000.0
        recs = [int(j) for j in top_idx]
        covered.update(ids[j] for j in recs)
        qd, qg = dirs[qi], genres[qi]
        total_rel = sum(1 for ci in range(len(df)) if ci != qi and is_relevant(qd, qg, dirs[ci], genres[ci]))
        rels = [int(is_relevant(qd, qg, dirs[j], genres[j])) for j in recs]
        hits = sum(rels)
        ideal = sum(1.0 / math.log2(r + 2) for r in range(min(len(recs), total_rel)))
        pairs = [len(genres[a] & genres[b]) / len(genres[a] | genres[b]) if (genres[a] or genres[b]) else 0.0 for a, b in combinations(recs, 2)]
        stats.append((hits / len(recs) if recs else 0.0, hits / min(len(recs), total_rel) if total_rel and recs else 0.0, sum(v / math.log2(r + 2) for r, v in enumerate(rels)) / ideal if ideal else 0.0, 1.0 - (sum(pairs) / len(pairs)) if pairs else 0.0, lat_ms))
    means = np.mean(stats, axis=0) if stats else np.zeros(5)
    exact = {k: int(i) for i in np.argsort(-df["vote_count"].fillna(0).to_numpy(), kind="stable")[::-1] if (k := titles[int(i)].strip().casefold())}
    anchors = {name: [{"id": ids[int(j)], "title": titles[int(j)], "director": dirs[int(j)], "similarity": round(float(s), 4), "hybrid_score": round(float(h), 4)} for j, s, h in zip(*_rerank(ai, indices, scores, q_norm, quality_weight, top_k))] for name in ANCHORS if (ai := exact.get(name.casefold())) is not None}
    return {"metrics": {k: round(float(v), 6) for k, v in zip(METRICS, (means[0], means[1], means[2], len(covered) / len(df), means[3], means[4]))}, "anchors": anchors}


def run_cli(artifacts_dir: Path = ARTIFACTS) -> dict:
    """Run evaluation, print summary table and anchors, and write eval_report.json."""
    report = evaluate(artifacts_dir)
    (artifacts_dir / "eval_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Metric                    | Value\n" + "-" * 38)
    for label, key, fmt in (("Precision@5", "precision_at_5", ".4f"), ("Recall@5", "recall_at_5", ".4f"), ("NDCG@5", "ndcg_at_5", ".4f"), ("Catalog Coverage", "catalog_coverage", ".2%"), ("Intra-List Diversity", "intra_list_diversity", ".4f"), ("Avg Query Latency (ms)", "avg_query_latency_ms", ".4f")):
        print(f"{label:<25} | {format(report['metrics'][key], fmt)}")
    for anchor, rows in report["anchors"].items():
        print(f"\nAnchor: {anchor}\n" + "\n".join(f"  - {r['title']} ({r['director']}) | sim={r['similarity']:.4f} hybrid={r['hybrid_score']:.4f}" for r in rows))
    return report


if __name__ == "__main__":
    run_cli()
