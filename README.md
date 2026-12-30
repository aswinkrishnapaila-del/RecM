# CineMatch — Hybrid Content-Based Movie Recommendation System

A zero-cost, open-source movie recommendation engine built with **Python, pandas, scikit-learn, FastAPI, Streamlit**, and a **React + Vite** interactive frontend (**shadcn/ui**, **Anime.js v4**, **@samasante/liquid-glass**). Designed and verified via constrained prompt engineering in **Antigravity** (see [`PROMPT_LOG.md`](./PROMPT_LOG.md)).

- **Live Frontend (Cloudflare Pages):** https://cinematch-8wg.pages.dev
- **Live Backend API (Render Free Tier):** https://cinematch-api-uf7i.onrender.com

---

## Architecture Overview

CineMatch decouples offline ML feature engineering from low-latency serving and UI rendering so the entire stack runs within free-tier RAM and bandwidth limits:

```text
TMDB 5000 CSVs
   │
   ▼  backend/build_model.py (pandas + scikit-learn)
Weighted Metadata TF-IDF -> linear_kernel -> Top-20 Neighbors (int16/float16)
   │
   ├──► backend/artifacts/movies.parquet   (metadata + pre-hydrated poster URLs)
   └──► backend/artifacts/top_k_sim.npz    (compressed top-K index & scores, 1.58 MiB total)
           │
           ├──► backend/api.py             (FastAPI: /movies, /recommend, /trailer/{id})
           │       └──► frontend/          (React + Vite + Anime.js v4 + shadcn/ui)
           │
           └──► backend/streamlit_eval.py  (Streamlit KPI & ablation dashboard)
```

### Hybrid ML Ranking Pipeline
1. **Weighted Metadata Assembly (`pandas`):** Merges TMDB Movies and Credits, normalizes multi-word entities (e.g., `"Christopher Nolan"` -> `"christophernolan"`), and constructs a weighted token soup: `director × 3`, `genres × 2`, `top-3 cast × 2`, `keywords × 2`, and `overview × 1`.
2. **Sparse Vector Similarity (`scikit-learn`):** Fits `TfidfVectorizer(max_features=5000, stop_words="english", ngram_range=(1, 2))` and computes exact L2-normalized cosine similarity via `linear_kernel`.
3. **Compact Top-K Storage (`NumPy` + `PyArrow`):** Extracts only the top 20 neighbors per movie via `np.argpartition`, reducing a ~180 MB dense similarity matrix to **1,661,470 bytes (`1.58 MiB`)** combined across `movies.parquet` (`1,353,609` B) and `top_k_sim.npz` (`307,861` B).
4. **Bayesian Quality Reranking:** Combines content similarity with an IMDB-style Bayesian weighted rating $W \in [0, 1]$ controlled live from the UI slider (`quality_weight` $\alpha \in [0, 0.5]$):

$$\text{Score}(q, c) = (1 - \alpha)\,\text{sim}(q, c) + \alpha\,W_c$$

5. **Cold-Start Discovery:** `GET /movies?genre=` normalizes labels (e.g., `Sci-Fi` -> `Science Fiction`) and ranks top catalog entries by Bayesian `weighted_score` before a user enters a seed title.

---

## Tech Stack (100% Freeware & Open-Source)

| Layer | Technologies |
|---|---|
| **ML & Data** | Python 3.11, pandas, NumPy, scikit-learn, PyArrow |
| **API & Evaluation UI** | FastAPI, Uvicorn, Streamlit, pytest, HTTPX |
| **Frontend & Motion** | React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Anime.js v4, `@samasante/liquid-glass` |
| **Media & Fallbacks** | TMDB API v3 (posters & YouTube trailers), Wikipedia REST API (zero-key poster fallback) |
| **Hosting** | Render (Free Web Service) + Cloudflare Pages |

---

## Evaluation Metrics (`backend/evaluate.py`)

Evaluated on a deterministic 200-movie sample (`seed=42`) at `K=5` and `quality_weight=0.25` against shared-director / multi-genre relevance ground truth:

| Metric | Target Gate | Recorded Value (`eval_report.json`) |
|---|---|---|
| **Precision@5** | > 0.70 | `0.7900` (`0.79`) |
| **Recall@5** | > 0.70 | `0.7900` (`0.79`) |
| **NDCG@5** | > 0.75 | `0.7850` (`0.785033`) |
| **Catalog Coverage** | > 0.15 | `0.1739` (`17.39%` / `0.17385`) |
| **Intra-List Diversity** | 0.25 – 0.65 | `0.5788` (`0.578837`) |
| **Avg Query Latency** | < 20 ms | `0.0840 ms` (`0.084037`) |
| **Artifact Bundle Size** | < 10 MB | `1.58 MiB` (`1,661,470 B`: `1,353,609 B` + `307,861 B`) |
| **API Smoke Suite** | All passing | `4 / 4 passing` (`pytest backend/test_api.py -v`) |

