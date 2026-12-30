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
    assert.equal((carouselHtml.match(/data-liquid-glass/g) ?? []).length, 0);
    assert.match(carouselHtml, /z-index:20/);
    assert.match(carouselHtml, /data-card-index="4"[^>]*aria-hidden="true"/);
    assert.match(carouselHtml, /data-card-index="4"[^>]*visibility:hidden/);
    assert.match(carouselHtml, /data-card-index="4"[^>]*pointer-events:none/);
    assert.match(carouselHtml, /decoding="async"/);
    assert.match(carouselHtml, /loading="eager"/);
    assert.match(carouselHtml, /loading="lazy"/);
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
        items: sixRecs.map((m, idx) =>
          idx === 0
            ? { ...m, id: 101, title: "SciFi Seed", vote_average: 8.4, hybrid_score: undefined, similarity: undefined, shared_genres: undefined }
            : m,
        ),
        activeIndex: 0,
        watchlistIds: new Set([101]),
        onSelectIndex: () => {},
        onInspect: () => {},
        onToggleWatchlist: () => {},
      }),
    );
    assert.doesNotMatch(genreOnlyHtml, /NaN/);
    assert.match(genreOnlyHtml, /★ 8\.4/);
    assert.match(genreOnlyHtml, /<\/button><button[^>]*aria-label="Remove SciFi Seed from watchlist"/i);
    assert.match(genreOnlyHtml, /data-card-index="4"[\s\S]*?tabindex="-1"[^>]*disabled=""[^>]*aria-label="Save Dunkirk to watchlist"/i);

    const wlMod = (await server.ssrLoadModule("/src/lib/watchlist.ts")) as {
      WATCHLIST_KEY: string;
      readWatchlist: (s?: Pick<Storage, "getItem">) => Recommendation[];
      toggleWatchlistItem: (prev: Recommendation[], movie: Recommendation, s?: Pick<Storage, "setItem">) => Recommendation[];
    };
    assert.equal(wlMod.WATCHLIST_KEY, "cinematch_watchlist");
    const store = new Map<string, string>();
    const storage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); } };
    store.set("cinematch_watchlist", "{broken");
    assert.deepEqual(wlMod.readWatchlist(storage), []);
    store.set(
      "cinematch_watchlist",
      JSON.stringify([
        { id: 1, title: "BadGenres", overview: "", director: "", genres: "Drama", vote_average: 7, vote_count: 10, weighted_score: 7, release_year: 2020, poster_url: "/p.jpg" },
        { id: 2, title: "BadElem", overview: "", director: "", genres: ["Action", 42], vote_average: 7, vote_count: 10, weighted_score: 7, release_year: 2020, poster_url: "/p.jpg" },
        { ...sixRecs[0], id: Number.NaN },
        { ...sixRecs[0], id: "not-a-num" },
        sixRecs[0],
        { ...sixRecs[0], title: "DuplicateID" },
        sixRecs[1],
      ]),
    );
    assert.deepEqual(wlMod.readWatchlist(storage).map((m) => m.title), ["The Prestige", "Interstellar"]);

    let list: Recommendation[] = [];
    for (let id = 1; id <= 25; id++) {
      list = wlMod.toggleWatchlistItem(list, { ...sixRecs[0], id, title: `Film ${id}` }, storage);
    }
    assert.equal(list.length, 20);
    assert.equal(list[0].id, 25);
    assert.equal("hybrid_score" in JSON.parse(store.get("cinematch_watchlist")!)[0], false);
    list = wlMod.toggleWatchlistItem(list, list[0], storage);
    assert.equal(list.length, 19);

    const hubMod = (await server.ssrLoadModule("/src/components/MovieHub.tsx")) as {
      MovieHub: (props: { initialMovies?: Recommendation[] }) => React.ReactElement;
    };
    const hubHtml = renderToStaticMarkup(createElement(hubMod.MovieHub, { initialMovies: sixRecs }));
    assert.match(hubHtml, /Search 4,803 films/i);
    assert.match(hubHtml, /quality weight/i);
    assert.match(hubHtml, /0\.25/);
    assert.match(hubHtml, /Loading recommendations/i);
    assert.match(hubHtml, /h-\[460px\]/);
    assert.equal((hubHtml.match(/animate-pulse/g) ?? []).length >= 5, true);
    assert.equal((hubHtml.match(/bg-zinc-900/g) ?? []).length >= 5, true);
    assert.match(hubHtml, /Watchlist \(0\)/);
    for (const g of ["Sci-Fi", "Thriller", "Animation", "Drama", "Action", "Crime"]) {
      assert.match(hubHtml, new RegExp(g));
    }

    const appMod = (await server.ssrLoadModule("/src/App.tsx")) as {
      default: () => React.ReactElement;
    };
    const appHtml = renderToStaticMarkup(createElement(appMod.default));
    assert.match(appHtml, /CINEMATCH/);
    assert.match(appHtml, /Enter Experience/);
    assert.match(appHtml, /WAKING ML ENGINE\.\.\./);

    const appSrc = readFileSync(resolve(frontendRoot, "src/App.tsx"), "utf-8");
    for (const sym of ['"waking"', '"ready"', '"error"', "backendStatus", "retryCount", "onRetry"]) {
      assert.ok(appSrc.includes(sym), `App missing ${sym}`);
    }

    const carouselSrc = readFileSync(resolve(frontendRoot, "src/components/MovieCarousel.tsx"), "utf-8");
    for (const sym of ["createScope", "animate", "scope.revert()", "useLayoutEffect", "utils.set", "utils.remove(el)", "ArrowLeft", "ArrowRight", "e.currentTarget.focus", "onToggleWatchlist", "e.stopPropagation()", "cardRefs", "translateX", 'composition: "replace"', "duration: 420", 'ease: "outExpo"', "contain-layout", "contain-paint", 'decoding="async"', "h-[460px]"]) {
      assert.ok(carouselSrc.includes(sym), `MovieCarousel missing ${sym}`);
    }
    assert.ok(!carouselSrc.includes("@samasante/liquid-glass") && !carouselSrc.includes("backdrop-blur"), "MovieCarousel must not use Glass or backdrop-blur");
    assert.ok(carouselSrc.includes("[activeIndex, items]"), "MovieCarousel effect must watch [activeIndex, items]");

    const hubSrc = readFileSync(resolve(frontendRoot, "src/components/MovieHub.tsx"), "utf-8");
    for (const sym of ["Dialog", "Slider", "Badge", "Input", "Use as Seed Movie", "remoteSearch.query", "setSelected(movie)", "movie.title !== seedTitle", "genreKey", "readWatchlist", "toggleWatchlistItem", "DialogDescription", ">Similar<", ">Remove<", "Find movies similar to", "from watchlist", "fetchTrailerKey", "Watch Trailer", "youtube-nocookie.com/embed/", "autoplay=1&rel=0", "aspect-video", "youtube.com/results?search_query=", "max-h-[90vh] overflow-y-auto", "sliderValue", "onValueCommitted", "CarouselSkeleton", "h-[460px]", "slowWake", "3000", "clearTimeout", "Waking Render free-tier server... first cold start takes ~25s"]) {
      assert.ok(hubSrc.includes(sym), `MovieHub missing ${sym}`);
    }
  } finally {
    await server.close();
  }
});


