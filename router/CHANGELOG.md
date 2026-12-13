# Changelog

All notable changes to the `sprintzero` Python package are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/).

## [0.1.0] - Unreleased

First release.

### Added

- OpenAI-compatible router server (`sprintzero serve`) for `POST /v1/chat/completions` (also `/chat/completions`) and `GET /v1/models`, built on Starlette and uvicorn.
- Request scoring from six features read before any model call: length, tools, code, reasoning, customer tier and turns; weighted score with configurable weights and one threshold per tier boundary.
- YAML configuration (`sprintzero init`): any number of OpenAI-compatible providers, tiers listed cheapest first with per-million-token prices, per-tier fallbacks on 408/409/425/429/5xx and network errors, `${VAR}` and `${VAR:-default}` interpolation, and forwarding of the caller's `Authorization` header for providers with no `api_key`.
- Zero-config mode from environment variables (one provider, `small` and `frontier` tiers).
- Routing modes: `direct`; `cascade` with deterministic answer checks (empty, truncated, content filter, malformed tool arguments, invalid JSON for JSON response formats, refusals) and an optional judge tier; `shadow`, which serves the top tier and records the routed tier's answer similarity and cost.
- Per-request overrides: `model="auto"`, a tier name, a configured model, `provider/model`, any other model name, `force_model` (body, `sprintzero.force_model` or `x-sprintzero-force` header), and customer tier via `x-sprintzero-tier` header, `metadata.tier` or `sprintzero.tier`.
- Kill switch: `sprintzero pin <tier>` / `sprintzero unpin`, locally through the SQLite database or remotely with `--url` and an admin token.
- Cost reporting: `usage.cost_usd`, `usage.baseline_cost_usd`, `usage.estimated`, a `sprintzero` metadata object, and `x-sprintzero-tier`, `-score`, `-decision`, `-trace` and `-escalated` response headers.
- Streaming relay with priced usage chunk; cascade answers are checked and then replayed as a stream.
- SQLite trace store, HTML dashboard at `/`, `GET /v1/sprintzero/stats`, `GET /v1/sprintzero/traces`, `GET /healthz`.
- CLI: `init`, `serve`, `replay`, `tune`, `pin`, `unpin`, `stats`, `traces`, `score`, `config`.
- `sprintzero replay` to price logged requests (bare bodies, request/response pairs, OpenAI Batch API lines) both ways without sending traffic.
- `sprintzero tune` to fit thresholds to a labelled eval set for a target recall, with optional `--write`.
- Dockerfile (non-root, `/data` volume) and GitHub Actions workflows for CI, PyPI trusted publishing and a GHCR image.