Launch the interactive side-by-side ablation view (**Pure Cosine** vs. **Hybrid Reranked**) with:
```bash
streamlit run backend/streamlit_eval.py
```

---

## Performance & UX Optimizations

* **Scoped Optical Glass:** `@samasante/liquid-glass` is restricted strictly to the static **Enter Experience** CTA in `EntryPortal.tsx`; moving carousel cards and arrow controls use solid high-contrast surfaces to keep frame rates locked.
* **Zero-Allocation Parallax:** Pointer tracking in `EntryPortal.tsx` writes `translate3d` to a single wrapper ref inside `requestAnimationFrame` instead of spawning overlapping animations per mouse event.
* **GPU-Only Coverflow Deck:** `MovieCarousel.tsx` animates only visible neighbors (`|idx - active| <= 3`) using `cardRefs` with Anime.js v4 `composition: "replace"` on compositor properties (`translateX`, `scale`, `rotateY`, `opacity`) and hides off-stage cards.
* **Request Storm Prevention:** The hybrid quality `Slider` fires API requests only on release (`onValueCommitted`), and `AbortController` cancels in-flight fetches on rapid input changes.
* **Offline Poster Hydration & Lazy Trailers:** `backend/fetch_posters.py` pre-hydrates `poster_url` into `movies.parquet` (TMDB + zero-key Wikipedia fallback) for instant poster resolution; `/trailer/{movie_id}` loads on demand only when a details dialog opens and mounts a `youtube-nocookie.com` iframe only when clicked.
* **Cold-Start Resilience:** `App.tsx` warms the Render backend immediately on `EntryPortal` mount with a live status indicator (`WAKING ML ENGINE...` -> `ENGINE READY`) and a 5-card `CarouselSkeleton` (`h-[460px]`) in `MovieHub.tsx` if a request exceeds 3 seconds.

---

## Local Setup

### 1. Backend & ML Artifacts
Place `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` inside `backend/data/`, then run:

```bash
pip install -r backend/requirements.txt
python backend/build_model.py

# Optional: set TMDB_API_KEY for ~98% official posters (runs Wikipedia fallback automatically if omitted)
python backend/fetch_posters.py

# Run benchmark metrics and automated API smoke tests
python backend/evaluate.py
pytest backend/test_api.py -v

# Start FastAPI server (http://localhost:8000)
uvicorn backend.api:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

---

## Free Cloud Deployment (Render + Cloudflare Pages)

Ensure `backend/artifacts/` (`movies.parquet`, `top_k_sim.npz`, `eval_report.json`) is committed to Git while `backend/data/` remains in `.gitignore`.

### 1. Deploy ML API on Render
1. In the Render dashboard, select **New -> Blueprint** and connect this repository (`render.yaml` is detected automatically).
2. Configure environment variables:
   * `TMDB_API_KEY` *(optional)* — TMDB v3 API key for live trailers and fallback posters.
   * `ALLOWED_ORIGINS` — Set to `*` initially, then restrict to your Cloudflare Pages URL once deployed.
3. Live backend URL: `https://cinematch-api-uf7i.onrender.com`.

### 2. Deploy React UI on Cloudflare Pages
1. In **Workers & Pages -> Create -> Pages**, connect the same repository:
   * **Root directory:** `frontend`
   * **Build command:** `npm run build`
   * **Build output directory:** `dist`
2. Add the environment variable:
   * `VITE_API_URL` = `https://cinematch-api-uf7i.onrender.com`
3. Deploy (live at `https://cinematch-8wg.pages.dev`), then ensure `ALLOWED_ORIGINS` on Render includes `https://cinematch-8wg.pages.dev`.

---

## Repository Structure

```text
cinematch/
├── backend/
│   ├── artifacts/           # Compact movies.parquet, top_k_sim.npz, eval_report.json
│   ├── build_model.py       # Offline weighted TF-IDF + top-K builder
│   ├── fetch_posters.py     # Concurrent TMDB / Wikipedia poster hydrator
│   ├── evaluate.py          # Offline Precision@5, Recall@5, NDCG@5, coverage & diversity suite
│   ├── api.py               # FastAPI server (/movies, /recommend, /trailer/{id})
│   ├── streamlit_eval.py    # Streamlit KPI & hybrid ablation dashboard
│   ├── test_api.py          # pytest + TestClient smoke test suite
│   └── requirements.txt     # Pinned Python dependencies
├── frontend/
│   ├── src/
│   │   ├── lib/api.ts              # Abortable typed API client
│   │   ├── components/
│   │   │   ├── EntryPortal.tsx     # Studio splash screen, warm-up status & Liquid Glass CTA
│   │   │   ├── MovieCarousel.tsx   # Anime.js v4 interactive coverflow deck
│   │   │   └── MovieHub.tsx        # Search, mood chips, slider, skeleton, trailer & watchlist modals
│   │   └── App.tsx                 # Backend warm-up & portal transition controller
│   └── .env.example
├── render.yaml              # Render free-tier Blueprint specification
├── PROMPT_LOG.md            # Antigravity prompt-engineering audit log
└── README.md
```
