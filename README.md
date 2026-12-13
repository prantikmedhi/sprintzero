# SprintZero — website

Light-theme marketing site for SprintZero, the open-source LLM router.

**Stack:** Next.js 15 (App Router) · React 19 · plain CSS · GSAP (ScrollTrigger, SplitText) · Framer Motion · three.js (WebGL)

## Pages
- `/` — 3D hero (the mark as WebGL tubes with routed request particles), traffic-mix explainer, pinned scroll flow, quickstart code, trust list
- `/how-it-works` — interactive difficulty scorer, direct vs cascade diagrams, trace table
- `/quickstart` — docs-style steps with scroll-spy table of contents
- `/calculator` — savings estimator from your own traffic and prices
- `/trust` — shadow-mode diff, the six trust features, self-hosted vs hosted
- `/brand` — mark, palette, sizes, clear space, misuse

## Run
```bash
npm install
npm run dev          # http://localhost:3000
npm run build && npm start
STATIC_EXPORT=1 npm run build   # static site in ./out
```

All motion respects `prefers-reduced-motion`. CLI commands on the quickstart page past `pip install` and the base URL are examples; match them to the router's README.
