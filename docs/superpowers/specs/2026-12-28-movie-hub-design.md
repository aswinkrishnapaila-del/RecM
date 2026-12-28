# MovieCarousel, MovieHub & App Integration Design

## Intent & Why
Build the interactive coverflow recommendation workspace (`MovieCarousel.tsx`, `MovieHub.tsx`) and connect it to `EntryPortal.tsx` in `App.tsx` so users move seamlessly from the editorial studio entrance into live TMDB hybrid-reranked movie discovery.

## Note on Reference Tooling
Mobbin MCP was previously refused (`Mobbin MCP requires a paid plan`) and was not called again per Mobbin best practices; UI aligns with the project's existing dark studio aesthetic (`#0a0a0c`, `Instrument Serif`, `Inter`, `JetBrains Mono`) and `shadcn/ui` Base UI primitives.

## Architecture & Decisions
- **Pure Coverflow Layout Helper (`frontend/src/lib/coverflow.ts`):** Computes offset-based transforms (`offset = 0` -> `scale: 1.06, rotateY: 0, zIndex: 20`; side cards -> `scale: Math.max(0.72, 0.86 - (abs - 1) * 0.08)`, horizontal `x`, `rotateY` tilt, `zIndex`, `opacity`). Keeping this helper outside `MovieCarousel.tsx` allows unit testing without Fast Refresh lint warnings.
- **`MovieCarousel.tsx`:**
  - Uses Anime.js (`animate`, `createScope`) inside `useEffect` with `scope.revert()` cleanup to animate `.carousel-card` slots smoothly (`prefers-reduced-motion` aware).
  - Supports click-to-focus on side cards, click-to-inspect on the active center card, circular `<Glass>`-wrapped Left/Right navigation buttons refracting the posters behind them, `<Glass>`-wrapped match % pill on the active card, and keyboard `ArrowLeft`/`ArrowRight` navigation (`tabIndex={0}`).
- **`MovieHub.tsx`:**
  - Uses Anime.js (`animate`, `createScope`, `stagger`) on mount for a crisp editorial entrance.
  - Uses `shadcn/ui` `Input` with a 220ms debounced `fetchMovies(q, signal)` search dropdown (keyboard/click selection, outside-click/Escape/blur dismiss), `Slider` (`min=0, max=0.5, step=0.05`) adjusting `quality_weight` live with a 120ms debounced `AbortController`-managed `fetchRecommendations(...)`, `Badge` for shared genres & match %, and controlled `Dialog` showing full synopsis, director, year, rating, and `"Use as Seed Movie"`.
- **`App.tsx` & `api.ts`:**
  - `App.tsx` fetches `fetchMovies("")` once on mount (passing top 4 stills to `EntryPortal` and initial catalog to `MovieHub`), displays `EntryPortal` first, and transitions into `MovieHub` when `onEnter()` fires.
  - `api.ts` rethrows `AbortError` inside `requestJson` error-body parsing so cancelled fetches never trigger spurious error banners.
