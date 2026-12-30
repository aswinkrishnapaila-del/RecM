import os, time, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import ParseResult, quote, urlparse

PARQUET_PATH = Path(__file__).resolve().parent / "artifacts" / "movies.parquet"
UA = {"User-Agent": "CineMatchRecM/1.0 (https://github.com/aswinkrishnapaila-del/RecM)"}
PLACEHOLD = "https://placehold.co/500x750/0e1117/e4e4e7?text="
_TRANSIENT = object()

def _url_info(s: str) -> ParseResult | None:
    try: return urlparse(s)
    except ValueError: return None

def _is_done(val: object) -> bool:
    s = "" if pd.isna(val) else str(val).strip()
    return bool(s.startswith(("http://", "https://")) and (u := _url_info(s)) and u.hostname != "placehold.co")

def _get_json(url: str, **kw: object) -> object:
    try:
        r = requests.get(url, **kw)
        if r.status_code == 429:
            try: wait = float(r.headers.get("Retry-After", 0.5))
            except (TypeError, ValueError, AttributeError): wait = 0.5
            time.sleep(min(max(wait, 0.1), 5.0)); r = requests.get(url, **kw)
        if r.status_code == 429 or r.status_code >= 500: return _TRANSIENT
        return d if isinstance(d := (r.json() if r.status_code == 200 else None), dict) else None
    except (requests.JSONDecodeError, ValueError): return None
    except requests.RequestException: return _TRANSIENT

def resolve_poster(movie_id: int, title: object, release_year: object, api_key: str = "") -> str:
    """Resolve poster URL via TMDB -> Wikipedia REST -> placehold.co fallback."""
    if api_key and isinstance(d := _get_json(f"https://api.themoviedb.org/3/movie/{int(movie_id)}", params={"api_key": api_key}, timeout=3.0), dict) and isinstance(p := d.get("poster_path"), str) and p.startswith("/"):
        return f"https://image.tmdb.org/t/p/w500{p}"
    name = "" if pd.isna(title) else str(title).strip()
    try: year = None if pd.isna(release_year) else int(release_year)
    except (ValueError, TypeError, OverflowError): year = None
    slug = name.replace(" ", "_")
    cands = ([f"{slug}_({year}_film)", f"{slug}_(film)", slug] if year is not None else [f"{slug}_(film)", slug]) if name else []
    for i, c in enumerate(cands):
        d = _get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(c, safe='()')}", headers=UA, timeout=4.0)
        if d is _TRANSIENT: break
        if not isinstance(d, dict) or d.get("type") not in (None, "standard"): continue
        src = t.get("source") if isinstance(t := d.get("thumbnail"), dict) else None
        if isinstance(src, str) and src.startswith(("http://", "https://")) and (u := _url_info(src)) and not (i == len(cands) - 1 and u.path.lower().endswith((".gif", ".svg"))):
            return src
    return f"{PLACEHOLD}{quote(name or 'Film', safe='')}"

def backfill_posters(parquet_path: Path = PARQUET_PATH, checkpoint_every: int = 500) -> float:
    """Resumably backfill movies.parquet poster_url column and return coverage percentage."""
    df = pd.read_parquet(parquet_path)
    urls = df["poster_url"].astype("string").tolist() if "poster_url" in df.columns else [pd.NA] * len(df)
    todo, api_key, done = [i for i, v in enumerate(urls) if not _is_done(v)], os.getenv("TMDB_API_KEY", "").strip(), 0
    def _save() -> None:
        tmp = parquet_path.with_suffix(".parquet.tmp")
        try: df.assign(poster_url=pd.Series(urls, index=df.index, dtype="string")).to_parquet(tmp, index=False); os.replace(tmp, parquet_path)
        finally: tmp.unlink(missing_ok=True)
    try:
        if todo:
            with ThreadPoolExecutor(max_workers=12) as pool:
                futs = {pool.submit(resolve_poster, int(df.iloc[i]["id"]), df.iloc[i]["title"], df.iloc[i]["release_year"], api_key): i for i in todo}
                for fut in as_completed(futs):
                    urls[futs[fut]], done = fut.result(), done + 1
                    if checkpoint_every > 0 and done % checkpoint_every == 0: _save(); print(f"Checkpoint: {done}/{len(todo)} resolved")
    finally: _save()
    pct = (sum(map(_is_done, urls)) / len(urls) * 100.0) if urls else 0.0; print(f"Completed ({len(todo)} fetched). Non-placeholder coverage: {pct:.1f}%")
    return pct

if __name__ == "__main__": backfill_posters()