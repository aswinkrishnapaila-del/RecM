import ast
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel


def _parse(raw: object, limit: int | None = None, job: str | None = None) -> list[str]:
    """Extract stripped names from a TMDB JSON-like string."""
    try:
        items = ast.literal_eval(raw) if isinstance(raw, str) and raw.strip() else []
    except (ValueError, SyntaxError):
        return []
    names = [str(d["name"]).strip() for d in (items if isinstance(items, list) else []) if isinstance(d, dict) and d.get("name") and (job is None or d.get("job") == job)]
    return names[:limit] if limit is not None else names


def _norm(names: list[str], weight: int = 1) -> list[str]:
    return ["".join(n.split()).lower() for n in names] * weight


def build_model(data_dir: Path, out_dir: Path) -> tuple[Path, Path]:
    """Build top-20 TF-IDF similarity matrix and compact movie metadata."""
    movies = pd.read_csv(data_dir / "tmdb_5000_movies.csv").drop_duplicates("id")
    credits = pd.read_csv(data_dir / "tmdb_5000_credits.csv", usecols=["movie_id", "cast", "crew"]).drop_duplicates("movie_id")
    df = movies.merge(credits, left_on="id", right_on="movie_id").reset_index(drop=True)
    if not 2 <= len(df) <= np.iinfo(np.int16).max:
        raise ValueError(f"Row count {len(df)} outside valid int16 neighbor range [2, 32767].")
    genres, keywords = df["genres"].map(_parse), df["keywords"].map(_parse)
    cast = df["cast"].map(lambda s: _parse(s, limit=3))
    directors = df["crew"].map(lambda s: next(iter(_parse(s, limit=1, job="Director")), ""))
    overviews = df["overview"].fillna("").astype(str)
    tags = [
        " ".join(_norm([d] if d else [], 3) + _norm(g, 2) + _norm(c, 2) + _norm(k, 2) + [ov.lower()])
        for d, g, c, k, ov in zip(directors, genres, cast, keywords, overviews)
    ]
    tfidf = TfidfVectorizer(max_features=5000, stop_words="english", ngram_range=(1, 2)).fit_transform(tags)
    sim = linear_kernel(tfidf)
    np.fill_diagonal(sim, -1.0)
    k = min(20, len(df) - 1)
    top_idx = np.argpartition(sim, -k, axis=1)[:, -k:]
    rows = np.arange(len(df))[:, None]
    top_scores = sim[rows, top_idx]
    order = np.argsort(-top_scores, axis=1, kind="stable")
    out_dir.mkdir(parents=True, exist_ok=True)
    npz_path, parquet_path = out_dir / "top_k_sim.npz", out_dir / "movies.parquet"
    np.savez_compressed(npz_path, indices=top_idx[rows, order].astype(np.int16), scores=top_scores[rows, order].astype(np.float16))
    v, r = df["vote_count"].fillna(0), df["vote_average"].fillna(0.0)
    m, c_mean = float(v.quantile(0.90)), float(r.mean())
    weighted = ((v * r + m * c_mean) / (v + m).replace(0, np.nan)).fillna(c_mean)
    pd.DataFrame({
        "id": df["id"].astype("int32"),
        "title": df["title"].astype("string"),
        "overview": overviews.astype("string"),
        "genres_list": genres,
        "director": directors.astype("string"),
        "release_year": pd.to_numeric(df["release_date"].astype("string").str[:4], errors="coerce").astype("Int16"),
        "vote_average": r.astype("float32"),
        "vote_count": v.astype("int32"),
        "weighted_score": weighted.astype("float32"),
    }).to_parquet(parquet_path, index=False)
    return npz_path, parquet_path


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    build_model(base / "data", base / "artifacts")
