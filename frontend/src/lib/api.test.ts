import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";

import { fetchMovies, fetchRecommendations, type Movie, type RecommendResponse } from "./api.ts";

const sampleMovie: Movie = {
  id: 27205,
  title: "Inception",
  overview: "Dream heist.",
  genres: ["Action", "Science Fiction"],
  director: "Christopher Nolan",
  release_year: 2010,
  vote_average: 8.1,
  vote_count: 13752,
  weighted_score: 7.9,
  poster_url: "https://image.tmdb.org/t/p/w500/poster.jpg",
};

test("fetchMovies unwraps movies list and encodes query", async () => {
  const calls: string[] = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    calls.push(String(input));
    return new Response(JSON.stringify({ movies: [sampleMovie] }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  }) as typeof fetch;

  try {
    const emptyRes = await fetchMovies("");
    assert.equal(emptyRes.length, 1);
    assert.equal(emptyRes[0].title, "Inception");
    assert.equal(calls[0], "http://localhost:8000/movies?q=");

    await fetchMovies("dark & knight?");
    assert.equal(calls[1], "http://localhost:8000/movies?q=dark+%26+knight%3F");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("fetchRecommendations requests /recommend and throws on HTTP error", async () => {
  const calls: string[] = [];
  const origFetch = globalThis.fetch;
  const payload: RecommendResponse = {
    selected: sampleMovie,
    recommendations: [
      {
        ...sampleMovie,
        id: 155,
        title: "The Dark Knight",
        similarity: 0.45,
        hybrid_score: 0.52,
        shared_genres: ["Action"],
      },
    ],
  };

  globalThis.fetch = (async (input: RequestInfo | URL) => {
    const url = String(input);
    calls.push(url);
    if (url.includes("Unknown")) {
      return new Response(JSON.stringify({ detail: "Movie 'Unknown' not found" }), { status: 404 });
    }
    return new Response(JSON.stringify(payload), { status: 200 });
  }) as typeof fetch;

  try {
    const res = await fetchRecommendations("Inception", 0.25);
    assert.equal(res.selected.id, 27205);
    assert.equal(res.recommendations[0].shared_genres[0], "Action");
    assert.equal(calls[0], "http://localhost:8000/recommend?title=Inception&quality_weight=0.25");

    await assert.rejects(() => fetchRecommendations("Unknown", 0.3), /404.*not found/i);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("index.html includes editorial Google Fonts and ui contains only 5 shadcn components", () => {
  const root = resolve(import.meta.dirname, "../..");
  const html = readFileSync(resolve(root, "index.html"), "utf-8");
  for (const font of ["Instrument+Serif", "Inter", "JetBrains+Mono"]) {
    assert.ok(html.includes(font), `missing font ${font}`);
  }
  const uiFiles = readdirSync(resolve(root, "src/components/ui")).sort();
  assert.deepEqual(uiFiles, ["badge.tsx", "button.tsx", "dialog.tsx", "input.tsx", "slider.tsx"]);
});
