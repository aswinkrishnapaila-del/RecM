import os
import re
from concurrent.futures import ThreadPoolExecutor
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


def _parse_allowed_origins() -> list[str]:
    """Parse comma-separated ALLOWED_ORIGINS env var (defaults to ['*'] for local dev)."""
    raw = os.getenv("ALLOWED_ORIGINS", "*").strip()
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()] or ["*"]


@lru_cache(maxsize=512)
def _fetch_tmdb_poster(movie_id: int, api_key: str) -> str | None:
    """Fetch TMDB v3 w500 poster URL with a 2.5s timeout; cache definite results only."""
    resp = requests.get(f"https://api.themoviedb.org/3/movie/{movie_id}", params={"api_key": api_key}, timeout=2.5)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    data = resp.json()
    path = data.get("poster_path") if isinstance(data, dict) else None
    return f"https://image.tmdb.org/t/p/w500{path}" if path else None


@lru_cache(maxsize=512)
def _fetch_trailer_key(movie_id: int, api_key: str) -> str | None:
    resp = requests.get(f"https://api.themoviedb.org/3/movie/{int(movie_id)}/videos", params={"api_key": api_key}, timeout=2.5)
    if resp.status_code == 404: return None
    resp.raise_for_status()
    raw = (d.get("results") if isinstance(d := resp.json(), dict) else None)
    vids = [v for v in (raw if isinstance(raw, list) else []) if isinstance(v, dict) and v.get("site") == "YouTube" and isinstance(v.get("key"), str) and re.fullmatch(r"[\w-]{1,32}", v["key"].strip())]
    vids.sort(key=lambda v: (v.get("type") != "Trailer", v.get("official") is not True))
    return vids[0]["key"].strip() if vids else None

def get_trailer_key(movie_id: int) -> str | None:
    """Return cached TMDB YouTube trailer key or None if unavailable."""
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    try: return _fetch_trailer_key(int(movie_id), api_key) if api_key else None
    except (requests.RequestException, ValueError): return None
get_trailer_key.cache_clear = _fetch_trailer_key.cache_clear  # type: ignore[attr-defined]


def fetch_poster_url(movie_id: int) -> str:
    """Return cached TMDB HD poster URL or inline SVG fallback when key is missing/request fails."""
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not api_key:
        return FALLBACK_POSTER
    try:
        return _fetch_tmdb_poster(int(movie_id), api_key) or FALLBACK_POSTER
    except (requests.RequestException, ValueError):
        return FALLBACK_POSTER


def _fetch_posters_batch(movie_ids: list[int]) -> dict[int, str]:
    unique_ids = list(dict.fromkeys(int(mid) for mid in movie_ids))
    if not os.getenv("TMDB_API_KEY", "").strip() or len(unique_ids) <= 1:
        return {mid: fetch_poster_url(mid) for mid in unique_ids}
    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(unique_ids, pool.map(fetch_poster_url, unique_ids)))


def _stored_poster(row: pd.Series) -> str | None:
    if "poster_url" not in row.index or pd.isna(row["poster_url"]):
        return None
    val = str(row["poster_url"]).strip()
    return val if val.startswith(("http://", "https://", "data:image/")) else None


def _resolve_posters(rows: list[pd.Series]) -> list[str]:
    pre = [_stored_poster(r) for r in rows]
    missing = [int(r["id"]) for r, url in zip(rows, pre) if url is None]
    fetched = _fetch_posters_batch(missing) if missing else {}
    return [url if url is not None else fetched[int(r["id"])] for r, url in zip(rows, pre)]


def _movie_dict(row: pd.Series, poster_url: str | None = None) -> dict:
    year, genres = row["release_year"], row["genres_list"]
    resolved_poster = poster_url if poster_url is not None else (_stored_poster(row) or fetch_poster_url(int(row["id"])))
    return {
        "id": int(row["id"]),
        "title": str(row["title"]),
        "overview": "" if pd.isna(row["overview"]) else str(row["overview"]),
        "genres": [str(g) for g in genres] if isinstance(genres, (list, tuple, np.ndarray)) else [],
        "director": "" if pd.isna(row["director"]) else str(row["director"]),
        "release_year": None if pd.isna(year) else int(year),
        "vote_average": round(float(row["vote_average"]), 2),
        "vote_count": int(row["vote_count"]),
        "weighted_score": round(float(row["weighted_score"]), 4),
        "poster_url": resolved_poster,
    }


_WORD_RE = re.compile(r"[a-z0-9]+")
_OPERATOR_RE = re.compile(r"[+*?()\[\]{}|\\/<>]")


def _words(text: object) -> tuple[str, ...]:
    """Extract lowercase alphanumeric tokens from metadata text."""
    return tuple(_WORD_RE.findall(str(text or "").casefold()))


def _all_words_match(tokens: tuple[str, ...], candidate_words: tuple[str, ...] | frozenset[str]) -> bool:
    """Return True when every query token prefixes at least one candidate word."""
    return bool(tokens) and all(any(word.startswith(tok) for word in candidate_words) for tok in tokens)


def _search_rank(state: object, idx: int, term: str, tokens: tuple[str, ...]) -> int | None:
    """Score a movie index against a normalized search query across tiered fields."""
    title = state.titles[idx]
    if not title:
        return None
    if title == term:
        return 0
    if title.startswith(term):
        return 1
    title_words = state.title_words[idx]
    padded_title = f" {title}"
    if len(tokens) == 1:
        if f" {term}" in padded_title or any(word.startswith(term) for word in title_words):
            return 2
    else:
        if f" {term}" in padded_title:
            return 2
        if _all_words_match(tokens, title_words):
            return 3
    if len(term) < 3:
        return None
    if term in title:
        return 4
    meta_tokens = tokens if _OPERATOR_RE.search(term) else _words(term)
    director_words = state.director_words[idx]
    if _all_words_match(meta_tokens, director_words):
        return 5
    if (len(tokens) > 1 and term in state.overviews[idx]) or _all_words_match(meta_tokens, state.meta_words[idx]):
        return 6
    return None


