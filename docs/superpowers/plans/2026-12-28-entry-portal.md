# EntryPortal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and verify `frontend/src/components/EntryPortal.tsx` (~100–115 lines) and wire it into `frontend/src/App.tsx` on `feat/entry-portal`.

**Tech Stack:** React 19, TypeScript, Tailwind CSS v4, shadcn/ui `Button`, `animejs` (`createScope`, `createTimeline`, `animate`, `stagger`), `@samasante/liquid-glass` (`Glass`), `lucide-react`

**Spec:** `docs/superpowers/specs/2026-12-28-entry-portal-design.md`

## Review Focus
- `scope.revert()` cleanup on unmount and double-click guard (`leavingRef`) on Enter CTA so `onEnter()` never fires twice.
- `<Glass>` wrapper and inner `<Button>` must NOT have opaque solid backgrounds (which hide refraction per `@samasante/liquid-glass` runtime check).
- Pause-motion toggle (`aria-pressed`) stops pointer parallax updates immediately and resets offsets cleanly; `prefers-reduced-motion: reduce` respects user accessibility preferences.
- `tsc -b` (`strict: true`, `noUnusedLocals: true`, `erasableSyntaxOnly: true`), `oxlint`, `vite build`, and unit tests pass cleanly.

---

### Task 1: Commit Spec/Plan on `feat/entry-portal`
- [ ] Commit `docs/superpowers/specs/2026-12-28-entry-portal-design.md` and `docs/superpowers/plans/2026-12-28-entry-portal.md`.

### Task 2: TDD Tests for `EntryPortal` (RED)
- [ ] Add `frontend/src/components/EntryPortal.test.ts` checking component structure/optics/API imports/line budget/SSR-renderable export and pointer parallax math helper, plus verifying `npm test` fails before `EntryPortal.tsx` exists.

### Task 3: Implement `EntryPortal.tsx` and Wire `App.tsx` (GREEN)
- [ ] Create `frontend/src/components/EntryPortal.tsx` (< 115 lines if clean) and wire `frontend/src/App.tsx`.
- [ ] Run `npm test`, `npm run lint`, and `npm run build` (`tsc -b && vite build`).

### Task 4: Quality Gate — CodeRabbit & Merge/Push to `main`
- [ ] Commit changes, run `coderabbit review --agent --base main --dir F:\RecM` and Senior Code Reviewer subagent, fix any Critical/Important findings via TDD, merge `feat/entry-portal` into `main`, verify tests, and push `main` to `origin`.
