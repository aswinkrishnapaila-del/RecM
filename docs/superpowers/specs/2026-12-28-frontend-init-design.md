# Frontend Initialization Design

## Intent & Why
Scaffold the React + TypeScript + Vite frontend in `frontend/` with Tailwind CSS v4, `shadcn/ui` primitives (`button`, `input`, `badge`, `dialog`, `slider`), motion/glass/icon dependencies (`animejs`, `@samasante/liquid-glass`, `lucide-react`), editorial Google Fonts (`Instrument Serif`, `Inter`, `JetBrains Mono`), and a typed API client (`frontend/src/lib/api.ts`) aligned with `backend/api.py`.

## Approved Decisions
- **Package manager:** `npm` with `--prefer-offline` (reusing `C:\Users\aswin\AppData\Local\npm-cache` where cached and downloading missing packages like `animejs` and `@samasante/liquid-glass`), keeping `package-lock.json` consistent with the user's npm workflow.
- **Git branch:** `feat/frontend-init` branched off `feat/api-and-eval`, updating `.gitignore` for `frontend/node_modules/`, `frontend/dist/`, and `frontend/.vite/`.
- **UI library:** Tailwind CSS v4 (`@tailwindcss/vite`) + `shadcn/ui` initialized with `-d` and adding strictly `button`, `input`, `badge`, `dialog`, `slider` under `frontend/src/components/ui/`.
- **Typography:** Google Fonts `<link>` in `frontend/index.html` for `Instrument Serif`, `Inter`, and `JetBrains Mono`, paired with Tailwind `@theme` font tokens in `frontend/src/index.css`.
- **Typed API client (`frontend/src/lib/api.ts`):**
  - Base URL: `import.meta.env.VITE_API_URL || "http://localhost:8000"`.
  - Interfaces matching `backend/api.py`: `Movie`, `Recommendation extends Movie`, `RecommendResponse`.
  - `fetchMovies(q = ""): Promise<Movie[]>` (unwrapping `{ movies }`) and `fetchRecommendations(title: string, qualityWeight = 0.25, topN = 10): Promise<RecommendResponse>`, throwing descriptive errors on non-2xx responses.
- **Verification:** Vitest unit tests (`frontend/src/lib/api.test.ts`), `tsc -b`, `vite build`, and CodeRabbit review.
