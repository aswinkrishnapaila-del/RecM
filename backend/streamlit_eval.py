from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
ANCHORS = ("The Dark Knight", "Inception", "Avatar", "Toy Story", "The Matrix")


def _genres(val: object) -> list[str]:
    return [str(g) for g in val] if isinstance(val, (list, tuple, np.ndarray)) else []


def precision_at_k(df: pd.DataFrame, indices: np.ndarray, anchor_idx: int, k: int = 5) -> float:
    """Fraction of top-k neighbors sharing at least one genre with the anchor movie."""
    anchor_genres = set(_genres(df.iloc[anchor_idx]["genres_list"]))
    nbrs = indices[anchor_idx][:k] if k > 0 else []
    if len(nbrs) == 0 or not anchor_genres:
        return 0.0
    hits = sum(bool(anchor_genres & set(_genres(df.iloc[int(j)]["genres_list"]))) for j in nbrs)
    return hits / len(nbrs)


def main() -> None:
    df = pd.read_parquet(ARTIFACTS / "movies.parquet").reset_index(drop=True)
    with np.load(ARTIFACTS / "top_k_sim.npz") as sim:
        indices, scores = sim["indices"], sim["scores"]
    st.title("RecM Evaluation: Precision@5 & Anchor Inspector")
    top_idx_by_title = df.sort_values("vote_count", ascending=False).drop_duplicates("title")
    title_to_idx = dict(zip(top_idx_by_title["title"], top_idx_by_title.index))
    anchor_scores = [precision_at_k(df, indices, title_to_idx[t], k=5) for t in ANCHORS if t in title_to_idx]
    st.metric("Mean Anchor Precision@5", f"{np.mean(anchor_scores):.2%}" if anchor_scores else "N/A")
    choice = st.selectbox("Anchor Movie", top_idx_by_title["title"].tolist())
    idx = int(title_to_idx[choice])
    st.metric("Selected Precision@5", f"{precision_at_k(df, indices, idx, k=5):.2%}")
    anchor_genres = set(_genres(df.iloc[idx]["genres_list"]))
    rows = [
        {
            "title": df.iloc[int(j)]["title"],
            "director": df.iloc[int(j)]["director"],
            "similarity": round(float(s), 4),
            "weighted_score": round(float(df.iloc[int(j)]["weighted_score"]), 3),
            "shared_genres": ", ".join(g for g in _genres(df.iloc[int(j)]["genres_list"]) if g in anchor_genres),
        }
        for j, s in zip(indices[idx][:5], scores[idx][:5])
    ]
    st.dataframe(pd.DataFrame(rows), width="stretch")


if __name__ == "__main__":
    main()