import { test as _hubSearchTest } from "node:test";
import _hubAssert from "node:assert/strict";
import { readFileSync as _readHubSource } from "node:fs";

_hubSearchTest("MovieHub search dropdown isolates stacking order, preserves scrollbar focus, and supports keyboard combobox navigation", () => {
  const hubSource = _readHubSource(new URL("./MovieHub.tsx", import.meta.url), "utf8");

  _hubAssert.match(
    hubSource,
    /<header[^>]*className="[^"]*\brelative\b[^"]*\bz-(?:40|50)\b/,
    "<header> must establish a higher stacking context than sibling .hub-enter sections",
  );
  _hubAssert.match(
    hubSource,
    /z-50[^"]*overflow-y-auto/,
    "Dropdown list should use z-50 above sibling sections",
  );
  _hubAssert.equal(
    hubSource.includes('colorScheme: "dark"'),
    true,
    "Dropdown scroll container should opt into dark colorScheme scrollbar",
  );
  _hubAssert.equal(
    hubSource.includes("e.relatedTarget instanceof Node"),
    true,
    "onBlur must ignore null relatedTarget from scrollbar clicks",
  );
  _hubAssert.equal(
    hubSource.includes("onMouseDown={(e) => e.preventDefault()}"),
    true,
    "Result buttons must prevent premature input blur on mouse down",
  );
  _hubAssert.equal(
    hubSource.includes("tabIndex={-1}"),
    true,
    "Result option buttons must stay out of Tab order when input owns focus",
  );
  for (const token of ['role="combobox"', "aria-activedescendant", 'role="listbox"', 'role="option"', "aria-selected", "ArrowDown", "ArrowUp", '"Enter"', "scrollIntoView"]) {
    _hubAssert.equal(hubSource.includes(token), true, `Missing combobox support: ${token}`);
  }
});
