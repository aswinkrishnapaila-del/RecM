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

export interface RecommendResponse {
  selected: Movie;
  recommendations: Recommendation[];
}

const API_BASE = (import.meta.env?.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

async function requestJson<T>(path: string, params: Record<string, string>): Promise<T> {
  const query = new URLSearchParams(params).toString();
  const res = await fetch(`${API_BASE}${path}?${query}`);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      // Preserve HTTP statusText when error body is not JSON.
    }
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return (await res.json()) as T;
}

export async function fetchMovies(q = ""): Promise<Movie[]> {
  const data = await requestJson<{ movies: Movie[] }>("/movies", { q });
  return data.movies;
}

export async function fetchRecommendations(
  title: string,
  qualityWeight = 0.25,
  topN?: number,
): Promise<RecommendResponse> {
  const params: Record<string, string> = {
    title,
    quality_weight: String(qualityWeight),
  };
  if (topN !== undefined) params.top_n = String(topN);
  return requestJson<RecommendResponse>("/recommend", params);
}
