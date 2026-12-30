export interface Movie {
  id: number;
  title: string;
  overview: string;
  genres: string[];
  director: string;
  release_year: number | null;
  vote_average: number;
  vote_count: number;
  weighted_score: number;
  poster_url: string;
}

export interface Recommendation extends Movie {
  similarity: number;
  hybrid_score: number;
  shared_genres: string[];
}

export type CarouselMovie = Movie & Partial<Recommendation>;

export interface RecommendResponse {
  selected: Movie;
  recommendations: Recommendation[];
}

export function resolveApiBase(rawUrl: string | undefined = import.meta.env?.VITE_API_URL): string {
  const trimmed = rawUrl?.trim();
  return (trimmed ? trimmed : "http://localhost:8000").replace(/\/+$/, "");
}

function formatDetail(detail: unknown): string | null {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => (typeof item === "object" && item && "msg" in item && typeof item.msg === "string" ? item.msg : JSON.stringify(item)))
      .join("; ");
  }
  return null;
}

async function requestJson<T>(
  path: string,
  params: Record<string, string>,
  signal?: AbortSignal,
): Promise<T> {
  const query = new URLSearchParams(params).toString();
  const res = await fetch(`${resolveApiBase()}${path}${query ? `?${query}` : ""}`, { signal });
  if (!res.ok) {
    let detail = res.statusText || "Request failed";
    try {
      const body = (await res.json()) as { detail?: unknown };
      detail = formatDetail(body?.detail) ?? detail;
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") throw err;
      // Preserve HTTP status fallback when error body is not JSON.
    }
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return (await res.json()) as T;
}

export async function fetchMovies(q = "", genre = "", signal?: AbortSignal): Promise<Movie[]> {
  const params: Record<string, string> = { q };
  if (genre) params.genre = genre;
  const data = await requestJson<{ movies: Movie[] }>("/movies", params, signal);
  return data.movies;
}

export async function fetchRecommendations(
  title: string,
  qualityWeight?: number,
  signal?: AbortSignal,
): Promise<RecommendResponse>;
export async function fetchRecommendations(
  title: string,
  qualityWeight?: number,
  topN?: number,
  signal?: AbortSignal,
): Promise<RecommendResponse>;
export async function fetchRecommendations(
  title: string,
  qualityWeight = 0.25,
  topNOrSignal?: number | AbortSignal,
  signalArg?: AbortSignal,
): Promise<RecommendResponse> {
  const params: Record<string, string> = {
    title,
    quality_weight: String(qualityWeight),
  };
  const isSignalArg = typeof topNOrSignal === "object" && topNOrSignal !== null;
  const signal = isSignalArg ? topNOrSignal : signalArg;
  if (typeof topNOrSignal === "number") params.top_n = String(topNOrSignal);
  return requestJson<RecommendResponse>("/recommend", params, signal);
}

export async function fetchTrailerKey(movieId: number, signal?: AbortSignal): Promise<string | null> {
  const data = await requestJson<{ key?: unknown }>(`/trailer/${movieId}`, {}, signal);
  return typeof data.key === "string" && /^[\w-]{1,32}$/.test(data.key) ? data.key : null;
}
