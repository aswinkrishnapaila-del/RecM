# Poster Prefetcher & Stored Parquet Lookup Design

## Goal
Implement [backend/fetch_posters.py](../../../backend/fetch_posters.py) (`< 70` lines, stdlib + `pandas` + `requests` only) to populate and checkpoint a resumable `poster_url` column in [backend/artifacts/movies.parquet](../../../backend/artifacts/movies.parquet) (`< 10 MB`), and update [backend/api.py](../../../backend/api.py) to serve stored `poster_url` values directly with live fallback only when missing.

## Architecture
- **Resumable Skip Rule:** Inspect existing `poster_url` values (`"poster_url" in df.columns`); skip rows whose stripped string starts with `"http"` and does not start with/contain `placehold.co`, so re-runs skip completed TMDB/Wikipedia URLs and retry failed/placeholder entries.
- **Resolution Pipeline (`ThreadPoolExecutor(max_workers=12)`):**
  1. **TMDB API v3 (optional):** When `TMDB_API_KEY` is non-empty, `GET https://api.themoviedb.org/3/movie/{id}?api_key=...` (`timeout=3.0`); return `https://image.tmdb.org/t/p/w500{poster_path}` if `poster_path` is a non-empty string.
  2. **Wikipedia REST v1 fallback:** Query `https://en.wikipedia.org/api/rest_v1/page/summary/{quote(slug, safe="")}` using underscore-joined title candidates (`{slug}_({year}_film)` when `release_year` is present, then `{slug}`) with an explicit descriptive `User-Agent` header (`CineMatchRecM/1.0`) and single brief retry on HTTP `429`; return `thumbnail["source"]` when present.
  3. **Placeholder fallback:** `https://placehold.co/500x750/0e1117/e4e4e7?text={quote_plus(title)}` (`quote` encoded title).
- **Checkpointing & Reporting:** Update `df["poster_url"]` (`"string"` dtype) and flush to `movies.parquet` every `500` processed rows plus on completion, printing progress and final non-placeholder coverage `%` (plus verified `movies.parquet` size `< 10 MB`).
- **API Integration ([backend/api.py](../../../backend/api.py)):** Add `_stored_poster(row)` and `_resolve_posters(rows)` so `GET /movies` and `GET /recommend` use `row["poster_url"]` directly from `movies.parquet` whenever present and call `_fetch_posters_batch()`/`fetch_poster_url()` only for rows missing `poster_url`.
