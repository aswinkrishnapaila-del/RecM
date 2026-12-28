import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const frontendRoot = resolve(import.meta.dirname, "../..");

test("EntryPortal renders studio blueprint grid, metadata strip, liquid-glass CTA, and pause control", async () => {
  const server = await createServer({
    root: frontendRoot,
    server: { middlewareMode: true },
    appType: "custom",
    logLevel: "silent",
  });
  try {
    const mod = (await server.ssrLoadModule("/src/components/EntryPortal.tsx")) as {
      EntryPortal: (props: { onEnter: () => void }) => React.ReactElement;
      PORTAL_OPTICS: Record<string, number>;
      computeParallax: (x: number, y: number, w: number, h: number) => { px: number; py: number };
    };

    assert.deepEqual(mod.PORTAL_OPTICS, {
      strength: 0.35,
      depth: 0.6,
      curvature: 0.45,
      dispersion: 0.25,
      bend: 0.4,
      sheen: 0.6,
      frost: 3,
    });
    assert.deepEqual(mod.computeParallax(0, 0, 100, 100), { px: -1, py: -1 });
    assert.deepEqual(mod.computeParallax(50, 50, 100, 100), { px: 0, py: 0 });
    assert.deepEqual(mod.computeParallax(100, 100, 100, 100), { px: 1, py: 1 });
    assert.deepEqual(mod.computeParallax(10, 10, 0, 0), { px: 0, py: 0 });

    const html = renderToStaticMarkup(createElement(mod.EntryPortal, { onEnter: () => {} }));
    assert.match(html, /CINEMATCH/);
    assert.match(html, /SHEET 01/);
    assert.match(html, /SCALE 1:1/);
    assert.match(html, /Enter Studio/);
    assert.match(html, /aria-pressed="false"/);
    assert.match(html, /data-liquid-glass/);
    assert.equal((html.match(/data-blueprint-col/g) ?? []).length, 12);
    assert.equal((html.match(/portal-still/g) ?? []).length, 4);
  } finally {
    await server.close();
  }
});

test("EntryPortal uses Anime.js v4 scope/timeline/animate/stagger with revert cleanup and stays concise", () => {
  const src = readFileSync(resolve(frontendRoot, "src/components/EntryPortal.tsx"), "utf-8");
  for (const symbol of ["createScope", "createTimeline", "animate", "stagger", "scope.revert()"]) {
    assert.ok(src.includes(symbol), `missing ${symbol}`);
  }
  assert.ok(src.split(/\r?\n/).length <= 115, `expected <= 115 lines, got ${src.split(/\r?\n/).length}`);
});
