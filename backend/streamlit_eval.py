import json, os
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

try:
    from backend.evaluate import _rerank, evaluate
except ModuleNotFoundError:
    from evaluate import _rerank, evaluate


@st.cache_data
def _load(artifacts_dir: str) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray, dict]:
    """Load catalog artifacts and cached evaluation metrics (running evaluate() if missing)."""
    df = pd.read_parquet((art := Path(artifacts_dir)) / "movies.parquet").reset_index(drop=True)
    with np.load(art / "top_k_sim.npz") as sim:
        indices, scores = sim["indices"], sim["scores"]
    ws = df["weighted_score"].astype(float).to_numpy() if len(df) else np.empty(0, dtype=float)
    lo, hi = (float(fin.min()), float(fin.max())) if len(fin := ws[np.isfinite(ws)]) else (0.0, 0.0)
    q_norm = np.where(np.isfinite(ws) & (hi > lo), (ws - lo) / (hi - lo if hi > lo else 1.0), 0.0)
    report = json.loads(p.read_text(encoding="utf-8")) if (p := art / "eval_report.json").exists() else evaluate(art)
    return df, indices, scores, q_norm, report["metrics"]


def main() -> None:
    """Render CineMatch ML evaluation KPIs and interactive hybrid reranking ablation."""
    st.set_page_config(page_title="CineMatch ML Evaluation", layout="wide")
    df, indices, scores, q_norm, m = _load(os.getenv("RECM_ARTIFACTS_DIR") or str(Path(__file__).resolve().parent / "artifacts"))
    st.title("CineMatch ML Evaluation")
    for col, (lbl, val) in zip(st.columns(5), (("Precision@5", f"{m['precision_at_5']:.4f}"), ("NDCG@5", f"{m['ndcg_at_5']:.4f}"), ("Catalog Coverage", f"{m['catalog_coverage']:.2%}"), ("Diversity", f"{m['intra_list_diversity']:.4f}"), ("Avg Latency (ms)", f"{m['avg_query_latency_ms']:.4f}"))):
        col.metric(lbl, val)
    st.subheader("Hybrid Reranking Ablation")
    if df.empty or (ranked := df[df["title"].fillna("").astype(str).str.strip() != ""].sort_values("vote_count", ascending=False, kind="stable").drop_duplicates("title")).empty:
        st.info("No catalog artifacts found.")
        return
    title = st.selectbox("Select Movie", ranked["title"].astype(str).tolist())
    qw = st.slider("Quality Weight", 0.0, 0.5, 0.25, 0.05)
    idx = int(dict(zip(ranked["title"].astype(str), ranked.index))[title])
    for col, heading, weight in zip(st.columns(2), ("Pure Cosine Similarity (`quality_weight=0.0`)", f"Hybrid Quality Ranking (`quality_weight={qw:.2f}`)"), (0.0, qw)):
        col.markdown(f"**{heading}**")
        rows = [{"title": str(df.iloc[int(j)]["title"]), "director": "" if pd.isna(df.iloc[int(j)]["director"]) else str(df.iloc[int(j)]["director"]), "similarity": round(float(s), 4), "weighted_score": round(float(df.iloc[int(j)]["weighted_score"]), 3), "hybrid_score": round(float(h), 4)} for j, s, h in zip(*_rerank(idx, indices, scores, q_norm, weight, 10))] if len(indices) and len(indices[idx]) else []
        col.dataframe(pd.DataFrame(rows, columns=["title", "director", "similarity", "weighted_score", "hybrid_score"]), width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
