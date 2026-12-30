import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";

import {
  fetchMovies,
  fetchRecommendations,
  fetchTrailerKey,
  resolveApiBase,
  type Movie,
  type RecommendResponse,
} from "./api.ts";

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

test("resolveApiBase handles default, blank, custom URL, and trailing slashes", () => {
  assert.equal(resolveApiBase(undefined), "http://localhost:8000");
  assert.equal(resolveApiBase(""), "http://localhost:8000");
  assert.equal(resolveApiBase("   "), "http://localhost:8000");
  assert.equal(resolveApiBase("http://127.0.0.1:9000///"), "http://127.0.0.1:9000");
});

test("fetchMovies unwraps movies, encodes special chars, and surfaces non-JSON errors", async () => {
  const calls: string[] = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    const url = String(input);
    calls.push(url);
    if (url.includes("broken")) {
      return new Response("Bad Gateway", { status: 502, statusText: "" });
    }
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

    await fetchMovies("c++ 100% & ?");
    assert.equal(calls[1], "http://localhost:8000/movies?q=c%2B%2B+100%25+%26+%3F");

    const ctrl = new AbortController();
    await fetchMovies("dark", "Sci-Fi", ctrl.signal);
    assert.equal(calls[2], "http://localhost:8000/movies?q=dark&genre=Sci-Fi");

    await assert.rejects(() => fetchMovies("broken"), /API 502: Request failed/);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("fetchRecommendations sends top_n/encoded title and formats 404 & 422 array errors", async () => {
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

  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push(`${url}${init?.signal ? "#sig" : ""}`);
    if (url.includes("Unknown")) {
      return new Response(JSON.stringify({ detail: "Movie 'Unknown' not found" }), { status: 404 });
    }
    if (url.includes("title=&")) {
      return new Response(
        JSON.stringify({ detail: [{ msg: "String should have at least 1 character" }] }),
        { status: 422 },
      );
    }
    return new Response(JSON.stringify(payload), { status: 200 });
  }) as typeof fetch;

  try {
    const res = await fetchRecommendations("M*A*S*H + 100% & ?", 0.25, 8);
    assert.equal(res.selected.id, 27205);
    assert.equal(res.recommendations[0].shared_genres[0], "Action");
    assert.equal(
      calls[0],
      "http://localhost:8000/recommend?title=M*A*S*H+%2B+100%25+%26+%3F&quality_weight=0.25&top_n=8",
    );

    const ctrl = new AbortController();
    await (fetchRecommendations as (t: string, q?: number, s?: AbortSignal) => Promise<RecommendResponse>)("Inception", 0.3, ctrl.signal);
    assert.equal(calls[1], "http://localhost:8000/recommend?title=Inception&quality_weight=0.3#sig");

    await assert.rejects(() => fetchRecommendations("Unknown", 0.3), /404.*not found/i);
    await assert.rejects(() => fetchRecommendations("", 0.3), /API 422: String should have at least 1 character/);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("fetchTrailerKey queries /trailer/{id} and rejects unsafe keys", async () => {
  const calls: string[] = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    const url = String(input);
    calls.push(url);
    if (url.endsWith("/27205")) return new Response(JSON.stringify({ key: "dQw4w9WgXcQ" }), { status: 200 });
    if (url.endsWith("/666")) return new Response(JSON.stringify({ key: "../../evil" }), { status: 200 });
    return new Response(JSON.stringify({ key: null }), { status: 200 });
  }) as typeof fetch;

  try {
    assert.equal(await fetchTrailerKey(27205), "dQw4w9WgXcQ");
    assert.equal(calls[0], "http://localhost:8000/trailer/27205");
    assert.equal(await fetchTrailerKey(666), null);
    assert.equal(await fetchTrailerKey(999), null);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("requestJson rethrows AbortError instead of swallowing cancellation during error body read", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = (async () => ({
    ok: false,
    status: 500,
    statusText: "Internal Server Error",
    json: async () => {
      throw new DOMException("Aborted", "AbortError");
    },
  })) as unknown as typeof fetch;

  try {
    await assert.rejects(() => fetchMovies("inception"), (err: unknown) => err instanceof DOMException && err.name === "AbortError");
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
