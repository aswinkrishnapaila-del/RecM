import type { Movie } from "@/lib/api";

export const WATCHLIST_KEY = "cinematch_watchlist";
export const MAX_WATCHLIST = 20;

const isFiniteNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export function isValidMovie(value: unknown): value is Movie {
  if (!value || typeof value !== "object") return false;
  const m = value as Record<string, unknown>;
  return (
    isFiniteNum(m.id) &&
    typeof m.title === "string" &&
    m.title.length > 0 &&
    typeof m.overview === "string" &&
    typeof m.director === "string" &&
    (m.release_year === null || isFiniteNum(m.release_year)) &&
    Array.isArray(m.genres) &&
    m.genres.every((g) => typeof g === "string") &&
    isFiniteNum(m.vote_average) &&
    isFiniteNum(m.vote_count) &&
    isFiniteNum(m.weighted_score) &&
    typeof m.poster_url === "string"
  );
}

export function toPlainMovie(m: Movie): Movie {
  return {
    id: m.id,
    title: m.title,
    overview: m.overview,
    genres: [...m.genres],
    director: m.director,
    release_year: m.release_year,
    vote_average: m.vote_average,
    vote_count: m.vote_count,
    weighted_score: m.weighted_score,
    poster_url: m.poster_url,
  };
}

export function readWatchlist(storage?: Pick<Storage, "getItem">): Movie[] {
  try {
    const store = storage ?? (typeof window !== "undefined" ? window.localStorage : undefined);
    if (!store) return [];
    const parsed: unknown = JSON.parse(store.getItem(WATCHLIST_KEY) ?? "[]");
    if (!Array.isArray(parsed)) return [];
    const seen = new Set<number>();
    const out: Movie[] = [];
    for (const item of parsed) {
      if (!isValidMovie(item) || seen.has(item.id)) continue;
      seen.add(item.id);
      out.push(toPlainMovie(item));
      if (out.length >= MAX_WATCHLIST) break;
    }
    return out;
  } catch {
    return [];
  }
}

export function toggleWatchlistItem(
  prev: Movie[],
  movie: Movie,
  storage?: Pick<Storage, "setItem">,
): Movie[] {
  const next = prev.some((m) => m.id === movie.id)
    ? prev.filter((m) => m.id !== movie.id)
    : [toPlainMovie(movie), ...prev.filter((m) => m.id !== movie.id)].slice(0, MAX_WATCHLIST);
  try {
    const store = storage ?? (typeof window !== "undefined" ? window.localStorage : undefined);
    store?.setItem(WATCHLIST_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage quota or private-mode write failures.
  }
  return next;
}
