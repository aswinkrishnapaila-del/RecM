# CineMatch ML Evaluation Dashboard Design

## Goal
Implement [backend/streamlit_eval.py](../../../backend/streamlit_eval.py) (`< 55` lines) using Streamlit, `pandas`, `numpy`, and [backend/evaluate.py](../../../backend/evaluate.py), plus native dark theming in [.streamlit/config.toml](../../../.streamlit/config.toml).

## Architecture
- **Theme:** `[theme]\nbase = "dark"` in [.streamlit/config.toml](../../../.streamlit/config.toml), paired with `st.set_page_config(page_title="CineMatch ML Evaluation", layout="wide")`.
- **Import Resilience:** Import `evaluate` and `_rerank` via `backend.evaluate` with a local `evaluate` fallback so both `pytest` and `streamlit run backend/streamlit_eval.py` succeed cleanly.
- **Data & Report Loading:** Expose `load_eval_state(artifacts_dir)` (cached via `@st.cache_data` in the app) loading `movies.parquet` (`reset_index(drop=True)`), `top_k_sim.npz`, and `eval_report.json` (calling `evaluate(artifacts_dir)` automatically when missing). Compute catalog min-max finite `weighted_score` normalization into `[0, 1]`.
- **KPI Strip:** Display 5 `st.metric` cards across `st.columns(5)` for `Precision@5`, `NDCG@5`, `Catalog Coverage`, `Diversity`, and `Avg Latency (ms)`.
- **Hybrid Reranking Ablation:** Sort catalog titles descending by `vote_count` (deduplicating duplicate titles) for `st.selectbox`, adjust `quality_weight` via `st.slider` (`0.0..0.5`, step `0.05`, default `0.25`), and render side-by-side `top-10` tables (`Pure Cosine Similarity` vs. `Hybrid Quality Ranking`) across `st.columns(2)` using `st.dataframe(..., width="stretch", hide_index=True)`.

## Test Impact
Replace the legacy `test_streamlit_eval_precision_at_5` helper test in [tests/test_api.py](../../../tests/test_api.py) with dedicated Streamlit `AppTest` + contract tests in [tests/test_streamlit_eval.py](../../../tests/test_streamlit_eval.py).
