# SprintZero

## What is in this repository

This repository holds two separate things:

| Path | What | Docs |
|---|---|---|
| `/` (root) | The marketing website, a Next.js app deployed on Vercel at https://app.sprintzero.space | This file |
| [`router/`](router/) | The SprintZero router itself: an open-source (MIT), OpenAI-compatible LLM router published to PyPI as `sprintzero` | [router/README.md](router/README.md), [router/CHANGELOG.md](router/CHANGELOG.md) |

The two do not share code or build steps. Vercel deployments exclude `router/` (see `.vercelignore`); the router has its own CI (`.github/workflows/router-ci.yml`) and release workflow (`.github/workflows/router-release.yml`, triggered by `router-v*` tags, which publishes to PyPI and `ghcr.io/prantikmedhi/sprintzero`).

```bash
pip install sprintzero
export OPENAI_API_KEY=sk-...
sprintzero serve      # OpenAI-compatible endpoint at http://localhost:8080/v1, use model="auto"
```

## Website

Light-theme marketing site for SprintZero, the open-source LLM router.

**Stack:** Next.js 15 (App Router) · React 19 · plain CSS · GSAP (ScrollTrigger, SplitText) · Framer Motion · three.js (WebGL)

### Pages
- `/` — 3D hero (the mark as WebGL tubes with routed request particles), traffic-mix explainer, pinned scroll flow, quickstart code, trust list
- `/how-it-works` — interactive difficulty scorer, direct vs cascade diagrams, trace table
- `/quickstart` — docs-style steps with scroll-spy table of contents
- `/calculator` — savings estimator from your own traffic and prices
- `/trust` — shadow-mode diff, the six trust features, self-hosted vs hosted

### Run
```bash
npm install
npm run dev          # http://localhost:3000
npm run build && npm start
STATIC_EXPORT=1 npm run build   # static site in ./out
```

All motion respects `prefers-reduced-motion`. CLI commands on the quickstart page past `pip install` and the base URL are examples; match them to the router's README.
