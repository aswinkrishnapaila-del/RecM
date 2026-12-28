import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd, streamlit as st

(_root := str(Path(__file__).resolve().parents[1])) in sys.path or sys.path.append(_root)
from backend.evaluate import _rerank, evaluate

KPIS = (("Precision@5", "precision_at_5", ".4f"), ("NDCG@5", "ndcg_at_5", ".4f"), ("Catalog Coverage", "catalog_coverage", ".2%"), ("Diversity", "intra_list_diversity", ".4f"), ("Avg Latency (ms)", "avg_query_latency_ms", ".4f"))


@st.cache_data
def _cached(artifacts_dir: str, sig: tuple) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray, dict]:
    df = pd.read_parquet((art := Path(artifacts_dir)) / "movies.parquet").reset_index(drop=True)
    with np.load(art / "top_k_sim.npz") as sim:
        indices, scores = sim["indices"], sim["scores"]
    ws = df["weighted_score"].astype(float).to_numpy() if len(df) else np.empty(0, dtype=float)
    lo, hi = (float(fin.min()), float(fin.max())) if len(fin := ws[np.isfinite(ws)]) else (0.0, 0.0)
    q_norm = np.where(np.isfinite(ws) & (hi > lo), (ws - lo) / (hi - lo if hi > lo else 1.0), 0.0)
    try:
        raw = json.loads((art / "eval_report.json").read_text(encoding="utf-8"))
        metrics = {k: float(m[k]) for _, k, _ in KPIS} if isinstance(raw, dict) and isinstance((m := raw.get("metrics")), dict) and all(isinstance(m.get(k), (int, float)) and not isinstance(m.get(k), bool) and np.isfinite(m[k]) for _, k, _ in KPIS) else evaluate(art)["metrics"]
    except (OSError, ValueError, TypeError):
        metrics = evaluate(art)["metrics"]
    return df, indices, scores, q_norm, metrics


def load_eval_state(artifacts_dir: Path | str) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray, dict]:
    """Load catalog artifacts and cached metrics, keyed on artifact file metadata."""
    return _cached(str(art := Path(artifacts_dir)), tuple((s.st_mtime_ns, s.st_size) if p.exists() and (s := p.stat()) else None for p in (art / n for n in ("movies.parquet", "top_k_sim.npz", "eval_report.json"))))


def main() -> None:
    """Render CineMatch ML evaluation KPIs and interactive hybrid reranking ablation."""
    st.set_page_config(page_title="CineMatch ML Evaluation", layout="wide")
    df, indices, scores, q_norm, m = load_eval_state(os.getenv("RECM_ARTIFACTS_DIR") or Path(__file__).resolve().parent / "artifacts")
    st.title("CineMatch ML Evaluation")
    for col, (lbl, k, fmt) in zip(st.columns(5), KPIS):
        col.metric(lbl, format(m[k], fmt))
    st.subheader("Hybrid Reranking Ablation")
    if df.empty or (ranked := df[df["title"].fillna("").astype(str).str.strip() != ""].sort_values("vote_count", ascending=False, kind="stable").drop_duplicates("title")).empty:
        st.info("No catalog artifacts found.")
    else:
        title = st.selectbox("Select Movie", ranked["title"].astype(str).tolist())
        qw = st.slider("Quality Weight", 0.0, 0.5, 0.25, 0.05)
        idx = int(dict(zip(ranked["title"].astype(str), ranked.index))[title])
        for col, heading, weight in zip(st.columns(2), ("Pure Cosine Similarity (`quality_weight=0.0`)", f"Hybrid Quality Ranking (`quality_weight={qw:.2f}`)"), (0.0, qw)):
            col.markdown(f"**{heading}**")
            rows = [{"title": str(df.iloc[int(j)]["title"]), "director": "" if pd.isna(df.iloc[int(j)]["director"]) else str(df.iloc[int(j)]["director"]), "similarity": round(float(s), 4), "weighted_score": None if pd.isna(w := df.iloc[int(j)]["weighted_score"]) else round(float(w), 3), "hybrid_score": round(float(h), 4)} for j, s, h in zip(*_rerank(idx, indices, scores, q_norm, weight, 10))] if len(indices) and len(indices[idx]) else []
            col.dataframe(pd.DataFrame(rows, columns=["title", "director", "similarity", "weighted_score", "hybrid_score"]), width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
