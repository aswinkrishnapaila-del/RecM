import { animate, createScope, createTimeline, stagger, type Scope } from "animejs";
import { Glass } from "@samasante/liquid-glass";
import { ArrowUpRight, Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { computeParallax, type PortalStill } from "@/lib/portal";

const PORTAL_OPTICS = { strength: 0.35, depth: 0.6, curvature: 0.45, dispersion: 0.25, bend: 0.4, sheen: 0.6, frost: 3 } as const;
const DEFAULT_STILLS: PortalStill[] = [{ title: "INCEPTION", year: 2010 }, { title: "THE DARK KNIGHT", year: 2008 }, { title: "INTERSTELLAR", year: 2014 }, { title: "MEMENTO", year: 2000 }];
const STILL_SLOTS = [
  { cls: "top-[12%] left-[5%] -rotate-3 hidden md:block", depth: 18 }, { cls: "top-[14%] right-[6%] rotate-3 hidden md:block", depth: -14 },
  { cls: "bottom-[13%] left-[8%] rotate-2 hidden lg:block", depth: -16 }, { cls: "bottom-[11%] right-[7%] -rotate-2 hidden lg:block", depth: 20 },
];
const isReduced = () => typeof window !== "undefined" && Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
const resetOffsets = (el: HTMLElement | null) => { el?.style.setProperty("--px", "0"); el?.style.setProperty("--py", "0"); };

export function EntryPortal({ onEnter, stills = DEFAULT_STILLS }: { onEnter: () => void; stills?: PortalStill[] }) {
  const rootRef = useRef<HTMLElement>(null);
  const scopeRef = useRef<Scope | null>(null);
  const leavingRef = useRef(false);
  const [reduced, setReduced] = useState(isReduced);
  const [paused, setPaused] = useState(false);
  const motionOff = paused || reduced;
  const onEnterRef = useRef(onEnter);
  const motionOffRef = useRef(motionOff);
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
    if (motionOff) return resetOffsets(rootRef.current);
    const floatScope = createScope({ root: rootRef }).add(() => {
      animate(".portal-float", { y: [-5, 5], duration: 3200, delay: stagger(400), alternate: true, loop: true, ease: "inOutSine" });
    });
    return () => floatScope.revert();
  }, [motionOff]);

  const handleEnter = () => {
    if (leavingRef.current) return;
    leavingRef.current = true;
    const exit = scopeRef.current?.methods.exit as (() => void) | undefined;
    if (exit) exit(); else onEnterRef.current();
  };

  return (
    <section
      ref={rootRef}
      onPointerLeave={() => resetOffsets(rootRef.current)}
      onPointerMove={(e) => { if (motionOff) return; const r = e.currentTarget.getBoundingClientRect(); const { px, py } = computeParallax(e.clientX - r.left, e.clientY - r.top, r.width, r.height); e.currentTarget.style.setProperty("--px", String(px)); e.currentTarget.style.setProperty("--py", String(py)); }}
      className="relative flex min-h-screen flex-col justify-between overflow-hidden bg-[#0a0a0c] px-6 py-8 text-zinc-100 md:px-12"
    >
      <div aria-hidden className="pointer-events-none absolute inset-0 grid grid-cols-12 px-6 md:px-12">
        {Array.from({ length: 12 }, (_, i) => <div key={i} data-blueprint-col="" className="border-r border-white/[0.04] first:border-l" />)}
      </div>
      <div aria-hidden className="pointer-events-none absolute inset-x-0 top-1/2 flex -translate-y-1/2 items-center justify-center border-y border-white/[0.05] py-10 font-serif text-[clamp(6rem,18vw,16rem)] leading-none tracking-tight text-white/[0.04] select-none">CINEMATCH</div>
      <header className="portal-meta portal-exit relative z-10 flex items-center justify-between border-b border-white/10 pb-4 font-mono text-[11px] tracking-[0.22em] text-zinc-400 uppercase">
        <span>CINEMATCH · SHEET 01 · SCALE 1:1</span>
        <div className="flex items-center gap-4">
          <span className="hidden sm:inline">4,803 FILMS · HYBRID TF-IDF</span>
          <Button variant="ghost" size="sm" disabled={reduced} aria-pressed={motionOff} onClick={() => setPaused((p) => !p)} className="h-7 gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 font-mono text-[10px] tracking-[0.18em] text-zinc-300 hover:bg-white/10 hover:text-white">
            {motionOff ? <Play className="size-3" /> : <Pause className="size-3" />}{motionOff ? "RESUME" : "PAUSE MOTION"}
          </Button>
        </div>
      </header>
      {stills.slice(0, 4).map((still, i) => (
        <div key={`${still.title}-${i}`} className={`pointer-events-none absolute z-[1] transition-transform duration-300 ease-out ${STILL_SLOTS[i].cls}`} style={{ transform: `translate3d(calc(var(--px, 0) * ${STILL_SLOTS[i].depth}px), calc(var(--py, 0) * ${STILL_SLOTS[i].depth}px), 0)` }}>
          <div className="portal-float"><div className="portal-still portal-exit w-36 rounded-sm border border-white/10 bg-zinc-950/80 p-2 shadow-2xl">
            <div className="mb-2 aspect-[2/3] w-full overflow-hidden rounded-[2px] bg-gradient-to-b from-zinc-800/80 to-zinc-950">
              {still.posterUrl ? <img src={still.posterUrl} alt={still.title} className="h-full w-full object-cover opacity-80" /> : <div className="flex h-full items-end p-2 font-mono text-[9px] tracking-widest text-zinc-500">PLATE 0{i + 1}</div>}
            </div>
            <p className="truncate font-mono text-[10px] tracking-[0.16em] text-zinc-300">{still.title}</p>
            <p className="font-mono text-[9px] tracking-[0.16em] text-zinc-500">{still.year ?? "ARCHIVE"}</p>
          </div></div>
        </div>
      ))}
      <div className="relative z-10 mx-auto flex max-w-3xl flex-col items-center text-center">
        <p className="portal-meta portal-exit mb-5 font-mono text-xs tracking-[0.28em] text-zinc-400 uppercase">EDITORIAL RECOMMENDATION ARCHIVE</p>
        <h1 className="font-serif text-5xl leading-[0.95] tracking-[-0.02em] text-zinc-100 sm:text-7xl md:text-8xl"><span className="portal-line portal-exit block">Cinema, indexed</span><span className="portal-line portal-exit block italic text-zinc-300">by craft &amp; lineage.</span></h1>
        <p className="portal-meta portal-exit mt-6 max-w-md text-sm leading-relaxed text-zinc-400 md:text-base">Explore 4,803 curated films by director, theme, and weighted quality resonance.</p>
        <div className="portal-cta portal-exit mt-10"><Glass optics={PORTAL_OPTICS} style={{ display: "inline-flex" }} className="rounded-full bg-white/[0.06]"><Button type="button" onClick={handleEnter} className="h-auto rounded-full border border-white/20 bg-transparent px-8 py-4 text-sm font-medium tracking-wide text-zinc-50 hover:bg-white/[0.08]">Enter Studio <ArrowUpRight className="ml-1.5 size-4" /></Button></Glass></div>
      </div>
      <footer className="portal-meta portal-exit relative z-10 flex items-center justify-between border-t border-white/10 pt-4 font-mono text-[10px] tracking-[0.22em] text-zinc-500 uppercase"><span>FIG. 01 — OPTICS 0.35 / FROST 3</span><span>TMDB 5000 CORPUS</span></footer>
    </section>
  );
}
