# `backend/api.py` & `backend/streamlit_eval.py` Design

## Intent & Why
Expose the prebuilt TMDB 5000 similarity and metadata artifacts over a fast, CORS-enabled FastAPI service (`backend/api.py`) for frontend clients on `http://localhost:5173`, alongside a compact Streamlit evaluation script (`backend/streamlit_eval.py`) to inspect Precision@5 and anchor recommendations.

## Constraints & Approved Decisions
- Load `backend/artifacts/movies.parquet` and `backend/artifacts/top_k_sim.npz` once at FastAPI startup via `lifespan` into `app.state`.
- Enable `CORSMiddleware` for `http://localhost:5173`.
- Keep code concise and clean without sacrificing correctness or validation.
- **`GET /movies?q=`:** Empty `q` returns top 12 movies sorted by `vote_count` descending. Non-empty `q` returns top 15 case-insensitive substring matches on `title` (prioritizing exact/prefix matches, then `vote_count` descending).
- **`GET /recommend?title=...&top_n=10&quality_weight=0.25`:**
  - Case-insensitive exact `title` lookup, breaking duplicate titles (`Batman`, `The Host`, `Out of the Blue`) by highest `vote_count`; raises HTTP 404 when not found.
  - Bounds: `top_n` in `[1, 20]` (`422` otherwise) and `quality_weight` in `[0.0, 1.0]` (`422` otherwise).
  - Min-max normalize `weighted_score` across `movies.parquet` to `[0, 1]` at startup, then rerank the 20 neighbors via `(1 - quality_weight) * similarity + quality_weight * quality_norm`.
  - Return `selected` movie metadata (with poster) and top `top_n` `recommendations` (including `similarity`, `hybrid_score`, `shared_genres`, `poster_url`, and metadata).
- **TMDB Posters:** Fetch via TMDB API v3 (`https://api.themoviedb.org/3/movie/{id}`, `timeout=2.5`, `@lru_cache(maxsize=512)` keyed cleanly so missing `TMDB_API_KEY` does not pollute cache). Return `https://image.tmdb.org/t/p/w500{poster_path}`, or an inline `data:image/svg+xml;utf8,...` fallback URL when `TMDB_API_KEY` is missing, `poster_path` is null, or the request fails/times out.
- **`backend/streamlit_eval.py`:** Compact (~25–35 lines) Streamlit app reading the same artifacts, computing `Precision@5` where a neighbor is relevant if it shares `>= 1` genre with the anchor movie, and showing mean `Precision@5` across curated anchors plus interactive anchor inspection.
