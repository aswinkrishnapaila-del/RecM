# Genre Discovery, Watchlist & API Benchmark Design

## Goal
Extend [backend/api.py](../../../backend/api.py) (`GET /movies?genre=...`) and [frontend/src/components/MovieHub.tsx](../../../frontend/src/components/MovieHub.tsx) with cold-start genre discovery pills and a `localStorage`-persisted watchlist (`cinematch_watchlist`, max 20), plus create [backend/test_api.py](../../../backend/test_api.py) (`~35` lines) and [PROMPT_LOG.md](../../../PROMPT_LOG.md).

## Architecture
- **Backend (`backend/api.py`):**
  - Precompute `genres_set` (`{g.strip().casefold()}`) and `rating_order` (`weighted_score` descending, tie-broken by `vote_count` descending via stable argsort over `vote_order`).
  - Add optional `genre: str = ""` query param on `GET /movies`, normalizing `"sci-fi"` -> `"science fiction"` so TMDB's `"Science Fiction"` matches `Sci-Fi` queries cleanly. When `genre` is set, filter `rating_order` by normalized genre (intersected with `q` if non-empty, preserving exact/prefix `q` boost) and return up to 15 matches.
- **Frontend (`api.ts`, `MovieCarousel.tsx`, `MovieHub.tsx`):**
  - Update `fetchMovies(q = "", signal?, genre = "")` in [frontend/src/lib/api.ts](../../../frontend/src/lib/api.ts).
  - Render genre pills (`Sci-Fi`, `Thriller`, `Animation`, `Drama`, `Action`, `Crime`) below the search header in [frontend/src/components/MovieHub.tsx](../../../frontend/src/components/MovieHub.tsx); selecting a pill calls `fetchMovies("", signal, genre)` and populates `MovieCarousel` immediately. Toggling an active pill or picking a seed clears genre-browse mode.
  - Persist up to 20 deduplicated films in `localStorage` (`cinematch_watchlist`) with guarded JSON parsing, expose a compact `Watchlist (N)` `<Dialog>` trigger in the header, and add bookmark toggles inside the movie detail `<Dialog>` and as sibling buttons on cards in [frontend/src/components/MovieCarousel.tsx](../../../frontend/src/components/MovieCarousel.tsx) (`MovieCarousel` displays `★ <vote_average>` when `hybrid_score` is absent on genre-browsed films).
- **Combined diff cap:** Keep net additions across [backend/api.py](../../../backend/api.py) and [frontend/src/components/MovieHub.tsx](../../../frontend/src/components/MovieHub.tsx) under 65 lines.
- **Integration suite (`backend/test_api.py`, `~35` lines):** Verify live `movies.parquet` + `top_k_sim.npz` existence & total size `< 10 MB`, `GET /movies?q=Inception` (`200` + valid poster URLs), `GET /recommend?title=Inception&quality_weight=0.25` (`10` results in `< 50 ms` with offline TMDB fallback), and `GET /recommend?title=NonExistentMovie123` (`404`).
- **Prompt log (`PROMPT_LOG.md`):** Record Steps 1–8, target files, measured LOC counts, exact verification commands, and outcomes.
