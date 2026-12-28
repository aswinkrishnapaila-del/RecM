import os
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import numpy as np
import pandas as pd
import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

DEFAULT_ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
FALLBACK_POSTER = "data:image/svg+xml;utf8," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 450">'
    '<rect width="300" height="450" fill="#1e293b"/>'
    '<text x="150" y="225" fill="#94a3b8" font-family="sans-serif" font-size="20" text-anchor="middle">No Poster</text>'
    "</svg>"
)


@lru_cache(maxsize=512)
def _fetch_tmdb_poster(movie_id: int, api_key: str) -> str | None:
    """Fetch TMDB v3 w500 poster URL with a 2.5s timeout; return None on failure."""
    try:
        resp = requests.get(f"https://api.themoviedb.org/3/movie/{movie_id}", params={"api_key": api_key}, timeout=2.5)
        resp.raise_for_status()
        path = resp.json().get("poster_path")
        return f"https://image.tmdb.org/t/p/w500{path}" if path else None
    except (requests.RequestException, ValueError):
        return None


def fetch_poster_url(movie_id: int) -> str:
    """Return cached TMDB HD poster URL or inline SVG fallback when key is missing/request fails."""
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    return (_fetch_tmdb_poster(int(movie_id), api_key) or FALLBACK_POSTER) if api_key else FALLBACK_POSTER


def _movie_dict(row: pd.Series) -> dict:
    year, genres = row["release_year"], row["genres_list"]
    movie_id = int(row["id"])
    return {
        "id": movie_id,
        "title": str(row["title"]),
        "overview": "" if pd.isna(row["overview"]) else str(row["overview"]),
        "genres": [str(g) for g in genres] if isinstance(genres, (list, tuple, np.ndarray)) else [],
        "director": "" if pd.isna(row["director"]) else str(row["director"]),
        "release_year": None if pd.isna(year) else int(year),
        "vote_average": round(float(row["vote_average"]), 2),
        "vote_count": int(row["vote_count"]),
        "weighted_score": round(float(row["weighted_score"]), 4),
        "poster_url": fetch_poster_url(movie_id),
    }


def create_app(artifacts_dir: Path = DEFAULT_ARTIFACTS) -> FastAPI:
    """Create the FastAPI application loading recommendation artifacts at startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        df = pd.read_parquet(artifacts_dir / "movies.parquet").reset_index(drop=True)
        with np.load(artifacts_dir / "top_k_sim.npz") as sim:
            app.state.indices, app.state.scores = sim["indices"], sim["scores"]
        titles = [str(t).strip().casefold() for t in df["title"].fillna("")]
        vote_order = np.argsort(-df["vote_count"].fillna(0).to_numpy(), kind="stable")
        exact_map: dict[str, int] = {}
        for i in vote_order:
            exact_map.setdefault(titles[int(i)], int(i))
        ws = df["weighted_score"].astype(float).to_numpy()
        span = float(ws.max() - ws.min()) if len(ws) else 0.0
        app.state.df, app.state.titles, app.state.vote_order = df, titles, vote_order
        app.state.popular_idx, app.state.exact_map = vote_order[:12], exact_map
        app.state.quality_norm = (ws - ws.min()) / span if span > 0 else np.zeros(len(df), dtype=float)
        yield

    api = FastAPI(title="RecM Movie Recommender API", lifespan=lifespan)
    api.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

    @api.get("/movies")
    def list_movies(q: str = "") -> dict:
        term = q.strip().casefold()
        state = api.state
        if not term:
            idxs = [int(i) for i in state.popular_idx]
        else:
            idxs = [int(i) for i in state.vote_order if term in state.titles[int(i)]]
            idxs.sort(key=lambda i: not state.titles[i].startswith(term))
            idxs = idxs[:15]
        return {"movies": [_movie_dict(state.df.iloc[i]) for i in idxs]}

    @api.get("/recommend")
    def recommend(
        title: Annotated[str, Query(min_length=1)],
        top_n: Annotated[int, Query(ge=1, le=20)] = 10,
        quality_weight: Annotated[float, Query(ge=0.0, le=1.0)] = 0.25,
    ) -> dict:
        state = api.state
        idx = state.exact_map.get(title.strip().casefold())
        if idx is None:
            raise HTTPException(status_code=404, detail=f"Movie '{title}' not found")
        nbrs, sims = state.indices[idx], state.scores[idx].astype(float)
        hybrid = (1.0 - quality_weight) * sims + quality_weight * state.quality_norm[nbrs]
        order = np.argsort(-hybrid, kind="stable")[:top_n]
        selected = _movie_dict(state.df.iloc[idx])
        selected_genres = set(selected["genres"])
        recs = []
        for pos in order:
            j = int(nbrs[int(pos)])
            rec = _movie_dict(state.df.iloc[j])
            rec["similarity"] = round(float(sims[int(pos)]), 4)
            rec["hybrid_score"] = round(float(hybrid[int(pos)]), 4)
            rec["shared_genres"] = [g for g in rec["genres"] if g in selected_genres]
            recs.append(rec)
        return {"selected": selected, "recommendations": recs}

    return api


app = create_app()