def create_app(artifacts_dir: Path = DEFAULT_ARTIFACTS) -> FastAPI:
    """Create the FastAPI application loading recommendation artifacts at startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        df = pd.read_parquet(artifacts_dir / "movies.parquet").reset_index(drop=True)
        with np.load(artifacts_dir / "top_k_sim.npz") as sim:
            app.state.indices, app.state.scores = sim["indices"], sim["scores"]
        titles = [str(t).strip().casefold() for t in df["title"].fillna("")]
        directors = [str(d).strip().casefold() for d in (df["director"] if "director" in df.columns else pd.Series([""] * len(df))).fillna("")]
        overviews = [str(o).strip().casefold() for o in (df["overview"] if "overview" in df.columns else pd.Series([""] * len(df))).fillna("")]
        genres_set = [{str(g).strip().casefold() for g in gs} if isinstance(gs, (list, tuple, np.ndarray)) else set() for gs in df["genres_list"]]
        vote_order = np.argsort(-df["vote_count"].fillna(0).to_numpy(), kind="stable")
        exact_map: dict[str, int] = {}
        for i in vote_order:
            if titles[int(i)]:
                exact_map.setdefault(titles[int(i)], int(i))
        ws = df["weighted_score"].astype(float).to_numpy()
        span = float(ws.max() - ws.min()) if len(ws) else 0.0
        app.state.df, app.state.titles, app.state.vote_order = df, titles, vote_order
        app.state.title_words = [_words(t) for t in titles]
        app.state.director_words = [frozenset(_words(d)) for d in directors]
        app.state.overviews = overviews
        app.state.meta_words = [
            frozenset(word for genre_name in genres_set[i] for word in _words(genre_name)) | frozenset(_words(overviews[i]))
            for i in range(len(df))
        ]
        app.state.genres_set = genres_set
        app.state.rating_order = vote_order[np.argsort(-np.nan_to_num(ws, nan=-np.inf)[vote_order], kind="stable")]
        app.state.popular_idx, app.state.exact_map = vote_order[:12], exact_map
        app.state.quality_norm = (ws - ws.min()) / span if span > 0 else np.zeros(len(df), dtype=float)
        yield

    api = FastAPI(title="RecM Movie Recommender API", lifespan=lifespan)
    api.add_middleware(CORSMiddleware, allow_origins=_parse_allowed_origins(), allow_methods=["*"], allow_headers=["*"])

    @api.get("/movies")
    def list_movies(q: str = "", genre: str = "") -> dict:
        term, g_raw = q.strip().casefold(), genre.strip().casefold()
        g_term = {"sci-fi": "science fiction"}.get(g_raw, g_raw)
        state = api.state
        if not term and not g_term:
            idxs = [int(i) for i in state.popular_idx]
        else:
            order = state.rating_order if g_term else state.vote_order
            tokens = tuple(tok for tok in term.split() if tok)
            if term and not tokens:
                idxs = []
            elif term:
                scored: list[tuple[int, int]] = []
                for i in order:
                    idx = int(i)
                    if g_term and g_term not in state.genres_set[idx]:
                        continue
                    rank = _search_rank(state, idx, term, tokens)
                    if rank is not None:
                        scored.append((rank, idx))
                scored.sort(key=lambda item: item[0])
                idxs = [idx for _, idx in scored[:12 if g_term else 15]]
            else:
                idxs = [int(i) for i in order if g_term in state.genres_set[int(i)]][:12]
        rows = [state.df.iloc[i] for i in idxs]
        return {"movies": [_movie_dict(row, url) for row, url in zip(rows, _resolve_posters(rows))]}

    @api.get("/trailer/{movie_id}")
    def movie_trailer(movie_id: int) -> dict[str, str | None]: return {"key": get_trailer_key(movie_id)}

    @api.get("/recommend")
    def recommend(
        title: Annotated[str, Query(min_length=1)],
        top_n: Annotated[int, Query(ge=1, le=20)] = 10,
        quality_weight: Annotated[float, Query(ge=0.0, le=1.0)] = 0.25,
    ) -> dict:
        clean_title = title.strip().casefold()
        if not clean_title:
            raise HTTPException(status_code=422, detail="title must not be blank")
        state = api.state
        idx = state.exact_map.get(clean_title)
        if idx is None:
            raise HTTPException(status_code=404, detail=f"Movie '{title}' not found")
        nbrs, sims = state.indices[idx], state.scores[idx].astype(float)
        hybrid = (1.0 - quality_weight) * sims + quality_weight * state.quality_norm[nbrs]
        order = np.argsort(-hybrid, kind="stable")[:top_n]
        selected_row = state.df.iloc[idx]
        rec_rows = [state.df.iloc[int(nbrs[int(pos)])] for pos in order]
        posters = _resolve_posters([selected_row] + rec_rows)
        selected = _movie_dict(selected_row, posters[0])
        selected_genres = set(selected["genres"])
        recs = []
        for pos, row, url in zip(order, rec_rows, posters[1:]):
            rec = _movie_dict(row, url)
            rec["similarity"] = round(float(sims[int(pos)]), 4)
            rec["hybrid_score"] = round(float(hybrid[int(pos)]), 4)
            rec["shared_genres"] = [g for g in rec["genres"] if g in selected_genres]
            recs.append(rec)
        return {"selected": selected, "recommendations": recs}

    return api


app = create_app()
