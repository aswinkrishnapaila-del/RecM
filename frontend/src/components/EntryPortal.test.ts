import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

import { computeParallax } from "../lib/portal.ts";

const frontendRoot = resolve(import.meta.dirname, "../..");

test("computeParallax normalizes, clamps out-of-bounds, and handles non-positive dims", () => {
  assert.deepEqual(computeParallax(0, 0, 100, 100), { px: -1, py: -1 });
  assert.deepEqual(computeParallax(50, 50, 100, 100), { px: 0, py: 0 });
  assert.deepEqual(computeParallax(100, 100, 100, 100), { px: 1, py: 1 });
  assert.deepEqual(computeParallax(-50, 250, 100, 100), { px: -1, py: 1 });
  assert.deepEqual(computeParallax(10, 10, 0, 0), { px: 0, py: 0 });
  assert.deepEqual(computeParallax(10, 10, -20, 100), { px: 0, py: 0 });
});

test("EntryPortal renders studio blueprint, Liquid Glass CTA, and handles custom stills", async () => {
  const server = await createServer({
    root: frontendRoot,
    server: { middlewareMode: true },
    appType: "custom",
    logLevel: "silent",
  });
  try {
    const mod = (await server.ssrLoadModule("/src/components/EntryPortal.tsx")) as {
      EntryPortal: (props: {
        onEnter: () => void;
        stills?: Array<{ title: string; year?: number | string | null; posterUrl?: string }>;
        backendStatus?: "waking" | "ready" | "error";
        onRetry?: () => void;
      }) => React.ReactElement;
    };

    const html = renderToStaticMarkup(createElement(mod.EntryPortal, { onEnter: () => {} }));
    assert.match(html, /CINEMATCH/);
    assert.match(html, /SHEET 01/);
    assert.match(html, /SCALE 1:1/);
    assert.match(html, /Enter Experience/);
    assert.match(html, /WAKING ML ENGINE\.\.\./);
    assert.match(html, /bg-amber-400/);
    assert.match(html, /aria-pressed="false"/);
    assert.equal((html.match(/data-liquid-glass/g) ?? []).length, 1);
    assert.match(html, /display:inline-flex/);
    assert.equal((html.match(/data-blueprint-col/g) ?? []).length, 12);
    assert.equal((html.match(/portal-still/g) ?? []).length, 4);
    assert.equal((html.match(/animate-pulse/g) ?? []).length >= 5, true);

    const readyHtml = renderToStaticMarkup(
      createElement(mod.EntryPortal, {
        onEnter: () => {},
        backendStatus: "ready",
        stills: [
          { title: "SOLARIS", year: null, posterUrl: "https://example.com/solaris.jpg" },
          { title: "STALKER", year: 1979 },
          { title: "MIRROR", year: 1975 },
          { title: "NOSTALGHIA", year: 1983 },
          { title: "EXTRA", year: 2020 },
        ],
      }),
    );
    assert.equal((readyHtml.match(/portal-still/g) ?? []).length, 4);
    assert.match(readyHtml, /src="https:\/\/example\.com\/solaris\.jpg"/);
    assert.match(readyHtml, /ARCHIVE/);
    assert.match(readyHtml, /ENGINE READY/);
    assert.match(readyHtml, /bg-emerald-400/);
    assert.doesNotMatch(readyHtml, /EXTRA/);

    const errHtml = renderToStaticMarkup(
      createElement(mod.EntryPortal, { onEnter: () => {}, backendStatus: "error", onRetry: () => {}, stills: [] }),
    );
    assert.match(errHtml, /bg-red-400/);
    assert.match(errHtml, /RETRY/);
    assert.equal((errHtml.match(/portal-still/g) ?? []).length, 4);
    assert.match(errHtml, /bg-zinc-900/);
  } finally {
    await server.close();
  }
});

test("EntryPortal uses single RAF parallax loop and Anime.js v4 APIs", () => {
  const src = readFileSync(resolve(frontendRoot, "src/components/EntryPortal.tsx"), "utf-8");
  for (const symbol of [
    "createScope",
    "createTimeline",
    "animate",
    "stagger",
    "scope.revert()",
    "addEventListener",
    "removeEventListener",
    "onPointerLeave",
    "rafRef",
    "requestAnimationFrame",
    "cancelAnimationFrame",
    "translate3d(",
    "strength: 0.35",
    "depth: 0.6",
    "curvature: 0.45",
    "dispersion: 0.25",
    "bend: 0.4",
    "sheen: 0.6",
    "frost: 3",
    "motionOff ?",
  ]) {
    assert.ok(src.includes(symbol), `missing ${symbol}`);
  }
});
