# Genre Discovery, Watchlist & API Benchmark Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute task-by-task using strict RED-GREEN-REFACTOR TDD.

**Goal:** Add `GET /movies?genre=...`, cold-start genre pills + `cinematch_watchlist` (`localStorage`, max 20) header modal/toggles in `MovieHub`/`MovieCarousel`, live integration tests in [backend/test_api.py](../../../backend/test_api.py) (`~35` lines), and [PROMPT_LOG.md](../../../PROMPT_LOG.md).

**Architecture:** Precompute casefolded genre sets and `weighted_score`-sorted index order in [backend/api.py](../../../backend/api.py) lifespan; extend `fetchMovies` in [frontend/src/lib/api.ts](../../../frontend/src/lib/api.ts); share a safe `Movie & Partial<Recommendation>` card type in [frontend/src/components/MovieCarousel.tsx](../../../frontend/src/components/MovieCarousel.tsx) and wire genre/watchlist controls in [frontend/src/components/MovieHub.tsx](../../../frontend/src/components/MovieHub.tsx).

**Tech Stack:** FastAPI, pandas, numpy, React 19, TypeScript, shadcn/ui `Dialog`/`Badge`/`Button`, Lucide icons, Vite, pytest.

**Spec:** [2026-12-28-genre-watchlist-design.md](../specs/2026-12-28-genre-watchlist-design.md)

## Global Constraints
- Net additions across `backend/api.py` and `frontend/src/components/MovieHub.tsx` `< 65` lines.
- Genres supported in UI pills: `("Sci-Fi", "Thriller", "Animation", "Drama", "Action", "Crime")`.
- Watchlist key: `"cinematch_watchlist"`, capped at `20` movies.
- `backend/test_api.py` `~35` lines, passes `pytest backend/test_api.py`.

## Review Focus
- `GET /movies?genre=Sci-Fi` aliases `"sci-fi"` to `"science fiction"` so TMDB `"Science Fiction"` films match cleanly.
- `GET /movies?genre=Drama` sorts descending by `weighted_score` (tie-broken by `vote_count`), while `q` keeps exact/prefix tie-breaking.
- Genre-browsed `Movie` items without `hybrid_score`/`shared_genres` render `★ <vote_average>` cleanly in `MovieCarousel` and `Dialog` (never `NaN% MATCH`).
- Card bookmark button in `MovieCarousel` is a sibling of the inspect `<button>` (no nested buttons) and is disabled when `opacity === 0`.
- `cinematch_watchlist` survives corrupt `localStorage` JSON, deduplicates by `id`, and evicts entries past 20.

---

### Task 1: Commit Spec & Plan
- Create and commit [2026-12-28-genre-watchlist-design.md](../specs/2026-12-28-genre-watchlist-design.md) and this plan.

### Task 2: Write Failing Tests (`RED`) & `backend/test_api.py`
- Add genre query tests (`Sci-Fi` alias, top-rated order, `q`+`genre`, unknown genre `[]`) in `tests/test_api.py`.
- Add `fetchMovies(..., genre)` test in `frontend/src/lib/api.test.ts` and genre-pill + `cinematch_watchlist` (`max 20`, malformed JSON, card toggle without `NaN%`, Watchlist dialog) assertions in `frontend/src/components/MovieHub.test.ts`.
- Create `backend/test_api.py` (`~35` lines) against real `backend/artifacts/`.
- Run tests and verify expected failures (`RED`) on the unimplemented features.

### Task 3: Implement Backend & Frontend Changes (`GREEN`) & `PROMPT_LOG.md`
- Implement `genre` support in `backend/api.py`, `genre` arg in `frontend/src/lib/api.ts`, card bookmark & `Partial<Recommendation>` guard in `frontend/src/components/MovieCarousel.tsx`, and genre pills + watchlist state/dialog in `frontend/src/components/MovieHub.tsx` (`< 65` added lines across `api.py` + `MovieHub.tsx`).
- Measure exact LOC & run verification across `pytest -v`, `pytest backend/test_api.py -v`, `npm test`, `npm run lint`, and `npm run build`; record verified results in `PROMPT_LOG.md`.
- Run CodeRabbit + Senior Code Reviewer audit, fix any Critical/Important findings, merge to `main`, verify merged tests, and push to GitHub.
