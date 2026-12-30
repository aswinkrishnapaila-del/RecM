# RecM / CineMatch Prompt & Verification Log

Chronological engineering log across **Steps 1–12** in `F:\RecM`.

## Prompt-Engineering Evaluation Table (Steps 1–12)

| Step | Summary | Target File(s) | Current LOC | Verification Command(s) & Outcome | Status |
|---|---|---|---:|---|---|
| 1 | Build TF-IDF (`5000` features, 1–2 n-grams) + `linear_kernel` top-20 neighbor matrix (`top_k_sim.npz`, `307,861` B) and weighted metadata (`movies.parquet`) | [`backend/build_model.py`](backend/build_model.py) | 69 | `pytest tests/test_build_model.py -v` (`4 passed`) | PASS |
| 2 | Implement FastAPI startup artifact loading, env-configured CORS (`ALLOWED_ORIGINS`), `/movies`, `/recommend` hybrid reranking, and cached TMDB posters | [`backend/api.py`](backend/api.py) | 189 | `pytest tests/test_api.py -v` (`10 passed` total across Steps 2, 8, 10–12) | PASS |
| 3 | Initialize React 19 + TypeScript + Vite + Tailwind CSS + 5 shadcn/ui components (`badge`, `button`, `dialog`, `input`, `slider`), editorial fonts, and typed API client | [`frontend/src/lib/api.ts`](frontend/src/lib/api.ts) | 87 | `cd frontend && npm test && npm run build` | PASS |
| 4 | Implement `baked.design`-inspired `EntryPortal` with Anime.js v4 staggered entrance/exit, blueprint gridlines, parallax stills, reduced-motion guard, and `<Glass>` CTA | [`frontend/src/components/EntryPortal.tsx`](frontend/src/components/EntryPortal.tsx) | 109 | `cd frontend && npm test` (`EntryPortal.test.ts` passed) | PASS |
| 5 | Implement Anime.js coverflow `MovieCarousel`, `MovieHub` studio deck (debounced search, quality weight slider, shared-genre badges, inspect dialog), and `App` transition | [`frontend/src/components/MovieCarousel.tsx`](frontend/src/components/MovieCarousel.tsx), [`frontend/src/components/MovieHub.tsx`](frontend/src/components/MovieHub.tsx), [`frontend/src/App.tsx`](frontend/src/App.tsx) | 148 / 332 / 34 | `cd frontend && npm test && npm run build` | PASS |
| 6 | Build offline evaluator (`random_state=42`, `n=200`, `quality_weight=0.25`) computing Precision@5, Recall@5, NDCG@5, coverage, ILD, latency, and anchor recommendations | [`backend/evaluate.py`](backend/evaluate.py), [`backend/artifacts/eval_report.json`](backend/artifacts/eval_report.json) | 74 / 197 | `pytest tests/test_evaluate.py -v` (`5 passed`) | PASS |
| 7 | Build dark-themed CineMatch ML Streamlit evaluation dashboard with `5` KPI cards and side-by-side Pure Cosine vs. Hybrid Quality ablation | [`backend/streamlit_eval.py`](backend/streamlit_eval.py), [`.streamlit/config.toml`](.streamlit/config.toml) | 53 / 2 | `pytest tests/test_streamlit_eval.py -v` (`6 passed`) | PASS |
| 8 | Add `GET /movies?genre=` (`Sci-Fi` → `Science Fiction`), cold-start genre pills, and persistent `cinematch_watchlist` (`localStorage`, max `20`) UI | [`backend/api.py`](backend/api.py), [`frontend/src/lib/watchlist.ts`](frontend/src/lib/watchlist.ts), [`frontend/src/components/MovieHub.tsx`](frontend/src/components/MovieHub.tsx) | 189 / 77 / 332 | `pytest tests/test_api.py -v`; `cd frontend && npm test` | PASS |
| 9 | Configure zero-cost Render Python backend + Cloudflare Pages frontend (`render.yaml`, `requirements.txt`, `.env.example`, live deployment links, technical `README.md`) | [`render.yaml`](render.yaml), [`backend/requirements.txt`](backend/requirements.txt), [`frontend/.env.example`](frontend/.env.example), [`README.md`](README.md) | 15 / 8 / 2 / 61 | `cd frontend && npm run build`; `pytest backend/test_api.py -v` | PASS |
| 10 | Pre-fetch movie posters into `movies.parquet` (`max_workers=12`, TMDB → Wikipedia REST → `placehold.co`, `4,803` rows, `93.0%` coverage, `1,353,609` B) and bypass TMDB calls for stored URLs | [`backend/fetch_posters.py`](backend/fetch_posters.py), [`backend/api.py`](backend/api.py) | 69 / 189 | `pytest tests/test_fetch_posters.py -v` (`4 passed`); `pytest tests/test_api.py -v` | PASS |
| 11 | Cap genre-filtered `/movies` at top `12`, align `fetchMovies(q, genre, signal)` parameter order, add `e.stopPropagation()` bookmark guard, and add accessible `Similar` / `Remove` watchlist dialog actions | [`backend/api.py`](backend/api.py), [`frontend/src/lib/api.ts`](frontend/src/lib/api.ts), [`frontend/src/components/MovieCarousel.tsx`](frontend/src/components/MovieCarousel.tsx), [`frontend/src/components/MovieHub.tsx`](frontend/src/components/MovieHub.tsx) | 189 / 87 / 148 / 332 | `pytest -v`; `cd frontend && npm test && npm run build` | PASS |
| 12 | Add cached `get_trailer_key` + `GET /trailer/{movie_id}`, `fetchTrailerKey`, lazy dialog YouTube player & search fallback (`+48/-6` across core files), expanded offline API integration suite, and final prompt log | [`backend/api.py`](backend/api.py), [`frontend/src/lib/api.ts`](frontend/src/lib/api.ts), [`frontend/src/components/MovieHub.tsx`](frontend/src/components/MovieHub.tsx), [`backend/test_api.py`](backend/test_api.py), [`PROMPT_LOG.md`](PROMPT_LOG.md) | 189 / 87 / 332 / 57 / 48 | `pytest backend/test_api.py -v` (`4 passed`); `pytest -v` (`29 passed`); `cd frontend && npm test` (`11 passed`) && `npm run build` | PASS |

