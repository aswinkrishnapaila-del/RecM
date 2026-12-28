# Offline Evaluation Script (`backend/evaluate.py`) Design

## Goal
Implement [backend/evaluate.py](file:///f:/RecM/backend/evaluate.py) using only the Python standard library, `numpy`, and `pandas` (strictly `< 75` lines) to benchmark RecM's hybrid recommendation model (`quality_weight=0.25`, top-5) and export metrics plus anchor qualitative results to [eval_report.json](file:///f:/RecM/backend/artifacts/eval_report.json).

## Ground-Truth & Reranking Rules
- **Artifacts:** Load `movies.parquet` (`reset_index(drop=True)`) and `top_k_sim.npz` (`indices`, `scores`).
- **Quality Normalization:** Min-max normalize `weighted_score` across the catalog into `[0, 1]` (`0.0` when constant), matching `backend/api.py`.
- **Hybrid Rerank:** Score top-20 neighbors via `(1 - quality_weight) * similarity + quality_weight * quality_norm[nbrs]`, stable-sorted descending, sliced to top 5.
- **Relevance Rule `(query, candidate)`:** Relevant when `candidate != query` and either:
  1. Both have the same non-empty director (`q_dir != "" and q_dir == c_dir`), or
  2. Query has at least 1 genre and `len(q_genres & c_genres) >= min(2, len(q_genres))`.

## Metrics & Anchors (`sample_size=200`, `random_state=42`, `top_k=5`)
- **Precision@5:** Mean fraction of top-5 recommendations marked relevant.
- **Recall@5 (capped):** Mean `hits / min(len(recs), total_relevant)` across queries (`0.0` when `total_relevant == 0`).
- **NDCG@5:** Mean `DCG@5 / IDCG@5` using binary relevance `1 / log2(rank + 2)`.
- **Catalog Coverage:** `len(unique recommended movie IDs) / len(catalog)`.
- **Intra-List Diversity (ILD):** Mean `1 - avg_pairwise_jaccard(genres)` over unordered pairs in each top-5 list (`0.0` overlap when both movies lack genres).
- **Average Query Latency (ms):** Mean `time.perf_counter()` duration of per-query hybrid reranking only (excluding startup load and full-catalog ground-truth counting).
- **Anchors:** Top-5 hybrid results for `"Inception"`, `"The Dark Knight"`, `"Toy Story"`, `"Interstellar"`, and `"Avatar"` (resolved by case-insensitive exact match, highest `vote_count` first), printed alongside a summary table and written as `{"metrics": {...}, "anchors": {...}}` to `backend/artifacts/eval_report.json`.
