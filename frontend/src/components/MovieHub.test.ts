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

const sampleRecs: Recommendation[] = [
  {
    id: 1,
    title: "The Prestige",
    overview: "Rival magicians.",
    genres: ["Drama", "Mystery", "Thriller"],
    director: "Christopher Nolan",
    release_year: 2006,
    vote_average: 8.0,
    vote_count: 4510,
    weighted_score: 7.7,
    poster_url: "https://example.com/prestige.jpg",
    similarity: 0.42,
    hybrid_score: 0.58,
    shared_genres: ["Mystery", "Thriller"],
  },
  {
    id: 2,
    title: "Interstellar",
    overview: "Through a wormhole.",
    genres: ["Adventure", "Science Fiction"],
    director: "Christopher Nolan",
    release_year: 2014,
    vote_average: 8.1,
    vote_count: 10867,
    weighted_score: 7.9,
    poster_url: "https://example.com/interstellar.jpg",
    similarity: 0.39,
    hybrid_score: 0.54,
    shared_genres: ["Science Fiction"],
  },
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

test("MovieCarousel, MovieHub, and App render expected controls and Liquid Glass wrappers", async () => {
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
        onSelectIndex: (i: number) => void;
        onInspect: (m: Recommendation) => void;
      }) => React.ReactElement;
    };
    const carouselHtml = renderToStaticMarkup(
      createElement(carouselMod.MovieCarousel, {
        items: sampleRecs,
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

    const hubMod = (await server.ssrLoadModule("/src/components/MovieHub.tsx")) as {
      MovieHub: (props: { initialMovies?: Recommendation[] }) => React.ReactElement;
    };
    const hubHtml = renderToStaticMarkup(createElement(hubMod.MovieHub, { initialMovies: sampleRecs }));
    assert.match(hubHtml, /Search 4,803 films/i);
    assert.match(hubHtml, /quality weight/i);
    assert.match(hubHtml, /0\.25/);

    const appMod = (await server.ssrLoadModule("/src/App.tsx")) as {
      default: () => React.ReactElement;
    };
    const appHtml = renderToStaticMarkup(createElement(appMod.default));
    assert.match(appHtml, /CINEMATCH/);
    assert.match(appHtml, /Enter Studio/);

    const carouselSrc = readFileSync(resolve(frontendRoot, "src/components/MovieCarousel.tsx"), "utf-8");
    for (const sym of ["createScope", "animate", "scope.revert()", "ArrowLeft", "ArrowRight"]) {
      assert.ok(carouselSrc.includes(sym), `MovieCarousel missing ${sym}`);
    }
    const hubSrc = readFileSync(resolve(frontendRoot, "src/components/MovieHub.tsx"), "utf-8");
    for (const sym of ["Dialog", "Slider", "Badge", "Input", "Use as Seed Movie"]) {
      assert.ok(hubSrc.includes(sym), `MovieHub missing ${sym}`);
    }
  } finally {
    await server.close();
  }
});
