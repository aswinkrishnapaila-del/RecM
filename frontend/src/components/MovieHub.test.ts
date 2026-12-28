import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

import type { Recommendation } from "../lib/api.ts";
import { computeCoverflowSlot } from "../lib/coverflow.ts";

const frontendRoot = resolve(import.meta.dirname, "../..");

const makeRec = (id: number, title: string, score = 0.5): Recommendation => ({
  id,
  title,
  overview: `Synopsis for ${title}.`,
  genres: ["Drama", "Mystery", "Thriller"],
  director: "Christopher Nolan",
  release_year: 2006 + id,
  vote_average: 8.0,
  vote_count: 4510,
  weighted_score: 7.7,
  poster_url: `https://example.com/${id}.jpg`,
  similarity: 0.42,
  hybrid_score: score,
  shared_genres: ["Mystery", "Thriller"],
});

const sixRecs: Recommendation[] = [
  makeRec(1, "The Prestige", 0.58),
  makeRec(2, "Interstellar", 0.54),
  makeRec(3, "Memento", 0.5),
  makeRec(4, "Inception", 0.48),
  makeRec(5, "Dunkirk", 0.44),
  makeRec(6, "Tenet", 0.4),
];

test("computeCoverflowSlot positions center card upright at 1.06 scale and tilts side cards at 0.86", () => {
  assert.deepEqual(computeCoverflowSlot(0), { x: 0, scale: 1.06, rotateY: 0, zIndex: 20, opacity: 1 });
  const right = computeCoverflowSlot(1);
  const left = computeCoverflowSlot(-1);
  assert.equal(right.scale, 0.86);
  assert.equal(left.scale, 0.86);
  assert.equal(right.x, -left.x);
  assert.equal(right.rotateY, -left.rotateY);
  assert.ok(right.rotateY < 0);
  assert.ok(right.zIndex < 20);
  assert.equal(computeCoverflowSlot(4).opacity, 0);
});

test("MovieCarousel, MovieHub, and App enforce roving tabIndex, loading state, and persistent animation scope", async () => {
  const server = await createServer({
    root: frontendRoot,
    server: { middlewareMode: true },
    appType: "custom",
    logLevel: "silent",
  });
  try {
    const carouselMod = (await server.ssrLoadModule("/src/components/MovieCarousel.tsx")) as {
      MovieCarousel: (props: {
        items: Recommendation[];
        activeIndex: number;
        loading?: boolean;
        onSelectIndex: (i: number) => void;
        onInspect: (m: Recommendation) => void;
      }) => React.ReactElement;
    };
    const carouselHtml = renderToStaticMarkup(
      createElement(carouselMod.MovieCarousel, {
        items: sixRecs,
        activeIndex: 0,
        onSelectIndex: () => {},
        onInspect: () => {},
      }),
    );
    assert.match(carouselHtml, /58% MATCH/);
    assert.match(carouselHtml, /Previous recommendation/);
    assert.match(carouselHtml, /Next recommendation/);
    assert.equal((carouselHtml.match(/data-liquid-glass/g) ?? []).length, 3);
    assert.match(carouselHtml, /z-index:20/);
    assert.match(carouselHtml, /data-card-index="4"[^>]*aria-hidden="true"/);
    assert.match(carouselHtml, /data-card-index="4"[^>]*pointer-events:none/);
    assert.match(carouselHtml, /data-card-index="0"[^>]*><button[^>]*tabindex="0"[^>]*>[\s\S]*?The Prestige/i);
    assert.match(carouselHtml, /data-card-index="1"[^>]*><button[^>]*tabindex="-1"[^>]*>[\s\S]*?Interstellar/i);

    const loadingHtml = renderToStaticMarkup(
      createElement(carouselMod.MovieCarousel, {
        items: [],
        activeIndex: 0,
        loading: true,
        onSelectIndex: () => {},
        onInspect: () => {},
      }),
    );
    assert.match(loadingHtml, /Loading recommendations/i);
    assert.doesNotMatch(loadingHtml, /No recommendations loaded/i);

    const genreOnlyHtml = renderToStaticMarkup(
      createElement(carouselMod.MovieCarousel as unknown as (p: Record<string, unknown>) => React.ReactElement, {
        items: [{ id: 101, title: "SciFi Seed", overview: "", genres: ["Science Fiction"], director: "Nolan", release_year: 2010, vote_average: 8.4, vote_count: 1000, weighted_score: 8.0, poster_url: "/p.jpg" }],
        activeIndex: 0,
        watchlistIds: new Set([101]),
        onSelectIndex: () => {},
        onInspect: () => {},
        onToggleWatchlist: () => {},
      }),
    );
    assert.doesNotMatch(genreOnlyHtml, /NaN/);
    assert.match(genreOnlyHtml, /★ 8\.4/);
    assert.match(genreOnlyHtml, /Remove SciFi Seed from watchlist/i);

    const hubMod = (await server.ssrLoadModule("/src/components/MovieHub.tsx")) as {
      MovieHub: (props: { initialMovies?: Recommendation[] }) => React.ReactElement;
    };
    const hubHtml = renderToStaticMarkup(createElement(hubMod.MovieHub, { initialMovies: sixRecs }));
    assert.match(hubHtml, /Search 4,803 films/i);
    assert.match(hubHtml, /quality weight/i);
    assert.match(hubHtml, /0\.25/);
    assert.match(hubHtml, /Loading recommendations/i);
    assert.match(hubHtml, /Watchlist \(0\)/);
    for (const g of ["Sci-Fi", "Thriller", "Animation", "Drama", "Action", "Crime"]) {
      assert.match(hubHtml, new RegExp(g));
    }

    const appMod = (await server.ssrLoadModule("/src/App.tsx")) as {
      default: () => React.ReactElement;
    };
    const appHtml = renderToStaticMarkup(createElement(appMod.default));
    assert.match(appHtml, /CINEMATCH/);
    assert.match(appHtml, /Enter Studio/);

    const carouselSrc = readFileSync(resolve(frontendRoot, "src/components/MovieCarousel.tsx"), "utf-8");
    for (const sym of ["createScope", "animate", "scope.revert()", "useLayoutEffect", "utils.set", "ArrowLeft", "ArrowRight", "e.currentTarget.focus", "onToggleWatchlist"]) {
      assert.ok(carouselSrc.includes(sym), `MovieCarousel missing ${sym}`);
    }
    assert.ok(carouselSrc.includes("[activeIndex, items]"), "MovieCarousel effect must watch [activeIndex, items]");

    const hubSrc = readFileSync(resolve(frontendRoot, "src/components/MovieHub.tsx"), "utf-8");
    for (const sym of ["Dialog", "Slider", "Badge", "Input", "Use as Seed Movie", "remoteSearch.query", "setSelected(movie)", "movie.title !== seedTitle", "cinematch_watchlist", "slice(0, 20)"]) {
      assert.ok(hubSrc.includes(sym), `MovieHub missing ${sym}`);
    }
  } finally {
    await server.close();
  }
});
