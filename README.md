# CineMatch (`RecM`)

Content-based and quality-aware movie recommender built on the TMDB 5000 dataset (`4,803` films).

## Live Deployment

- **Frontend (Cloudflare Pages):** https://cinematch-8wg.pages.dev
- **Backend API (Render Free Tier):** https://cinematch-api-uf7i.onrender.com

## Architecture

- **Offline Ranking Pipeline ([`backend/build_model.py`](backend/build_model.py)):** Merges TMDB movie and credit metadata, extracts stripped multi-word tokens (`director` ×3, `genres` ×2, top 3 `cast` ×2, `keywords` ×2, `overview` ×1), vectorizes with `TfidfVectorizer(max_features=5000, stop_words="english", ngram_range=(1, 2))`, computes cosine similarity via `linear_kernel`, and persists only the top-20 neighbors (`int16` indices, `float16` scores) in `backend/artifacts/top_k_sim.npz` plus compact metadata with Bayesian IMDb-style `weighted_score` in `backend/artifacts/movies.parquet` (`1,506,399` bytes total, tracked in Git).
- **Inference API ([`backend/api.py`](backend/api.py)):** FastAPI service loading artifacts once on startup. Serves `GET /movies` (popular top-12, prefix/exact-ranked search, or `weighted_score`-ranked `?genre=` discovery with `"sci-fi"` → `"science fiction"` aliasing) and `GET /recommend` using hybrid reranking:

  $$S_{\text{hybrid}} = (1 - w)\,\text{similarity} + w\,\tilde{q}$$

  where $\tilde{q}$ is min-max normalized `weighted_score` in $[0, 1]$ and $w = \text{quality\_weight} \in [0, 1]$. TMDB posters are fetched concurrently with `lru_cache(maxsize=512)` and a `2.5s` timeout, falling back to an inline SVG when `TMDB_API_KEY` is unset or unreachable.
- **Web Frontend ([`frontend/`](frontend/)):** React 19 + TypeScript + Vite + Tailwind CSS v4 + shadcn/ui (`badge`, `button`, `dialog`, `input`, `slider`), featuring an editorial studio `EntryPortal` (`@samasante/liquid-glass` optics + Anime.js `createScope`/`createTimeline`), a keyboard-accessible coverflow `MovieCarousel`, cold-start genre discovery pills, a live `quality_weight` slider, and a `localStorage`-persisted watchlist (`cinematch_watchlist`, max `20` items).
- **Offline Evaluation & Dashboard ([`backend/evaluate.py`](backend/evaluate.py), [`backend/streamlit_eval.py`](backend/streamlit_eval.py)):** Evaluates `200` sampled queries (`random_state=42`, `quality_weight=0.25`, top-5) against a deterministic director-or-genre relevance rule (same non-empty director or `>= min(2, len(query_genres))` shared genres) and exposes a dark-themed Streamlit dashboard comparing Pure Cosine Similarity vs. Hybrid Quality Ranking side by side.

## Evaluation Benchmarks

Measured from [`backend/artifacts/eval_report.json`](backend/artifacts/eval_report.json) (`200` sampled films, `random_state=42`, `top_k=5`, `quality_weight=0.25`):

| Metric | Value |
|---|---|
| Precision@5 | `0.7900` (`0.79`) |
| Recall@5 (capped) | `0.7900` (`0.79`) |
| NDCG@5 | `0.7850` (`0.785033`) |
| Catalog Coverage | `17.39%` (`0.17385`) |
| Intra-List Diversity | `0.5788` (`0.578837`) |
| Avg Query Latency | `0.0840 ms` (`0.084037`) |

## Local Setup (3 Commands)

Run each command in a **separate terminal from the repository root**:

```bash
pip install -r backend/requirements.txt && uvicorn backend.api:app --reload
cd frontend && npm install && npm run dev
streamlit run backend/streamlit_eval.py
```

Verify test suites (from repo root; install dev test packages matching `pyproject.toml`):

```bash
pip install "pytest>=9.0" "httpx>=0.28" && pytest -v && pytest backend/test_api.py -v
cd frontend && npm test && npm run lint && npm run build
```

## Deployment (Zero-Cost Split Stack)

- **Backend (Render Free Web Service):** Configured via [`render.yaml`](render.yaml) (`runtime: python`, `plan: free`, `buildCommand: pip install -r backend/requirements.txt`, `startCommand: uvicorn backend.api:app --host 0.0.0.0 --port $PORT`, `healthCheckPath: /movies`). Prebuilt `backend/artifacts/movies.parquet` and `backend/artifacts/top_k_sim.npz` are tracked in Git (`backend/data/*.csv` remains ignored).
- **Frontend (Cloudflare Pages):** Root directory `frontend`, build command `npm run build`, output directory `dist`.

| Service | Variable | Required | Default / Example |
|---|---|---|---|
| Render | `PYTHON_VERSION` | No | `3.11.9` (pinned in `render.yaml`) |
| Render | `ALLOWED_ORIGINS` | Recommended | `https://cinematch-8wg.pages.dev` (comma-separated; defaults to `*`) |
| Render | `TMDB_API_KEY` | No | Unset uses inline SVG fallback poster |
| Cloudflare | `VITE_API_URL` | Yes | `https://cinematch-api-uf7i.onrender.com` (see [`frontend/.env.example`](frontend/.env.example)) |
