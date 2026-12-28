# `backend/api.py` & `backend/streamlit_eval.py` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and test `backend/api.py` and `backend/streamlit_eval.py` on top of `backend/artifacts/` on branch `feat/api-and-eval`.

**Architecture:** `backend/api.py` loads `movies.parquet` and `top_k_sim.npz` once in FastAPI `lifespan`, precomputes min-max normalized `quality_norm` and lowercase titles, and serves `/movies` and `/recommend` with TMDB poster caching and inline SVG fallback. `backend/streamlit_eval.py` reads the same artifacts and exposes a pure `precision_at_k` helper alongside Streamlit controls.

**Tech Stack:** Python 3.14, FastAPI 0.128, uvicorn 0.40, pandas 3.0, numpy 2.3, requests 2.33, streamlit, httpx, pytest

**Spec:** `docs/superpowers/specs/2026-12-28-api-and-eval-design.md`

## Review Focus
- Startup artifacts missing or corrupted -> clear `FileNotFoundError` at startup; `TestClient` used inside `with` context so `lifespan` always runs.
- Duplicate movie titles (`Batman`, `The Host`, `Out of the Blue`) -> deterministic selection of highest `vote_count` row on `/recommend`; case-insensitive matching with whitespace trimmed.
- NaN/nullable fields (`release_year` `<NA>`, empty `genres_list`, zero `weighted_score` span if uniform synthetic data) -> JSON-safe Python `int | None` / `list[str]`, and `quality_norm` guarded against division by zero (`span == 0`).
- TMDB poster failure modes (missing `TMDB_API_KEY`, HTTP 404/500, `requests.Timeout`, missing `poster_path`) -> returns valid `data:image/svg+xml` URL without crashing `/movies` or `/recommend`, and `@lru_cache(maxsize=512)` caches TMDB API lookups without poisoning behavior when key is added later.
- Parameter validation (`top_n` outside `[1, 20]`, `quality_weight` outside `[0.0, 1.0]`, unknown `title`, blank `title`) -> HTTP 422 / 404 cleanly.

---

### Task 1: Branch & Dependency Setup

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Create `feat/api-and-eval` off `feat/build-model`, commit spec/plan/pyproject, install `streamlit`**
  Run: `git -c safe.directory=F:/RecM switch -c feat/api-and-eval && git add pyproject.toml docs/ && git commit -m "chore: add API/eval spec, plan, and dependencies"` and `uv pip install --python E:\Python\python.exe streamlit`

---

### Task 2: TDD Failing Tests (`tests/test_api.py` + `tests/test_streamlit_eval.py`) (RED)

**Files:**
- Create: `tests/test_api.py`

**Interfaces:**
- Consumes: `backend.api.app`, `backend.api.create_app(artifacts_dir)`, `backend.api.fetch_poster_url`, `backend.streamlit_eval.precision_at_k`

- [ ] **Step 1: Write failing tests in `tests/test_api.py`**
  Verify:
  1. CORS header `Access-Control-Allow-Origin: http://localhost:5173` on `/movies` and preflight `OPTIONS`.
  2. `GET /movies` empty `q` returns 12 movies sorted by `vote_count` desc; `GET /movies?q=bat` returns <= 15 matches with prefix matches prioritized.
  3. `GET /recommend` returns `selected` + `recommendations` (length `top_n`), min-max normalizes `weighted_score` to `[0, 1]` before hybrid blend, verifies `quality_weight=0.0` vs `1.0` changes ranking, verifies `shared_genres`, breaks duplicate titles by `vote_count`, handles `<NA>` `release_year`, and returns 404 for unknown titles / 422 for invalid params.
  4. Poster fetching returns TMDB `w500` URL when `TMDB_API_KEY` set & API succeeds, caches via `@lru_cache(maxsize=512)`, and falls back to `data:image/svg+xml` on missing key or `requests.Timeout` (`timeout=2.5` asserted).
  5. `precision_at_k` in `backend/streamlit_eval.py` computes `>= 1` shared genre relevance accurately over real/synthetic artifacts.
- [ ] **Step 2: Run pytest to verify RED**
  Run: `pytest tests/test_api.py -v`
  Expected: FAIL (`ModuleNotFoundError: No module named 'backend.api'`).

---

### Task 3: Implement `backend/api.py` & `backend/streamlit_eval.py` (GREEN)

**Files:**
- Create: `backend/api.py`
- Create: `backend/streamlit_eval.py`

- [ ] **Step 1: Implement `backend/api.py` cleanly (~55-65 lines) and `backend/streamlit_eval.py` (~25-32 lines)**
- [ ] **Step 2: Run full `pytest -v` suite**
  Expected: All tests in `tests/test_build_model.py` and `tests/test_api.py` PASS.
- [ ] **Step 3: Live smoke-test FastAPI endpoints against real `backend/artifacts/` and verify `streamlit_eval.py` imports/evaluates cleanly**
- [ ] **Step 4: Commit on `feat/api-and-eval`**

---

### Task 4: Quality Gate — CodeRabbit & Final Review

- [ ] **Step 1: Run `coderabbit review --agent --base feat/build-model --dir F:\RecM` and Senior Code Reviewer subagent**
- [ ] **Step 2: Fix any Critical/Important findings via TDD RED→GREEN and re-run full `pytest -v`**
