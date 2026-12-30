# Poster Prefetcher Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute task-by-task using strict RED-GREEN-REFACTOR TDD.

**Goal:** Implement [backend/fetch_posters.py](../../../backend/fetch_posters.py) (`< 70` lines, stdlib + `pandas` + `requests` only) and update [backend/api.py](../../../backend/api.py) to serve stored `poster_url` values directly with live fallback only when missing.

**Architecture:** Extract `resolve_poster(movie_id, title, release_year, api_key)` and `backfill_posters(parquet_path, checkpoint_every=500)` in `backend/fetch_posters.py`; add `_stored_poster` and `_resolve_posters` in `backend/api.py` shared by `/movies` and `/recommend` plus `_movie_dict`.

**Tech Stack:** Python 3 stdlib (`os`, `pathlib`, `time`, `urllib.parse`, `concurrent.futures`), `pandas`, `requests`, FastAPI, `pytest`.

**Spec:** [2026-12-30-fetch-posters-design.md](../specs/2026-12-30-fetch-posters-design.md)

## Global Constraints
- `backend/fetch_posters.py` `< 70` lines, using ONLY Python stdlib, `pandas`, and `requests`.
- `ThreadPoolExecutor(max_workers=12)`, checkpoints every `500` rows to `movies.parquet`, prints progress + coverage %, and final `movies.parquet` `< 10 MB`.

## Review Focus
- `pd.NA` in `release_year` (`Int16`) skips `({year}_film)` without `TypeError`.
- Special characters in titles (`Face/Off`, `M*A*S*H`) encode cleanly for Wikipedia and `placehold.co`.
- Resumable filter skips existing non-placeholder `http*` URLs and retries `placehold.co` / `NaN` / empty rows.
- Network timeouts / `404` / malformed JSON never abort batch execution; HTTP `429` backs off briefly once.
- `api.py` serves `row["poster_url"]` without calling `fetch_poster_url` / `requests.get`, falling back cleanly when column/value is absent.

---

### Task 1: Commit Spec & Plan
- Stage and commit [2026-12-30-fetch-posters-design.md](../specs/2026-12-30-fetch-posters-design.md) and this plan.

### Task 2: Write Failing TDD Tests (`RED`)
- Create `tests/test_fetch_posters.py` covering line limit (`< 70`), allowed imports (`stdlib | {"pandas", "requests"}`), TMDB precedence, Wikipedia `({year}_film)` -> `{title}` -> `placehold.co` fallback, special chars / `<NA>` year, resume skip + retry `placehold.co`, and `checkpoint_every` saving.
- Update `tests/test_api.py` testing stored `poster_url` bypasses `fetch_poster_url` while blank/missing rows still invoke fallback.
- Confirm tests FAIL (`RED`).

### Task 3: Implement & Run Backfill (`GREEN`)
- Implement `backend/fetch_posters.py` (`< 70` lines) and update `backend/api.py`.
- Verify all unit tests PASS (`GREEN`).
- Run `python backend/fetch_posters.py` on `backend/artifacts/movies.parquet`, verify `movies.parquet < 10 MB`, `pytest -v`, `pytest backend/test_api.py -v`, run CodeRabbit + Senior Code Reviewer audit, fix any Critical/Important findings, merge into `main`, and push to GitHub.