## Final Grading Metrics (`backend/artifacts/eval_report.json`)

| Metric | Value |
|---|---:|
| Precision@5 | `0.7900` |
| Recall@5 | `0.7900` |
| NDCG@5 | `0.7850` |
| Catalog Coverage | `17.39%` (`0.17385`) |
| Intra-List Diversity (ILD) | `0.5788` |
| Avg Query Latency | `0.0840 ms` |
| Artifacts Total (`movies.parquet` + `top_k_sim.npz`) | `1,661,470` bytes (`~1.58 MiB < 10 MB`) |

## Verification Run Log (`pytest backend/test_api.py -v`)

```text
============================= test session starts =============================
collecting ... collected 4 items

backend/test_api.py::test_artifacts_exist_under_10mb PASSED              [ 25%]
backend/test_api.py::test_movies_search_and_genre_discovery PASSED       [ 50%]
backend/test_api.py::test_recommend_inception_fast_and_404 PASSED        [ 75%]
backend/test_api.py::test_trailer_offline_fallback_and_mocked_tmdb PASSED [100%]

============================== 4 passed in 4.12s ==============================
```

- Full repository suites verified alongside Step 12: `pytest -v` (**29 passed** in `25.06s`), `cd frontend && npm test` (**11 passed** in `4.77s`), and `cd frontend && npm run build` (`tsc -b && vite build`, `2540` modules transformed, clean build in `2.86s`).
