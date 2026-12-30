import os, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote
import pandas as pd
import requests

PARQUET_PATH = Path(__file__).resolve().parent / "artifacts" / "movies.parquet"
UA = {"User-Agent": "CineMatchRecM/1.0 (https://github.com/aswinkrishnapaila-del/RecM)"}
PLACEHOLD = "https://placehold.co/500x750/0e1117/e4e4e7?text="

def _is_done(val: object) -> bool:
    s = "" if pd.isna(val) else str(val).strip()
    return s.startswith("http") and "placehold.co" not in s

def _get_json(url: str, params: dict[str, str] | None = None, headers: dict[str, str] | None = None, timeout: float = 4.0) -> dict | None:
    try:
        r = requests.get(url, params=params, headers=headers, timeout=timeout)
        if r.status_code == 429:
            time.sleep(0.5)
            r = requests.get(url, params=params, headers=headers, timeout=timeout)
        data = r.json() if r.status_code == 200 else None
        return data if isinstance(data, dict) else None
    except (requests.RequestException, ValueError):
        return None

def resolve_poster(movie_id: int, title: object, release_year: object, api_key: str = "") -> str:
    """Resolve poster URL via TMDB -> Wikipedia REST -> placehold.co fallback."""
    if api_key and (d := _get_json(f"https://api.themoviedb.org/3/movie/{int(movie_id)}", params={"api_key": api_key}, timeout=3.0)):
        if isinstance(p := d.get("poster_path"), str) and p:
            return f"https://image.tmdb.org/t/p/w500{p}"
    name = "" if pd.isna(title) else str(title).strip()
    try:
        year = None if pd.isna(release_year) else int(release_year)
    except (ValueError, TypeError):
        year = None
    cands = ([f"{(s := name.replace(' ', '_'))}_({year}_film)", s] if year is not None else [name.replace(" ", "_")]) if name else []
    for c in cands:
        d = _get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(c, safe='()')}", headers=UA, timeout=4.0)
        thumb = d.get("thumbnail") if d else None
        if isinstance(src := (thumb.get("source") if isinstance(thumb, dict) else None), str) and src.startswith("http"):
            return src
    return f"{PLACEHOLD}{quote(name or 'Film')}"

def backfill_posters(parquet_path: Path = PARQUET_PATH, checkpoint_every: int = 500) -> float:
    """Resumably backfill movies.parquet poster_url column and return coverage percentage."""
    df = pd.read_parquet(parquet_path)
    urls = df["poster_url"].astype("string").tolist() if "poster_url" in df.columns else [pd.NA] * len(df)
    todo = [i for i, v in enumerate(urls) if not _is_done(v)]
    api_key, done = os.getenv("TMDB_API_KEY", "").strip(), 0
    def _save() -> None:
        df.assign(poster_url=pd.Series(urls, index=df.index, dtype="string")).to_parquet(parquet_path, index=False)
    if todo:
        with ThreadPoolExecutor(max_workers=12) as pool:
            futs = {pool.submit(resolve_poster, int(df.iloc[i]["id"]), df.iloc[i]["title"], df.iloc[i]["release_year"], api_key): i for i in todo}
            for fut in as_completed(futs):
                urls[futs[fut]], done = fut.result(), done + 1
                if done % checkpoint_every == 0:
                    _save()
                    print(f"Checkpoint: {done}/{len(todo)} resolved")
    _save()
    pct = (sum(map(_is_done, urls)) / len(urls) * 100.0) if urls else 0.0
    print(f"Completed ({len(todo)} fetched). Non-placeholder coverage: {pct:.1f}%")
    return pct

if __name__ == "__main__":
    backfill_posters()
