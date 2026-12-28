# `backend/build_model.py` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement and verify `backend/build_model.py` (< 75 lines) to build compact TMDB 5000 similarity and metadata artifacts under 10 MB total.

**Architecture:** `backend/build_model.py` exposes `build_model(data_dir, out_dir)` and a CLI `main()` entrypoint using only stdlib (`ast`, `pathlib`), `numpy`, `pandas`, and `scikit-learn`. A `uv`-managed `.venv` provides `pyarrow` for `DataFrame.to_parquet()`, `kagglehub` for fetching `tmdb/tmdb-movie-metadata`, and `pytest` for TDD verification.

**Tech Stack:** Python 3.14, uv, pandas 3.0.1, numpy 2.3.5, scikit-learn 1.8.0, pyarrow 27.0.0, kagglehub, pytest

**Spec:** `docs/superpowers/specs/2026-12-28-build-model-design.md`

## Global Constraints
- `backend/build_model.py` imports ONLY Python standard library, `pandas`, `numpy`, and `scikit-learn`.
- `backend/build_model.py` must be strictly under 75 lines.
- Top-20 neighbor indices saved as `int16` and scores saved as `float16` in `backend/artifacts/top_k_sim.npz` (`indices`, `scores`).
- Compact metadata (`id`, `title`, `overview`, `genres_list`, `director`, `release_year`, `vote_average`, `vote_count`, `weighted_score`) saved in `backend/artifacts/movies.parquet`.
- Total size of `top_k_sim.npz` + `movies.parquet` must be under 10 MB.

## Review Focus
- Malformed, empty, or `NaN` JSON strings in `genres`, `keywords`, `cast`, `crew` (should return `[]` / `""` cleanly without crashing).
- Missing `overview`, missing/invalid `release_date`, or `vote_count == 0` rows (should produce `""`, `<NA>` for `Int16`, and valid finite `weighted_score`).
- Duplicate `id` rows in movies or credits CSVs (should deduplicate cleanly so `0..N-1` row index alignment between `movies.parquet` and `top_k_sim.npz` holds).
- Self-similarity exclusion (a movie must never appear in its own top-20 neighbors, and scores must be sorted descending).
- Small synthetic datasets (`N < 21`, e.g., `N = 5` in tests) and datasets exceeding `int16` bounds (`N > 32767`) must be handled safely without silent index overflow.

---

### Task 1: Workspace, Virtual Environment, and TMDB Dataset Setup

**Files:**
- Modify: `.gitignore`
- Modify: `pyproject.toml`
- Create: `backend/data/tmdb_5000_movies.csv` (gitignored)
- Create: `backend/data/tmdb_5000_credits.csv` (gitignored)

- [ ] **Step 1: Initialize git repo on `main`, commit project scaffolding, and branch `feat/build-model`**
  Run: `git init -b main && git add .gitignore pyproject.toml docs/ && git commit -m "chore: add project config, design spec, and plan" && git switch -c feat/build-model`
- [ ] **Step 2: Create `.venv` with `uv` and install runtime + dev dependencies**
  Run: `uv venv .venv --python 3.14 && uv pip install --python .venv/Scripts/python.exe pandas==3.0.1 numpy==2.3.5 scikit-learn==1.8.0 pyarrow pytest kagglehub`
- [ ] **Step 3: Download `tmdb/tmdb-movie-metadata` via `kagglehub` into `backend/data/` and inspect schema/nulls**
  Run `.venv/Scripts/python.exe` snippet calling `kagglehub.dataset_download("tmdb/tmdb-movie-metadata")`, copy `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` to `backend/data/`, and inspect row counts, duplicate IDs, and nulls.
  Expected: Both CSVs present in `backend/data/`, ~4803 rows each.

---

### Task 2: TDD Tests for `backend/build_model.py` (RED)

**Files:**
- Create: `tests/test_build_model.py`

**Interfaces:**
- Produces: tests covering `build_model(data_dir: Path, out_dir: Path) -> tuple[Path, Path]`

- [ ] **Step 1: Write failing tests in `tests/test_build_model.py`**
  Cover:
  1. JSON extraction (`top 3 cast`, director, genres, keywords, multi-word space stripping `"Christopher Nolan"` -> `"christophernolan"`, malformed/NaN fallback).
  2. Weighted `tags` weighting (director 3x > genres/cast/keywords 2x > overview 1x verified via similarity behavior).
  3. Merge & deduplication alignment (`id = movie_id`, `0..N-1` positional index integrity).
  4. Top-K `.npz` schema (`indices` `int16`, `scores` `float16`, self-excluded, descending sort, handles `N < 21`, guards `N > 32767`).
  5. Parquet metadata schema (`id`, `title`, `overview`, `genres_list`, `director`, `release_year` nullable `Int16`, `vote_average`, `vote_count`, `weighted_score`).
  6. Import restriction (`ast` check that `backend/build_model.py` imports ONLY stdlib, `pandas`, `numpy`, `scikit-learn`) and `< 75` line count check.
- [ ] **Step 2: Run pytest to verify RED**
  Run: `.venv/Scripts/pytest.exe -v`
  Expected: FAIL with `ModuleNotFoundError: No module named 'backend.build_model'`.

---

### Task 3: Implement `backend/build_model.py` (GREEN) and Run Full Build

**Files:**
- Create: `backend/__init__.py` (empty or omitted if namespace package suffices; keep package clean)
- Create: `backend/build_model.py`

**Interfaces:**
- Consumes: `backend/data/tmdb_5000_movies.csv`, `backend/data/tmdb_5000_credits.csv`
- Produces: `build_model(data_dir: Path, out_dir: Path) -> tuple[Path, Path]`, `backend/artifacts/top_k_sim.npz`, `backend/artifacts/movies.parquet`

- [ ] **Step 1: Implement `backend/build_model.py` (< 75 lines)**
- [ ] **Step 2: Run pytest to verify GREEN**
  Run: `.venv/Scripts/pytest.exe -v`
  Expected: PASS (all unit tests green).
- [ ] **Step 3: Execute `python backend/build_model.py` and verify real TMDB artifacts**
  Run: `.venv/Scripts/python.exe backend/build_model.py` and check line count (< 75), `top_k_sim.npz` shape `(N, 20)` / dtypes (`int16`, `float16`), `movies.parquet` columns/rows, sample recommendations, and total artifact size (`< 10 MB`).
- [ ] **Step 4: Commit implementation and tests on `feat/build-model`**
  Run: `git add backend/build_model.py tests/test_build_model.py && git commit -m "feat: implement TMDB content similarity model builder"`

---

### Task 4: Quality Gate — CodeRabbit & Final Review

- [ ] **Step 1: Check CodeRabbit CLI auth status and run `coderabbit review --agent` on `feat/build-model`**
- [ ] **Step 2: Fix any Critical/Important findings via TDD RED→GREEN, verify full test suite + artifact rebuild**
- [ ] **Step 3: Dispatch final fresh code-reviewer subagent and verify clean completion**
