import { animate, createScope } from "animejs";
import { Glass } from "@samasante/liquid-glass";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import type { Recommendation } from "@/lib/api";
import { computeCoverflowSlot } from "@/lib/coverflow";

const DECK_OPTICS = { strength: 0.35, depth: 0.6, curvature: 0.45, dispersion: 0.25, bend: 0.4, sheen: 0.6, frost: 3 } as const;

interface MovieCarouselProps {
  items: Recommendation[];
  activeIndex: number;
  onSelectIndex: (index: number) => void;
  onInspect: (movie: Recommendation) => void;
}

export function MovieCarousel({ items, activeIndex, onSelectIndex, onInspect }: MovieCarouselProps) {
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!items.length || !rootRef.current) return;
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const scope = createScope({ root: rootRef }).add(() => {
      rootRef.current?.querySelectorAll<HTMLElement>("[data-card-index]").forEach((el) => {
        const idx = Number(el.dataset.cardIndex);
        const slot = computeCoverflowSlot(idx - activeIndex);
        if (reduced) {
          el.style.transform = `translateX(${slot.x}px) scale(${slot.scale}) rotateY(${slot.rotateY}deg)`;
          el.style.opacity = String(slot.opacity);
        } else {
          animate(el, { x: slot.x, scale: slot.scale, rotateY: slot.rotateY, opacity: slot.opacity, duration: 460, ease: "outExpo" });
        }
      });
    });
    return () => scope.revert();
  }, [activeIndex, items.length]);

  if (!items.length) {
    return (
      <div className="flex h-[380px] items-center justify-center rounded-xl border border-white/10 bg-white/[0.02] font-mono text-xs tracking-[0.2em] text-zinc-500 uppercase">
        No recommendations loaded
      </div>
    );
  }

  return (
    <div
      ref={rootRef}
      role="region"
      aria-roledescription="carousel"
      aria-label="Recommended films"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft" && activeIndex > 0) { e.preventDefault(); onSelectIndex(activeIndex - 1); }
        if (e.key === "ArrowRight" && activeIndex < items.length - 1) { e.preventDefault(); onSelectIndex(activeIndex + 1); }
      }}
      className="relative flex h-[410px] w-full items-center justify-center overflow-hidden outline-none focus-visible:ring-1 focus-visible:ring-white/30"
      style={{ perspective: "1100px" }}
    >
      <div className="relative flex h-full w-full items-center justify-center" style={{ transformStyle: "preserve-3d" }}>
        {items.map((movie, idx) => {
          const isActive = idx === activeIndex;
          const slot = computeCoverflowSlot(idx - activeIndex);
          return (
            <button
              key={movie.id}
              type="button"
              data-card-index={idx}
              data-active={isActive}
              onClick={() => (isActive ? onInspect(movie) : onSelectIndex(idx))}
              style={{ zIndex: slot.zIndex, opacity: slot.opacity, transform: `translateX(${slot.x}px) scale(${slot.scale}) rotateY(${slot.rotateY}deg)` }}
              className="group absolute w-56 cursor-pointer rounded-xl border border-white/15 bg-zinc-900/90 text-left shadow-2xl transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/50"
            >
              <div className="relative aspect-[2/3] w-full overflow-hidden rounded-t-xl bg-zinc-950">
                <img src={movie.poster_url} alt={movie.title} className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" />
                {isActive && (
                  <div className="absolute top-3 right-3 z-10">
                    <Glass optics={DECK_OPTICS} style={{ display: "inline-flex" }} className="rounded-full bg-black/35">
                      <span className="px-2.5 py-1 font-mono text-[10px] font-medium tracking-[0.14em] text-zinc-50">
                        {Math.round(movie.hybrid_score * 100)}% MATCH
                      </span>
                    </Glass>
                  </div>
                )}
              </div>
              <div className="space-y-1 p-3">
                <p className="truncate font-serif text-lg leading-tight text-zinc-100">{movie.title}</p>
                <p className="truncate font-mono text-[10px] tracking-[0.15em] text-zinc-400 uppercase">
                  {movie.release_year ?? "N/A"} · ★ {movie.vote_average.toFixed(1)}
                </p>
              </div>
            </button>
          );
        })}
      </div>
      <div className="pointer-events-none absolute inset-x-4 top-1/2 z-30 flex -translate-y-1/2 justify-between md:inset-x-10">
        <Glass optics={DECK_OPTICS} style={{ display: "inline-flex" }} className="pointer-events-auto rounded-full bg-white/[0.08]">
          <Button type="button" variant="ghost" size="icon-lg" aria-label="Previous recommendation" disabled={activeIndex <= 0} onClick={() => onSelectIndex(activeIndex - 1)} className="size-11 rounded-full border border-white/20 bg-transparent text-zinc-100 hover:bg-white/15 disabled:opacity-35">
            <ChevronLeft className="size-5" />
          </Button>
        </Glass>
        <Glass optics={DECK_OPTICS} style={{ display: "inline-flex" }} className="pointer-events-auto rounded-full bg-white/[0.08]">
          <Button type="button" variant="ghost" size="icon-lg" aria-label="Next recommendation" disabled={activeIndex >= items.length - 1} onClick={() => onSelectIndex(activeIndex + 1)} className="size-11 rounded-full border border-white/20 bg-transparent text-zinc-100 hover:bg-white/15 disabled:opacity-35">
            <ChevronRight className="size-5" />
          </Button>
        </Glass>
      </div>
    </div>
  );
}
