# Frontend Initialization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Initialize `frontend/` with Vite React+TS, Tailwind CSS v4, shadcn/ui (`button`, `input`, `badge`, `dialog`, `slider`), `animejs`, `@samasante/liquid-glass`, `lucide-react`, editorial fonts, and typed `src/lib/api.ts`.

**Tech Stack:** Vite, React, TypeScript, Tailwind CSS v4, shadcn/ui, animejs, @samasante/liquid-glass, lucide-react, Vitest

**Spec:** `docs/superpowers/specs/2026-12-28-frontend-init-design.md`

## Review Focus
- `frontend/src/lib/api.ts` must match `backend/api.py` field names (`genres`, `poster_url`, `release_year: number | null`, `shared_genres`, `hybrid_score`, `similarity`, `{ movies }`, `{ selected, recommendations }`).
- `VITE_API_URL` trailing slash handling and `encodeURIComponent` for `q` and `title` (special chars like `&`, `?`, `+`, `%`).
- Non-2xx error handling in `fetchMovies` and `fetchRecommendations` surfaces HTTP status/detail cleanly instead of failing on `.json()`.
- Only `button`, `input`, `badge`, `dialog`, `slider` exist in `frontend/src/components/ui/`.
- `tsc -b && vite build` succeeds cleanly with zero TypeScript errors and all React 19 / `@samasante/liquid-glass` / `animejs` types resolving cleanly.

---

### Task 1: Branch, `.gitignore`, Vite Scaffold, and Dependencies
- [ ] Switch to `feat/frontend-init` off `feat/api-and-eval`, update `.gitignore`, commit scaffolding docs.
- [ ] Scaffold `frontend/` (`react-ts`), install Tailwind v4, `animejs`, `@samasante/liquid-glass`, `lucide-react`, and `vitest`, configure `@/*` path alias, and run `shadcn init -d` + `add button input badge dialog slider`.

### Task 2: TDD Tests for `api.ts` and Google Fonts (RED)
- [ ] Write `frontend/src/lib/api.test.ts` verifying `fetchMovies`, `fetchRecommendations`, URL encoding, error handling, `VITE_API_URL` default/override, and `index.html` Google Fonts links.
- [ ] Run `npm test` in `frontend/` and verify RED failure.

### Task 3: Implement `api.ts`, Google Fonts, and Build Verification (GREEN)
- [ ] Add Google Fonts (`Instrument Serif`, `Inter`, `JetBrains Mono`) to `frontend/index.html` and font theme tokens to `frontend/src/index.css`.
- [ ] Implement `frontend/src/lib/api.ts` (`Movie`, `Recommendation`, `RecommendResponse`, `fetchMovies`, `fetchRecommendations`).
- [ ] Run `npm test` and `npm run build` (`tsc -b && vite build`) to verify GREEN.

### Task 4: Quality Gate — CodeRabbit & Final Review
- [ ] Commit on `feat/frontend-init` and run `coderabbit review --agent --base feat/api-and-eval --dir F:\RecM` + Senior Code Reviewer subagent.
- [ ] Address any Critical/Major/Important findings via TDD and re-verify.
