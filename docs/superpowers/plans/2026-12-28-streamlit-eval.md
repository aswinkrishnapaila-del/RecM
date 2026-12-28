# CineMatch ML Evaluation Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute task-by-task using strict RED-GREEN-REFACTOR TDD.

**Goal:** Implement [backend/streamlit_eval.py](../../../backend/streamlit_eval.py) (`< 55` lines) + [.streamlit/config.toml](../../../.streamlit/config.toml) displaying the 5 KPI cards from `eval_report.json` (auto-computing via `evaluate()` if missing) and side-by-side Pure Cosine vs. Hybrid Quality ablation tables.

**Architecture:** Clean `AppTest`-testable Streamlit module using `.streamlit/config.toml` dark theme, `load_eval_state(artifacts_dir)` helper cached by `@st.cache_data`, and `_rerank` reused from [backend/evaluate.py](../../../backend/evaluate.py).

**Tech Stack:** Streamlit `1.69.0`, `pandas`, `numpy`, [backend/evaluate.py](../../../backend/evaluate.py).

**Spec:** [2026-12-28-streamlit-eval-design.md](../specs/2026-12-28-streamlit-eval-design.md)

## Global Constraints
- `backend/streamlit_eval.py` strictly `< 55` lines (`len(lines) <= 54`).
- Dark layout via `st.set_page_config(page_title="CineMatch ML Evaluation", layout="wide")` + `.streamlit/config.toml` (`[theme]\nbase = "dark"`).
- Uses modern `st.dataframe(..., width="stretch", hide_index=True)`.

## Review Focus
- Missing `eval_report.json` automatically invokes `evaluate(artifacts_dir)` and populates all 5 KPI cards.
- Running directly via `streamlit run backend/streamlit_eval.py` resolves `evaluate.py` without `ModuleNotFoundError`.
- Duplicate titles resolve to highest `vote_count`; adjusting `quality_weight` re-ranks Hybrid table cleanly relative to Pure Cosine (`0.0`).
- Empty catalog or constant/`NaN` `weighted_score` avoids division/widget errors.
- Native `.streamlit/config.toml` dark setting + `< 55` line limit enforced in tests.

---

### Task 1: Commit Spec & Plan

**Files:**
- Create: `docs/superpowers/specs/2026-12-28-streamlit-eval-design.md`
- Create: `docs/superpowers/plans/2026-12-28-streamlit-eval.md`

### Task 2: Update Tests (`tests/test_api.py` & `tests/test_streamlit_eval.py`)

**Files:**
- Modify: `tests/test_api.py` (remove obsolete `test_streamlit_eval_precision_at_5`)
- Create: `tests/test_streamlit_eval.py`

- [ ] **Step 1 (RED):** Write `tests/test_streamlit_eval.py` testing:
  1. Line limit `< 55` and `.streamlit/config.toml` dark base config.
  2. `AppTest` rendering with existing `eval_report.json` and without `eval_report.json` (auto-runs `evaluate()`), asserting all 5 KPI metrics and side-by-side Pure Cosine vs. Hybrid ablation tables (`quality_weight` slider `0.0 -> 0.5`).
  3. Direct execution path compatibility (`sys.path = [str(ROOT / "backend")]`).
- [ ] **Step 2:** Run `pytest tests/test_streamlit_eval.py -v` and confirm FAIL (`RED`).

### Task 3: Implement `.streamlit/config.toml` & `backend/streamlit_eval.py` (`GREEN`)

**Files:**
- Create: `.streamlit/config.toml`
- Modify: `backend/streamlit_eval.py`

- [ ] **Step 1 (GREEN):** Create `.streamlit/config.toml` (`[theme]\nbase = "dark"`) and implement `backend/streamlit_eval.py` (`< 55` lines).
- [ ] **Step 2:** Run `pytest -v`, `streamlit run backend/streamlit_eval.py --server.headless true` live smoke check, CodeRabbit review (`--base main`), and merge/push `main`.
