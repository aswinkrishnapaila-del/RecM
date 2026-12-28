import { animate, createScope, stagger } from "animejs";
import { Film, Search, Sparkles, Star } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { MovieCarousel } from "@/components/MovieCarousel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Slider } from "@/components/ui/slider";
import { fetchMovies, fetchRecommendations, type Movie, type Recommendation } from "@/lib/api";

export function MovieHub({ initialMovies = [] }: { initialMovies?: Movie[] }) {
  const hubRef = useRef<HTMLElement>(null);
  const searchBoxRef = useRef<HTMLDivElement>(null);
  const [customSeed, setCustomSeed] = useState<string | null>(null);
  const [qualityWeight, setQualityWeight] = useState(0.25);
  const [query, setQuery] = useState("");
  const [remoteResults, setRemoteResults] = useState<Movie[]>([]);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [selected, setSelected] = useState<Movie | null>(initialMovies[0] ?? null);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [detailMovie, setDetailMovie] = useState<Recommendation | null>(null);
  const [loadedKey, setLoadedKey] = useState("");
  const [errorState, setErrorState] = useState<{ key: string; message: string } | null>(null);
  const [retryTick, setRetryTick] = useState(0);

  const seedTitle = customSeed ?? initialMovies[0]?.title ?? "Inception";
  const searchResults = query.trim() ? remoteResults : initialMovies;
  const reqKey = `${seedTitle}::${qualityWeight}::${retryTick}`;
  const error = errorState?.key === reqKey ? errorState.message : null;
  const loading = loadedKey !== reqKey && error === null;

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
    const trimmed = query.trim();
    if (!trimmed) return;
    const ctrl = new AbortController();
    const timer = setTimeout(() => {
      fetchMovies(trimmed, ctrl.signal).then(setRemoteResults).catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
      });
    }, 220);
    return () => { clearTimeout(timer); ctrl.abort(); };
  }, [query]);

  useEffect(() => {
    const ctrl = new AbortController();
    const timer = setTimeout(() => {
      fetchRecommendations(seedTitle, qualityWeight, 10, ctrl.signal)
        .then((res) => {
          setSelected(res.selected);
          setRecommendations(res.recommendations);
          setActiveIndex((prev) => Math.min(prev, Math.max(0, res.recommendations.length - 1)));
          setErrorState(null);
          setLoadedKey(reqKey);
        })
        .catch((err) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setErrorState({ key: reqKey, message: err instanceof Error ? err.message : "Failed to load recommendations" });
        });
    }, 120);
    return () => { clearTimeout(timer); ctrl.abort(); };
  }, [seedTitle, qualityWeight, reqKey]);

  const chooseSeed = (title: string) => {
    setCustomSeed(title);
    setActiveIndex(0);
    setDropdownOpen(false);
    setDetailMovie(null);
  };

  const activeRec = recommendations[activeIndex] ?? null;

  return (
    <main ref={hubRef} className="min-h-screen bg-[#0a0a0c] px-6 py-8 text-zinc-100 md:px-12">
      <div className="mx-auto max-w-6xl space-y-8">
        <header className="hub-enter flex flex-col gap-4 border-b border-white/10 pb-6 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="font-mono text-[11px] tracking-[0.22em] text-zinc-400 uppercase">CINEMATCH · STUDIO WORKSPACE</p>
            <h1 className="mt-1 font-serif text-3xl tracking-tight text-zinc-50 md:text-4xl">Hybrid Resonance Deck</h1>
          </div>
          <div ref={searchBoxRef} className="relative w-full md:w-80">
            <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-zinc-400" />
            <Input
              value={query}
              placeholder="Search 4,803 films..."
              aria-label="Search 4,803 films"
              onFocus={() => setDropdownOpen(true)}
              onKeyDown={(e) => { if (e.key === "Escape") setDropdownOpen(false); }}
              onChange={(e) => { setQuery(e.target.value); setDropdownOpen(true); }}
              className="h-9 border-white/15 bg-white/[0.04] pl-9 text-sm text-zinc-100 placeholder:text-zinc-500"
            />
            {dropdownOpen && searchResults.length > 0 && (
              <div className="absolute z-40 mt-2 max-h-72 w-full overflow-y-auto rounded-xl border border-white/15 bg-zinc-950/95 p-1 shadow-2xl backdrop-blur-md">
                {searchResults.map((m) => (
                  <button key={m.id} type="button" onClick={() => chooseSeed(m.title)} className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm text-zinc-200 hover:bg-white/10">
                    <span className="truncate font-medium">{m.title}</span>
                    <span className="ml-2 shrink-0 font-mono text-[11px] text-zinc-400">{m.release_year ?? "N/A"}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </header>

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
              <span>Quality Weight</span><span>{qualityWeight.toFixed(2)}</span>
            </div>
            <Slider min={0} max={0.5} step={0.05} value={qualityWeight} aria-label="Quality Weight" onValueChange={(v) => setQualityWeight(Array.isArray(v) ? v[0] : v)} />
            <p className="font-mono text-[10px] text-zinc-500">0.00 pure content · 0.50 balanced quality</p>
          </div>
        </section>

        {error && (
          <div className="flex items-center justify-between rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-200">
            <span>{error}</span>
            <Button size="sm" variant="outline" onClick={() => setRetryTick((t) => t + 1)} className="border-red-400/30 bg-transparent text-red-100 hover:bg-red-500/20">Retry</Button>
          </div>
        )}

        <section className="hub-enter space-y-5">
          <MovieCarousel items={recommendations} activeIndex={activeIndex} onSelectIndex={setActiveIndex} onInspect={setDetailMovie} />
          {activeRec && (
            <div className="flex flex-col justify-between gap-4 rounded-2xl border border-white/10 bg-white/[0.02] p-5 md:flex-row md:items-center">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="bg-zinc-100 font-mono text-[10px] text-zinc-950">{Math.round(activeRec.hybrid_score * 100)}% MATCH</Badge>
                  {activeRec.shared_genres.map((g) => <Badge key={g} variant="secondary" className="bg-white/10 text-zinc-200">{g}</Badge>)}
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

      <Dialog open={Boolean(detailMovie)} onOpenChange={(open) => { if (!open) setDetailMovie(null); }}>
        <DialogContent className="border border-white/15 bg-zinc-950 text-zinc-100 sm:max-w-lg">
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
                {detailMovie.shared_genres.map((g) => <Badge key={g} className="bg-white/15 text-zinc-100">{g}</Badge>)}
                <Badge variant="outline" className="border-white/20 font-mono text-zinc-300">{Math.round(detailMovie.hybrid_score * 100)}% MATCH</Badge>
              </div>
              <p className="text-sm leading-relaxed text-zinc-300">{detailMovie.overview || "No synopsis available."}</p>
              <DialogFooter className="border-white/10 bg-zinc-900/60">
                <Button type="button" onClick={() => chooseSeed(detailMovie.title)} className="rounded-full bg-zinc-100 text-zinc-950 hover:bg-white">
                  Use as Seed Movie
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>
    </main>
  );
}
