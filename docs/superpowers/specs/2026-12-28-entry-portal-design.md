# EntryPortal Component Design

## Intent & Why
Create an architectural dark-studio entry screen (`frontend/src/components/EntryPortal.tsx`) inspired by `baked.design` that frames the CineMatch movie recommender as a calm editorial studio, using Anime.js v4/v5 scoped entrance/exit choreography and `@samasante/liquid-glass` optical refraction on the primary CTA before calling `onEnter()`.

## Note on Reference Tooling
Mobbin MCP lookup (`search_sections`) was refused due to a plan limitation (`Mobbin MCP requires a paid plan`), so layout structure follows the user's explicit `baked.design`-inspired studio specifications and the project's existing editorial typography tokens (`Instrument Serif`, `Inter`, `JetBrains Mono`).

## Approved Specifications & Design Decisions
- **Canvas & Grid:** `#0a0a0c` dark studio canvas with a 12-column subtle blueprint grid (`border-white/[0.04]`) and monospace technical metadata strip (`CINEMATCH · SHEET 01 · SCALE 1:1`, catalog index info, and a Pause/Resume Motion toggle with `aria-pressed`).
- **Editorial Typography & Watermark:** Calm `Instrument Serif` display headline lines plus subtle background typography/gridlines beneath the CTA so `<Glass>` refraction visibly bends live content.
- **Floating Movie Stills:** 4 pointer-reactive movie still cards (accepting optional `stills?: PortalStill[]` prop with 4 curated film defaults), driven by hardware-composited CSS custom properties (`--px`, `--py`) on pointer move without React re-renders, resetting/halting cleanly when `paused` is enabled or `prefers-reduced-motion: reduce` matches.
- **Anime.js Choreography:** Uses `createScope({ root })` inside `useEffect` (with `scope.revert()` cleanup), `createTimeline` + `stagger` for staged entrance of metadata, headline lines, floating stills, and CTA, and registers an `exit` method using `animate` + `stagger` (upward lift + fade/scale out) that invokes `onEnter` on completion.
- **Liquid Glass CTA:** Wraps the `"Enter Studio"` pill `Button` inside `<Glass>` (`optics={{ strength: 0.35, depth: 0.6, curvature: 0.45, dispersion: 0.25, bend: 0.4, sheen: 0.6, frost: 3 }}`) with translucent button styling (`bg-transparent` / `bg-white/[0.07]`) so the SVG `backdrop-filter` displacement map refracts live background grid/text cleanly.
- **Integration (`App.tsx`):** `App.tsx` renders `<EntryPortal onEnter={() => setEntered(true)} />` on load and transitions cleanly to the main app view when entered.
