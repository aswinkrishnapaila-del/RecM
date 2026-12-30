import { animate, createScope, createTimeline, stagger, type Scope } from "animejs";
import { Glass } from "@samasante/liquid-glass";
import { ArrowUpRight, Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { computeParallax, type PortalStill } from "@/lib/portal";

export type BackendStatus = "waking" | "ready" | "error";

const PORTAL_OPTICS = { strength: 0.35, depth: 0.6, curvature: 0.45, dispersion: 0.25, bend: 0.4, sheen: 0.6, frost: 3 } as const;
const STILL_SLOTS = [
  "top-[12%] left-[5%] -rotate-3 hidden md:block", "top-[14%] right-[6%] rotate-3 hidden md:block",
  "bottom-[13%] left-[8%] rotate-2 hidden lg:block", "bottom-[11%] right-[7%] -rotate-2 hidden lg:block",
];
const isReduced = () => typeof window !== "undefined" && Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);

export function EntryPortal({ onEnter, stills = [], backendStatus = "waking", onRetry }: { onEnter: () => void; stills?: PortalStill[]; backendStatus?: BackendStatus; onRetry?: () => void }) {
  const rootRef = useRef<HTMLElement>(null), parallaxRef = useRef<HTMLDivElement>(null), scopeRef = useRef<Scope | null>(null);
  const rafRef = useRef<number | null>(null), leavingRef = useRef(false);
  const targetRef = useRef({ x: 0, y: 0 }), curRef = useRef({ x: 0, y: 0 });
  const [reduced, setReduced] = useState(isReduced);
  const [paused, setPaused] = useState(false);
  const motionOff = paused || reduced;
  const onEnterRef = useRef(onEnter), motionOffRef = useRef(motionOff);
  useEffect(() => { onEnterRef.current = onEnter; motionOffRef.current = motionOff; });

  useEffect(() => {
    const mq = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (!mq) return;
    const onChange = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    const scope = createScope({ root: rootRef }).add((self) => {
      if (!motionOffRef.current) {
        createTimeline({ defaults: { ease: "outExpo", duration: 850 } })
          .add(".portal-meta", { opacity: [0, 1], y: [14, 0], delay: stagger(60) })
          .add(".portal-line", { opacity: [0, 1], y: [28, 0], delay: stagger(90) }, "-=550")
          .add(".portal-still", { opacity: [0, 0.78], scale: [0.92, 1], y: [20, 0], delay: stagger(80) }, "-=650")
          .add(".portal-cta", { opacity: [0, 1], scale: [0.95, 1], y: [16, 0] }, "-=500");
      }
      self?.add("exit", () => {
        if (motionOffRef.current) return onEnterRef.current();
        animate(".portal-exit", { y: -32, opacity: 0, scale: 0.96, duration: 420, delay: stagger(32), ease: "inOut(3)", onComplete: () => onEnterRef.current() });
      });
    });
    scopeRef.current = scope;
    return () => { scope.revert(); scopeRef.current = null; };
  }, []);

  useEffect(() => {
    const stop = () => { if (rafRef.current !== null) cancelAnimationFrame(rafRef.current); rafRef.current = null; };
    if (motionOff) { stop(); targetRef.current = curRef.current = { x: 0, y: 0 }; if (parallaxRef.current) parallaxRef.current.style.transform = "translate3d(0px, 0px, 0)"; }
    return stop;
  }, [motionOff]);

  const scheduleParallax = (x: number, y: number) => {
    targetRef.current = { x, y };
    if (rafRef.current !== null) return;
    const step = () => {
      rafRef.current = null;
      const el = parallaxRef.current;
      if (!el || motionOffRef.current) return;
      const t = targetRef.current, c = curRef.current;
      c.x += (t.x - c.x) * 0.18; c.y += (t.y - c.y) * 0.18;
      const settled = Math.abs(t.x - c.x) < 0.05 && Math.abs(t.y - c.y) < 0.05;
      if (settled) { c.x = t.x; c.y = t.y; }
      el.style.transform = `translate3d(${c.x.toFixed(2)}px, ${c.y.toFixed(2)}px, 0)`;
      if (!settled) rafRef.current = requestAnimationFrame(step);
    };
    rafRef.current = requestAnimationFrame(step);
  };

  const handleEnter = () => {
    if (leavingRef.current) return;
    leavingRef.current = true;
    const exit = scopeRef.current?.methods.exit as (() => void) | undefined;
    if (exit) exit(); else onEnterRef.current();
  };

  return (
    <section ref={rootRef} onPointerLeave={() => { if (!motionOff) scheduleParallax(0, 0); }} onPointerMove={(e) => { if (motionOff) return; const r = e.currentTarget.getBoundingClientRect(); const { px, py } = computeParallax(e.clientX - r.left, e.clientY - r.top, r.width, r.height); scheduleParallax(px * 18, py * 14); }} className="relative flex min-h-screen flex-col justify-between overflow-hidden bg-[#0a0a0c] px-6 py-8 text-zinc-100 md:px-12">
      <div aria-hidden className="pointer-events-none absolute inset-0 grid grid-cols-12 px-6 md:px-12">{Array.from({ length: 12 }, (_, i) => <div key={i} data-blueprint-col="" className="border-r border-white/[0.04] first:border-l" />)}</div>
      <div aria-hidden className="pointer-events-none absolute inset-x-0 top-1/2 flex -translate-y-1/2 items-center justify-center border-y border-white/[0.05] py-10 font-serif text-[clamp(6rem,18vw,16rem)] leading-none tracking-tight text-white/[0.04] select-none">CINEMATCH</div>
      <header className="portal-meta portal-exit relative z-10 flex items-center justify-between border-b border-white/10 pb-4 font-mono text-[11px] tracking-[0.22em] text-zinc-400 uppercase">
        <span>CINEMATCH · SHEET 01 · SCALE 1:1</span>
        <div className="flex items-center gap-4">
          <span className="hidden sm:inline">4,803 FILMS · HYBRID TF-IDF</span>
          <Button variant="ghost" size="sm" disabled={reduced} aria-pressed={motionOff} onClick={() => setPaused((p) => !p)} className="h-7 gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 font-mono text-[10px] tracking-[0.18em] text-zinc-300 hover:bg-white/10 hover:text-white">{motionOff ? <Play className="size-3" /> : <Pause className="size-3" />}{motionOff ? "RESUME" : "PAUSE MOTION"}</Button>
        </div>
      </header>
      <div ref={parallaxRef} aria-hidden className="pointer-events-none absolute inset-0 z-[1] will-change-transform">
        {stills.length === 0
          ? STILL_SLOTS.map((slot, i) => (
              <div key={i} className={`portal-still portal-exit absolute w-36 rounded-sm border border-white/10 bg-zinc-900 p-2 ${motionOff ? "" : "animate-pulse "}${slot}`}>
                <div className="mb-2 aspect-[2/3] w-full rounded-[2px] bg-zinc-800/70" />
                <div className="mb-1 h-2.5 w-3/4 rounded bg-zinc-800/70" />
                <div className="h-2 w-1/3 rounded bg-zinc-800/50" />
              </div>
            ))
          : stills.slice(0, 4).map((still, i) => (
              <div key={`${still.title}-${i}`} className={`portal-still portal-exit absolute w-36 rounded-sm border border-white/15 bg-zinc-950/90 p-2 ${STILL_SLOTS[i]}`}>
                <div className="mb-2 aspect-[2/3] w-full overflow-hidden rounded-[2px] bg-gradient-to-b from-zinc-800/80 to-zinc-950">{still.posterUrl ? <img src={still.posterUrl} alt={still.title} className="h-full w-full object-cover opacity-80" /> : <div className="flex h-full items-end p-2 font-mono text-[9px] tracking-widest text-zinc-500">PLATE 0{i + 1}</div>}</div>
                <p className="truncate font-mono text-[10px] tracking-[0.16em] text-zinc-300">{still.title}</p>
                <p className="font-mono text-[9px] tracking-[0.16em] text-zinc-500">{still.year ?? "ARCHIVE"}</p>
              </div>
            ))}
      </div>
      <div className="relative z-10 mx-auto flex max-w-3xl flex-col items-center text-center">
        <p className="portal-meta portal-exit mb-5 font-mono text-xs tracking-[0.28em] text-zinc-400 uppercase">EDITORIAL RECOMMENDATION ARCHIVE</p>
        <h1 className="font-serif text-5xl leading-[0.95] tracking-[-0.02em] text-zinc-100 sm:text-7xl md:text-8xl"><span className="portal-line portal-exit block">Cinema, indexed</span><span className="portal-line portal-exit block italic text-zinc-300">by craft &amp; lineage.</span></h1>
        <p className="portal-meta portal-exit mt-6 max-w-md text-sm leading-relaxed text-zinc-400 md:text-base">Explore 4,803 curated films by director, theme, and weighted quality resonance.</p>
        <div className="portal-cta portal-exit mt-10"><Glass optics={PORTAL_OPTICS} style={{ display: "inline-flex" }} className="rounded-full bg-white/[0.06]"><Button type="button" onClick={handleEnter} className="h-auto rounded-full border border-white/20 bg-transparent px-8 py-4 text-sm font-medium tracking-wide text-zinc-50 hover:bg-white/[0.08]">Enter Experience <ArrowUpRight className="ml-1.5 size-4" /></Button></Glass></div>
      </div>
      <footer className="portal-meta portal-exit relative z-10 flex flex-wrap items-center justify-between gap-3 border-t border-white/10 pt-4 font-mono text-[10px] tracking-[0.22em] text-zinc-500 uppercase">
        <span>FIG. 01 — OPTICS 0.35 / FROST 3</span>
        <span role="status" className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 text-zinc-300">
          {backendStatus === "waking" && <><span className={`size-1.5 rounded-full bg-amber-400${motionOff ? "" : " animate-pulse"}`} />WAKING ML ENGINE...</>}
          {backendStatus === "ready" && <><span className="size-1.5 rounded-full bg-emerald-400" />ENGINE READY</>}
          {backendStatus === "error" && <><span className="size-1.5 rounded-full bg-red-400" />ENGINE OFFLINE{onRetry && <button type="button" onClick={onRetry} className="ml-1 cursor-pointer text-zinc-100 underline decoration-white/40 hover:text-white">RETRY</button>}</>}
        </span>
        <span>TMDB 5000 CORPUS</span>
      </footer>
    </section>
  );
}
