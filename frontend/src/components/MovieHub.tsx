import { animate, createScope, stagger } from "animejs";
import { Bookmark, Film, Play, Search, Sparkles, Star } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { MovieCarousel } from "@/components/MovieCarousel";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Slider } from "@/components/ui/slider";
import { fetchMovies, fetchRecommendations, fetchTrailerKey, type CarouselMovie, type Movie, type Recommendation } from "@/lib/api";
import { computeCoverflowSlot } from "@/lib/coverflow";
import { readWatchlist, toggleWatchlistItem } from "@/lib/watchlist";

const GENRES = ["Sci-Fi", "Thriller", "Animation", "Drama", "Action", "Crime"] as const;
const SKELETON_OFFSETS = [-2, -1, 0, 1, 2] as const;

function CarouselSkeleton() {
  return (
    <div role="status" aria-label="Loading recommendations" className="relative flex h-[460px] w-full items-center justify-center overflow-hidden" style={{ perspective: "1100px" }}>
      <div className="relative flex h-full w-full items-center justify-center" style={{ transformStyle: "preserve-3d" }}>
        {SKELETON_OFFSETS.map((offset) => {
          const slot = computeCoverflowSlot(offset);
          return (
            <div key={offset} style={{ zIndex: slot.zIndex, opacity: slot.opacity, transform: `translateX(${slot.x}px) scale(${slot.scale}) rotateY(${slot.rotateY}deg)` }} className="absolute w-56 animate-pulse rounded-xl border border-white/15 bg-zinc-900">
              <div className="aspect-[2/3] w-full rounded-t-xl bg-zinc-800/70" />
              <div className="space-y-2 p-3"><div className="h-4 w-3/4 rounded bg-zinc-800/80" /><div className="h-3 w-1/2 rounded bg-zinc-800/60" /></div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function MovieHub({ initialMovies = [] }: { initialMovies?: Movie[] }) {
  const hubRef = useRef<HTMLElement>(null);
  const searchBoxRef = useRef<HTMLDivElement>(null);
  const [initialSeed] = useState(() => initialMovies[0]?.title ?? "Inception");
  const [customSeed, setCustomSeed] = useState<string | null>(null);
  const [sliderValue, setSliderValue] = useState(0.25);
  const [qualityWeight, setQualityWeight] = useState(0.25);
  const [query, setQuery] = useState("");
  const [catalogFallback, setCatalogFallback] = useState<Movie[]>([]);
  const [remoteSearch, setRemoteSearch] = useState<{ query: string; results: Movie[]; error: string | null }>({ query: "", results: [], error: null });
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [selected, setSelected] = useState<Movie | null>(() => initialMovies[0] ?? null);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [detailMovie, setDetailMovie] = useState<CarouselMovie | null>(null);
  const [loadedKey, setLoadedKey] = useState("");
  const [errorState, setErrorState] = useState<{ key: string; message: string } | null>(null);
  const [retryTick, setRetryTick] = useState(0);
  const [activeGenre, setActiveGenre] = useState<string | null>(null);
  const [genreFeed, setGenreFeed] = useState<{ key: string; items: Movie[]; error: string | null }>({ key: "", items: [], error: null });
  const [watchlist, setWatchlist] = useState<Movie[]>(() => readWatchlist());
  const [watchlistOpen, setWatchlistOpen] = useState(false);
  const [trailer, setTrailer] = useState<{ id: number; key: string | null; play?: boolean } | null>(null);

  const seedTitle = customSeed ?? initialSeed;
  const emptyCatalog = initialMovies.length > 0 ? initialMovies : catalogFallback;
  const trimmedQuery = query.trim();
  const searchResults = !trimmedQuery ? emptyCatalog : remoteSearch.query === trimmedQuery ? remoteSearch.results : [];
  const searchError = trimmedQuery && remoteSearch.query === trimmedQuery ? remoteSearch.error : null;
  const searchSettled = !trimmedQuery || remoteSearch.query === trimmedQuery;
  const reqKey = `${seedTitle}::${qualityWeight}::${retryTick}`;
  const genreKey = activeGenre ? `${activeGenre}::${retryTick}` : "";
  const genreSettled = activeGenre !== null && genreFeed.key === genreKey;
  const carouselItems: CarouselMovie[] = activeGenre ? (genreSettled ? genreFeed.items : []) : recommendations;
  const error = activeGenre ? (genreSettled ? genreFeed.error : null) : (errorState?.key === reqKey ? errorState.message : null);
  const loading = activeGenre ? (!genreSettled && error === null) : (loadedKey !== reqKey && error === null);
  const [slowWakeKey, setSlowWakeKey] = useState("");
  const activeLoadKey = loading ? (activeGenre ? `g:${genreKey}` : `r:${reqKey}`) : "";
  const slowWake = Boolean(activeLoadKey) && slowWakeKey === activeLoadKey;
  const watchlistIds = new Set(watchlist.map((m) => m.id));
  const detailId = detailMovie?.id ?? null;

  useEffect(() => {
    if (!activeLoadKey) return;
    const timer = setTimeout(() => setSlowWakeKey(activeLoadKey), 3000);
    return () => clearTimeout(timer);
  }, [activeLoadKey]);

  useEffect(() => {
    if (!hubRef.current || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const scope = createScope({ root: hubRef }).add(() => {
      animate(".hub-enter", { opacity: [0, 1], y: [18, 0], duration: 680, delay: stagger(65), ease: "outExpo" });
    });
    return () => scope.revert();
  }, []);

  useEffect(() => {
    const onPointerDown = (e: PointerEvent) => {
      if (searchBoxRef.current && !searchBoxRef.current.contains(e.target as Node)) setDropdownOpen(false);
    };
    window.addEventListener("pointerdown", onPointerDown);
    return () => window.removeEventListener("pointerdown", onPointerDown);
  }, []);

  useEffect(() => {
    if (!dropdownOpen || initialMovies.length > 0 || catalogFallback.length > 0) return;
    const ctrl = new AbortController();
    fetchMovies("", "", ctrl.signal).then((rows) => { if (!ctrl.signal.aborted) setCatalogFallback(rows); }).catch(() => {});
    return () => ctrl.abort();
  }, [dropdownOpen, initialMovies.length, catalogFallback.length]);

  useEffect(() => {
    if (!trimmedQuery) return;
    const ctrl = new AbortController();
    const timer = setTimeout(() => {
      fetchMovies(trimmedQuery, "", ctrl.signal)
        .then((results) => { if (!ctrl.signal.aborted) setRemoteSearch({ query: trimmedQuery, results, error: null }); })
        .catch((err) => {
          if (ctrl.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
          setRemoteSearch({ query: trimmedQuery, results: [], error: err instanceof Error ? err.message : "Search failed" });
        });
    }, 220);
    return () => { clearTimeout(timer); ctrl.abort(); };
  }, [trimmedQuery]);

  useEffect(() => {
    if (!activeGenre) return;
    const ctrl = new AbortController();
    fetchMovies("", activeGenre, ctrl.signal)
      .then((items) => {
        if (!ctrl.signal.aborted) {
          setGenreFeed({ key: genreKey, items, error: null });
          setActiveIndex(0);
        }
      })
      .catch((err) => {
        if (ctrl.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
        setGenreFeed({ key: genreKey, items: [], error: err instanceof Error ? err.message : "Genre lookup failed" });
      });
    return () => ctrl.abort();
  }, [activeGenre, genreKey]);

  useEffect(() => {
    if (activeGenre) return;
    const ctrl = new AbortController();
    fetchRecommendations(seedTitle, qualityWeight, 10, ctrl.signal)
      .then((res) => {
        if (ctrl.signal.aborted) return;
        setSelected(res.selected);
        setRecommendations(res.recommendations);
        setActiveIndex((prev) => Math.min(prev, Math.max(0, res.recommendations.length - 1)));
        setErrorState(null);
        setLoadedKey(reqKey);
      })
      .catch((err) => {
        if (ctrl.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
        setErrorState({ key: reqKey, message: err instanceof Error ? err.message : "Failed to load recommendations" });
      });
    return () => ctrl.abort();
  }, [seedTitle, qualityWeight, reqKey, activeGenre]);

  useEffect(() => {
    if (detailId === null) return;
    const ctrl = new AbortController();
    fetchTrailerKey(detailId, ctrl.signal).then((key) => { if (!ctrl.signal.aborted) setTrailer({ id: detailId, key }); }).catch((e) => { if (!ctrl.signal.aborted && !(e instanceof DOMException && e.name === "AbortError")) setTrailer({ id: detailId, key: null }); });
    return () => ctrl.abort();
  }, [detailId]);

  const [searchCursor, setSearchCursor] = useState(-1);
  const optionRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const safeSearchIdx = searchResults.length === 0 ? -1 : searchCursor >= searchResults.length ? 0 : searchCursor;
  const showDropdown = dropdownOpen && Boolean(searchResults.length > 0 || searchError || (trimmedQuery && searchSettled));

  const chooseSeed = (movie: Movie) => {
    if (movie.title !== seedTitle) {
      setCustomSeed(movie.title);
      setRecommendations([]);
    } else if (error !== null) {
      setRetryTick((t) => t + 1);
    }
    setActiveGenre(null);
    setSelected(movie);
    setActiveIndex(0);
    setQuery("");
    setSearchCursor(-1);
    setDropdownOpen(false);
    setDetailMovie(null);
    setTrailer(null);
    setWatchlistOpen(false);
  };

  const toggleWatchlist = (movie: Movie) => {
    setWatchlist(toggleWatchlistItem(watchlist, movie));
  };

  const activeRec = carouselItems[activeIndex] ?? null;

  return (
    <main ref={hubRef} className="min-h-screen bg-[#0a0a0c] px-6 py-8 text-zinc-100 md:px-12">
      <div className="mx-auto max-w-6xl space-y-8">
        <header className="hub-enter relative z-40 flex flex-wrap items-center gap-3 border-b border-white/10 pb-6">
          <div className="mr-auto">
            <p className="font-mono text-[11px] tracking-[0.22em] text-zinc-400 uppercase">CINEMATCH · STUDIO WORKSPACE</p>
            <h1 className="mt-1 font-serif text-3xl tracking-tight text-zinc-50 md:text-4xl">Hybrid Resonance Deck</h1>
          </div>
          <div
            ref={searchBoxRef}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setDropdownOpen(true);
                if (searchResults.length > 0) {
                  const next = safeSearchIdx < searchResults.length - 1 ? safeSearchIdx + 1 : 0;
                  setSearchCursor(next);
                  optionRefs.current[next]?.scrollIntoView({ block: "nearest" });
                }
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setDropdownOpen(true);
                if (searchResults.length > 0) {
                  const next = safeSearchIdx > 0 ? safeSearchIdx - 1 : searchResults.length - 1;
                  setSearchCursor(next);
                  optionRefs.current[next]?.scrollIntoView({ block: "nearest" });
                }
              } else if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement) && showDropdown && searchResults.length > 0) {
                e.preventDefault();
                chooseSeed(searchResults[safeSearchIdx >= 0 ? safeSearchIdx : 0]);
              } else if (e.key === "Escape") {
                setDropdownOpen(false);
                setSearchCursor(-1);
              }
            }}
            onBlur={(e) => {
              if (e.relatedTarget instanceof Node && !searchBoxRef.current?.contains(e.relatedTarget)) {
                setDropdownOpen(false);
              }
            }}
            className="relative w-full md:w-80"
          >
            <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-zinc-400" />
            <Input
              value={query}
              role="combobox"
              aria-autocomplete="list"
              aria-expanded={showDropdown}
              aria-controls="movie-search-listbox"
              aria-activedescendant={showDropdown && safeSearchIdx >= 0 ? `movie-search-option-${searchResults[safeSearchIdx].id}` : undefined}
              placeholder="Search 4,803 films..."
              aria-label="Search 4,803 films"
              onFocus={() => { setDropdownOpen(true); setSearchCursor(-1); }}
              onChange={(e) => { setQuery(e.target.value); setSearchCursor(-1); setDropdownOpen(true); }}
              className="h-9 border-white/15 bg-white/[0.04] pl-9 text-sm text-zinc-100 placeholder:text-zinc-500"
            />
            {showDropdown && (
              <div
                id="movie-search-listbox"
                role="listbox"
                style={{ colorScheme: "dark" }}
                className="absolute z-50 mt-2 max-h-72 w-full overflow-y-auto rounded-xl border border-white/15 bg-zinc-950 p-1 shadow-2xl"
              >
                {searchError ? (
                  <p className="px-3 py-2 text-xs text-red-300">{searchError}</p>
                ) : searchResults.length === 0 ? (
                  <p className="px-3 py-2 text-xs text-zinc-400">No matching films.</p>
                ) : (
                  searchResults.map((m, idx) => (
                    <button
                      key={m.id}
                      id={`movie-search-option-${m.id}`}
                      ref={(el) => { optionRefs.current[idx] = el; }}
                      role="option"
                      tabIndex={-1}
                      type="button"
                      aria-selected={idx === safeSearchIdx}
                      onMouseDown={(e) => e.preventDefault()}
                      onMouseEnter={() => setSearchCursor(idx)}
                      onClick={() => chooseSeed(m)}
                      className={`flex w-full cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition-colors ${
                        idx === safeSearchIdx ? "bg-white/15 text-white" : "text-zinc-200 hover:bg-white/10"
                      }`}
                    >
                      <span className="truncate font-medium">{m.title}</span>
                      <span className="ml-2 shrink-0 font-mono text-[11px] text-zinc-400">{m.release_year ?? "N/A"}</span>
                    </button>
                  ))
                )}
              </div>
            )}
          </div>
          <Button type="button" variant="outline" size="sm" onClick={() => setWatchlistOpen(true)} className="h-9 shrink-0 gap-1.5 border-white/15 bg-white/[0.04] text-zinc-100 hover:bg-white/10">
            <Bookmark className="size-3.5" /> Watchlist ({watchlist.length})
          </Button>
        </header>

        <div className="hub-enter flex flex-wrap items-center gap-2">
          <span className="font-mono text-[10px] tracking-[0.18em] text-zinc-500 uppercase">Explore Genre</span>
          {GENRES.map((g) => (
            <Button
              key={g}
              type="button"
              size="sm"
              variant={activeGenre === g ? "default" : "outline"}
              aria-pressed={activeGenre === g}
              onClick={() => {
                setActiveGenre((p) => (p === g ? null : g));
                setRetryTick((t) => t + 1);
                setActiveIndex(0);
              }}
              className={`h-7 rounded-full px-3 text-xs ${activeGenre === g ? "bg-zinc-100 text-zinc-950" : "border-white/15 bg-transparent text-zinc-300 hover:bg-white/10"}`}
            >
              {g}
            </Button>
          ))}
        </div>

        <section className="hub-enter grid gap-6 rounded-2xl border border-white/10 bg-white/[0.02] p-5 md:grid-cols-[1fr_280px] md:items-center">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] tracking-[0.18em] text-zinc-400 uppercase">
              <Film className="size-3.5" /> SEED FILM · {selected?.release_year ?? "N/A"} · {selected?.director || "Unknown"}
            </div>
            <h2 className="font-serif text-3xl text-zinc-50">{selected?.title ?? seedTitle}</h2>
            <div className="flex flex-wrap gap-1.5">
              {(selected?.genres ?? []).map((g) => <Badge key={g} variant="outline" className="border-white/15 text-zinc-300">{g}</Badge>)}
            </div>
          </div>
          <div className="space-y-2.5 rounded-xl border border-white/10 bg-black/30 p-4">
            <div className="flex items-center justify-between font-mono text-[11px] tracking-[0.14em] text-zinc-300 uppercase">
              <span>Quality Weight</span><span>{sliderValue.toFixed(2)}</span>
            </div>
            <Slider min={0} max={0.5} step={0.05} value={sliderValue} aria-label="Quality Weight" onValueChange={(v) => setSliderValue(Array.isArray(v) ? v[0] : v)} onValueCommitted={(v) => setQualityWeight(Array.isArray(v) ? v[0] : v)} />
            <p className="font-mono text-[10px] text-zinc-500">0.00 pure content · 0.50 balanced quality</p>
          </div>
        </section>

        {error && (
          <div className="flex items-center justify-between rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-200">
            <span>{error}</span>
            <Button type="button" size="sm" variant="outline" onClick={() => setRetryTick((t) => t + 1)} className="border-red-400/30 bg-transparent text-red-100 hover:bg-red-500/20">Retry</Button>
          </div>
        )}

        <section className="hub-enter space-y-5">
          {slowWake && <p role="status" className="text-center font-mono text-xs tracking-[0.12em] text-amber-300/90">Waking Render free-tier server... first cold start takes ~25s</p>}
          {loading ? <CarouselSkeleton /> : <MovieCarousel items={carouselItems} activeIndex={activeIndex} loading={loading} watchlistIds={watchlistIds} onSelectIndex={setActiveIndex} onInspect={setDetailMovie} onToggleWatchlist={toggleWatchlist} />}
          {activeRec && (
            <div className="flex flex-col justify-between gap-4 rounded-2xl border border-white/10 bg-white/[0.02] p-5 md:flex-row md:items-center">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="bg-zinc-100 font-mono text-[10px] text-zinc-950">{typeof activeRec.hybrid_score === "number" && Number.isFinite(activeRec.hybrid_score) ? `${Math.round(activeRec.hybrid_score * 100)}% MATCH` : `★ ${activeRec.vote_average.toFixed(1)}`}</Badge>
                  {(activeRec.shared_genres ?? activeRec.genres).map((g) => <Badge key={g} variant="secondary" className="bg-white/10 text-zinc-200">{g}</Badge>)}
                  {loading && <span className="font-mono text-[10px] text-zinc-500 uppercase">Updating…</span>}
                </div>
                <p className="max-w-3xl text-sm leading-relaxed text-zinc-300">{activeRec.overview || "No synopsis available."}</p>
              </div>
              <Button type="button" onClick={() => setDetailMovie(activeRec)} className="shrink-0 gap-1.5 rounded-full bg-zinc-100 px-5 text-zinc-950 hover:bg-white">
                <Sparkles className="size-4" /> Inspect Film
              </Button>
            </div>
          )}
        </section>
      </div>

      <Dialog open={Boolean(detailMovie)} onOpenChange={(open) => { if (!open) { setDetailMovie(null); setTrailer(null); } }}>
        <DialogContent className="max-h-[90vh] overflow-y-auto border border-white/15 bg-zinc-950 text-zinc-100 sm:max-w-lg">
          {detailMovie && (
            <>
              <DialogHeader>
                <DialogTitle className="font-serif text-3xl text-zinc-50">{detailMovie.title}</DialogTitle>
                <DialogDescription className="flex flex-wrap items-center gap-3 font-mono text-xs text-zinc-400">
                  <span>{detailMovie.director || "Unknown Director"}</span>
                  <span>·</span><span>{detailMovie.release_year ?? "N/A"}</span>
                  <span>·</span><span className="inline-flex items-center gap-1"><Star className="size-3 fill-amber-400 text-amber-400" /> {detailMovie.vote_average.toFixed(1)} ({detailMovie.vote_count.toLocaleString()})</span>
                </DialogDescription>
              </DialogHeader>
              <div className="flex flex-wrap gap-1.5">
                {(detailMovie.shared_genres ?? detailMovie.genres).map((g) => <Badge key={g} className="bg-white/15 text-zinc-100">{g}</Badge>)}
                {typeof detailMovie.hybrid_score === "number" && Number.isFinite(detailMovie.hybrid_score) && <Badge variant="outline" className="border-white/20 font-mono text-zinc-300">{Math.round(detailMovie.hybrid_score * 100)}% MATCH</Badge>}
              </div>
              <p className="text-sm leading-relaxed text-zinc-300">{detailMovie.overview || "No synopsis available."}</p>
              {trailer?.id === detailMovie.id && (trailer.play && trailer.key
                ? <div className="aspect-video w-full overflow-hidden rounded-lg border border-white/10 bg-black"><iframe src={`https://www.youtube-nocookie.com/embed/${trailer.key}?autoplay=1&rel=0`} title={`${detailMovie.title} trailer`} allow="autoplay; encrypted-media; picture-in-picture" allowFullScreen className="h-full w-full" /></div>
                : trailer.key
                  ? <Button type="button" variant="outline" size="sm" onClick={() => setTrailer({ id: detailMovie.id, key: trailer.key, play: true })} className="w-fit gap-1.5 rounded-full border-white/20 bg-transparent text-zinc-100 hover:bg-white/10"><Play className="size-3.5" /> Watch Trailer</Button>
                  : <a href={`https://www.youtube.com/results?search_query=${encodeURIComponent(`${detailMovie.title} ${detailMovie.release_year ?? ""} trailer`.trim())}`} target="_blank" rel="noopener noreferrer" className={buttonVariants({ variant: "outline", size: "sm", className: "w-fit gap-1.5 rounded-full border-white/20 bg-transparent text-zinc-100 hover:bg-white/10" })}><Play className="size-3.5" /> Search Trailer on YouTube</a>)}
              <DialogFooter className="gap-2 border-white/10 bg-zinc-900/60">
                <Button type="button" variant="outline" onClick={() => toggleWatchlist(detailMovie)} className="rounded-full border-white/20 bg-transparent text-zinc-100 hover:bg-white/10">
                  {watchlistIds.has(detailMovie.id) ? "Remove from Watchlist" : "Save to Watchlist"}
                </Button>
                <Button type="button" onClick={() => chooseSeed(detailMovie)} className="rounded-full bg-zinc-100 text-zinc-950 hover:bg-white">
                  Use as Seed Movie
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>

      <Dialog open={watchlistOpen} onOpenChange={setWatchlistOpen}>
        <DialogContent className="border border-white/15 bg-zinc-950 text-zinc-100 sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-serif text-2xl text-zinc-50">Watchlist ({watchlist.length}/20)</DialogTitle>
            <DialogDescription className="text-xs text-zinc-400">Saved locally in your browser.</DialogDescription>
          </DialogHeader>
          <div className="max-h-72 space-y-2 overflow-y-auto">
            {watchlist.length === 0 ? (
              <p className="text-sm text-zinc-400">No films saved yet.</p>
            ) : (
              watchlist.map((m) => (
                <div key={m.id} className="flex items-center justify-between gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-sm">
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-zinc-100">{m.title}</p>
                    <p className="font-mono text-[11px] text-zinc-400">{m.release_year ?? "N/A"} · ★ {m.vote_average.toFixed(1)}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5">
                    <Button type="button" size="sm" variant="secondary" aria-label={`Find movies similar to ${m.title}`} onClick={() => chooseSeed(m)} className="h-7 bg-zinc-100 px-2.5 text-xs text-zinc-950 hover:bg-white">Similar</Button>
                    <Button type="button" size="sm" variant="ghost" aria-label={`Remove ${m.title} from watchlist`} onClick={() => toggleWatchlist(m)} className="h-7 px-2 text-xs text-zinc-400 hover:text-zinc-100">Remove</Button>
                  </div>
                </div>
              ))
            )}
          </div>
        </DialogContent>
      </Dialog>
    </main>
  );
}
