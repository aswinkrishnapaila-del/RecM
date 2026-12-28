# `backend/build_model.py` Design

## Intent & Why
Build a compact, self-contained model-building pipeline (`backend/build_model.py`) over the TMDB 5000 dataset so downstream recommendation and API layers can serve fast top-20 content similarity lookups and movie metadata from precomputed artifacts under 10 MB total.

## Constraints
- `backend/build_model.py` may import ONLY Python standard library, `pandas`, `numpy`, and `scikit-learn`.
- `backend/build_model.py` must stay under 75 lines.
- Running `python backend/build_model.py` must produce `backend/artifacts/top_k_sim.npz` (`int16` indices, `float16` scores) and `backend/artifacts/movies.parquet` with total size under 10 MB.

## Approaches Considered
1. **Vectorized `np.argpartition` + compact dtypes (`pyarrow` Parquet backend in `.venv`)** *(chosen)*: Uses `uv` with `.venv` (Python 3.14 + `pandas`, `numpy`, `scikit-learn`, `pyarrow`, `kagglehub`, `pytest`), vectorized `argpartition` for $O(N^2)$ top-20 extraction without Python loops, `int16`/`float16` `.npz` compression, and `pyarrow`-backed `.parquet` with native `list<string>` and `Int16`. Fastest runtime, smallest artifact size, zero direct non-allowed imports in `build_model.py`.
2. **`fastparquet` backend**: Less reliable with nested list columns (`genres_list`) in pandas 3.0. Rejected.
3. **Full `np.argsort` over `(N, N)` matrix**: Slower $O(N^2 \log N)$ sort when only top 20 neighbors are needed. Rejected.

## Approved Defaults & Decisions
- **Dataset download:** Populated into `backend/data/` via `kagglehub.dataset_download("tmdb/tmdb-movie-metadata")` in the environment setup step (outside `build_model.py`).
- **Merge & cleaning:** Select `["movie_id", "cast", "crew"]` from credits to avoid duplicate `title` columns, inner-merge on `id = movie_id`, deduplicate on `id`, reset index `0..N-1`, fill missing `overview` with `""`, parse `release_year` as nullable `Int16`.
- **Token extraction & `tags`:** Parse `genres`, `keywords`, `cast` (top 3), `crew` (first `"Director"`) via `ast.literal_eval`. Strip spaces inside multi-word tokens across all four and lowercase; construct `tags` as `director*3 + genres*2 + cast*2 + keywords*2 + overview*1`.
- **Similarity matrix:** `TfidfVectorizer(max_features=5000, stop_words="english", ngram_range=(1, 2))` -> `linear_kernel`, mask diagonal to `-1.0`, extract top `min(20, N - 1)` sorted descending; save `indices` (`int16`) and `scores` (`float16`) in `top_k_sim.npz`.
- **Weighted score:** IMDb Bayesian weighted rating `v/(v+m)*R + m/(v+m)*C` with `m = vote_count.quantile(0.90)` and `C = vote_average.mean()`.
- **Metadata output:** Columns `id`, `title`, `overview`, `genres_list`, `director`, `release_year`, `vote_average`, `vote_count`, `weighted_score`, saved with `index=False`.
