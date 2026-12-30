import { animate, createScope, utils, type Scope } from "animejs";
import { Glass } from "@samasante/liquid-glass";
import { Bookmark, ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useLayoutEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import type { CarouselMovie, Movie } from "@/lib/api";
import { computeCoverflowSlot } from "@/lib/coverflow";

const DECK_OPTICS = { strength: 0.35, depth: 0.6, curvature: 0.45, dispersion: 0.25, bend: 0.4, sheen: 0.6, frost: 3 } as const;

interface MovieCarouselProps {
  items: CarouselMovie[];
  activeIndex: number;
  loading?: boolean;
  watchlistIds?: Set<number>;
  onSelectIndex: (index: number) => void;
  onInspect: (movie: CarouselMovie) => void;
  onToggleWatchlist?: (movie: Movie) => void;
}

export function MovieCarousel({ items, activeIndex, loading = false, watchlistIds, onSelectIndex, onInspect, onToggleWatchlist }: MovieCarouselProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const scopeRef = useRef<Scope | null>(null);

  useEffect(() => {
    const scope = createScope({ root: rootRef });
    scopeRef.current = scope;
    return () => { scope.revert(); scopeRef.current = null; };
  }, []);

  useLayoutEffect(() => {
    if (!items.length || !rootRef.current) return;
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const apply = () => {
      rootRef.current?.querySelectorAll<HTMLElement>("[data-card-index]").forEach((el) => {
        const slot = computeCoverflowSlot(Number(el.dataset.cardIndex) - activeIndex);
        if (!el.dataset.positioned || reduced) {
          utils.set(el, { x: slot.x, scale: slot.scale, rotateY: slot.rotateY, opacity: slot.opacity });
          el.dataset.positioned = "1";
        } else {
          animate(el, { x: slot.x, scale: slot.scale, rotateY: slot.rotateY, opacity: slot.opacity, duration: 460, ease: "outExpo" });
        }
      });
    };
    if (scopeRef.current) scopeRef.current.execute(apply); else apply();
  }, [activeIndex, items]);

  if (!items.length) {
    return (
      <div role="status" className="flex h-[380px] items-center justify-center rounded-xl border border-white/10 bg-white/[0.02] font-mono text-xs tracking-[0.2em] text-zinc-400 uppercase">
        {loading ? "Loading recommendations…" : "No recommendations loaded"}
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
        if (e.key === "ArrowLeft" && activeIndex > 0) {
          e.preventDefault();
          e.currentTarget.focus({ preventScroll: true });
          onSelectIndex(activeIndex - 1);
        } else if (e.key === "ArrowRight" && activeIndex < items.length - 1) {
          e.preventDefault();
          e.currentTarget.focus({ preventScroll: true });
          onSelectIndex(activeIndex + 1);
        }
      }}
      className="relative flex h-[410px] w-full items-center justify-center overflow-hidden outline-none focus-visible:ring-1 focus-visible:ring-white/30"
      style={{ perspective: "1100px" }}
    >
      <div className="relative flex h-full w-full items-center justify-center" style={{ transformStyle: "preserve-3d" }}>
        {items.map((movie, idx) => {
          const isActive = idx === activeIndex;
          const slot = computeCoverflowSlot(idx - activeIndex);
          const isHidden = slot.opacity === 0;
          return (
            <div
              key={movie.id}
              data-card-index={idx}
              data-active={isActive}
              aria-hidden={isHidden ? "true" : undefined}
              style={{ zIndex: slot.zIndex, pointerEvents: isHidden ? "none" : "auto" }}
              className="group absolute w-56 rounded-xl border border-white/15 bg-zinc-900/90 shadow-2xl"
            >
              <button
                type="button"
                tabIndex={isActive ? 0 : -1}
                disabled={isHidden}
                onClick={() => (isActive ? onInspect(movie) : onSelectIndex(idx))}
                className="block w-full cursor-pointer rounded-xl text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/50"
              >
                <div className="relative aspect-[2/3] w-full overflow-hidden rounded-t-xl bg-zinc-950">
                  <img src={movie.poster_url} alt={movie.title} className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" />
                </div>
                <div className="space-y-1 p-3">
                  <p className="truncate font-serif text-lg leading-tight text-zinc-100">{movie.title}</p>
                  <p className="truncate font-mono text-[10px] tracking-[0.15em] text-zinc-400 uppercase">{movie.release_year ?? "N/A"} · ★ {movie.vote_average.toFixed(1)}</p>
                </div>
              </button>
              {onToggleWatchlist && (
                <button
                  type="button"
                  tabIndex={isActive && !isHidden ? 0 : -1}
                  disabled={isHidden}
                  aria-label={watchlistIds?.has(movie.id) ? `Remove ${movie.title} from watchlist` : `Save ${movie.title} to watchlist`}
                  onClick={(e) => {
                    e.stopPropagation();
                    onToggleWatchlist(movie);
                  }}
                  className="absolute top-3 left-3 z-10 flex size-8 items-center justify-center rounded-full border border-white/20 bg-black/55 text-zinc-100 backdrop-blur-sm transition hover:bg-black/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/50"
                >
                  <Bookmark className={`size-3.5 ${watchlistIds?.has(movie.id) ? "fill-amber-400 text-amber-400" : "text-zinc-200"}`} />
                </button>
              )}
              {isActive && (
                <div className="pointer-events-none absolute top-3 right-3 z-10">
                  <Glass optics={DECK_OPTICS} style={{ display: "inline-flex" }} className="rounded-full bg-black/35">
                    <span className="px-2.5 py-1 font-mono text-[10px] font-medium tracking-[0.14em] text-zinc-50">
                      {typeof movie.hybrid_score === "number" ? `${Math.round(movie.hybrid_score * 100)}% MATCH` : `★ ${movie.vote_average.toFixed(1)}`}
                    </span>
                  </Glass>
                </div>
              )}
            </div>
          );
        })}
      </div>
      <div className="pointer-events-none absolute inset-x-4 top-1/2 z-30 flex -translate-y-1/2 justify-between md:inset-x-10">
        <Glass optics={DECK_OPTICS} style={{ display: "inline-flex" }} className={`pointer-events-auto rounded-full bg-white/[0.08] transition-opacity ${activeIndex <= 0 ? "opacity-45" : ""}`}>
          <Button type="button" variant="ghost" size="icon-lg" aria-label="Previous recommendation" disabled={activeIndex <= 0} onClick={() => onSelectIndex(activeIndex - 1)} className="size-11 rounded-full border border-white/20 bg-transparent text-zinc-100 hover:bg-white/15">
            <ChevronLeft className="size-5" />
          </Button>
        </Glass>
        <Glass optics={DECK_OPTICS} style={{ display: "inline-flex" }} className={`pointer-events-auto rounded-full bg-white/[0.08] transition-opacity ${activeIndex >= items.length - 1 ? "opacity-45" : ""}`}>
          <Button type="button" variant="ghost" size="icon-lg" aria-label="Next recommendation" disabled={activeIndex >= items.length - 1} onClick={() => onSelectIndex(activeIndex + 1)} className="size-11 rounded-full border border-white/20 bg-transparent text-zinc-100 hover:bg-white/15">
            <ChevronRight className="size-5" />
          </Button>
        </Glass>
      </div>
    </div>
  );
}
