# SprintZero

SprintZero is an open-source, OpenAI-compatible LLM router: point any OpenAI client at it, send `model="auto"`, and each request goes to the cheapest model tier that its difficulty score says can answer it. It runs as a local proxy, reads cheap features from the request before any model is called, prices every call, and records a trace you can inspect from a dashboard or the CLI.

- Website: https://app.sprintzero.space
- Source: https://github.com/prantikmedhi/sprintzero (the router lives in `router/`)
- License: MIT

## Install

```bash
pip install sprintzero
```

Requires Python 3.10 or newer. Dependencies: httpx, starlette, uvicorn, pyyaml.

## Quickstart (60 seconds)

With no config file, SprintZero runs a zero-config setup: one OpenAI provider and two tiers, `small` (`gpt-4o-mini`) and `frontier` (`gpt-4o`).

```bash
export OPENAI_API_KEY=sk-...
sprintzero serve
# listening on http://127.0.0.1:8080/v1   dashboard: http://127.0.0.1:8080/
```

Python (official `openai` package):

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8080/v1", api_key="unused")

resp = client.chat.completions.create(
    model="auto",
    messages=[{"role": "user", "content": "What is the capital of France?"}],
)
print(resp.model)                   # the model that actually answered
print(resp.usage.cost_usd)          # what this call cost
print(resp.usage.baseline_cost_usd) # what it would have cost on the top tier
```

TypeScript (official `openai` package):

```ts
import OpenAI from "openai";

const client = new OpenAI({ baseURL: "http://localhost:8080/v1", apiKey: "unused" });

const resp = await client.chat.completions.create({
  model: "auto",
  messages: [{ role: "user", content: "Refactor this function and explain the trade-offs: ..." }],
});
console.log(resp.model, (resp.usage as any).cost_usd);
```

curl:

```bash
curl -s http://localhost:8080/v1/chat/completions \
  -H 'content-type: application/json' \
  -d '{"model":"auto","messages":[{"role":"user","content":"Say hi"}]}'
```

The client's `api_key` is ignored when the provider has its own key configured (here, from `OPENAI_API_KEY`). It only matters if you enable `server.api_keys` (see Security) or leave a provider's `api_key` empty, in which case the caller's `Authorization` header is forwarded upstream.

Zero-config can be adjusted with environment variables: `SPRINTZERO_BASE_URL`, `SPRINTZERO_API_KEY` (falls back to `OPENAI_API_KEY`), `SPRINTZERO_SMALL_MODEL`, `SPRINTZERO_FRONTIER_MODEL`, `SPRINTZERO_SMALL_INPUT_PRICE` / `_OUTPUT_PRICE`, `SPRINTZERO_FRONTIER_INPUT_PRICE` / `_OUTPUT_PRICE` (USD per million tokens), and `SPRINTZERO_MODE` (`direct` or `cascade`). Built-in prices exist only for `gpt-4o-mini` and `gpt-4o`; other models default to a price of 0 unless you set one.

## How routing works

For every request with `model="auto"`, SprintZero computes six features from the request body and headers. No model is called to make the decision. Each feature is normalised to 0..1:

| Feature | What it measures |
|---|---|
| `length` | Estimated prompt tokens (about 4 characters per token; each image counts as about 750 tokens), `sqrt(tokens / 8000)`, capped at 1. |
| `tools` | 0 with no tools; otherwise `0.35 + 0.2 x tool definitions + 0.1 x tool/function result messages`, capped at 1. |
| `code` | Lines that look like code (`def`, `class`, `import`, `SELECT`, braces, trailing semicolons, diff markers, ...) divided by 40, plus 0.25 per fenced code block. |
| `reasoning` | Number of distinct reasoning keywords (prove, derive, step-by-step, debug, root cause, refactor, optimise, trade-off, algorithm, security, ...) divided by 2, capped at 1. |
| `tier` | The caller's customer tier mapped through `routing.customer_tiers` (default `free: 0.0`, `pro: 0.5`, `enterprise: 1.0`). |
| `turns` | User and assistant messages in the conversation divided by 12. |

The score is the weighted average of the features using `routing.weights` (default `length 0.20, tools 0.15, code 0.25, reasoning 0.20, tier 0.15, turns 0.05`), so it is also in 0..1.

Tiers are listed cheapest first. `routing.thresholds` holds one ascending boundary per pair of adjacent tiers (N tiers, N-1 thresholds). A request goes to the tier whose index equals the number of thresholds at or below its score. With two tiers and the default threshold `0.2`, a score below 0.2 goes to `small` and 0.2 or above goes to `frontier`. If you omit thresholds, defaults are `[0.2]` for two tiers and evenly spaced values from 0.15 to 0.35 for three or more.

See how a prompt scores without sending anything:

```bash
sprintzero score "Prove that the algorithm terminates and analyse its complexity"
sprintzero score - --tools 3 --customer-tier enterprise < prompt.txt
```

The heuristic is a starting point. Fit the thresholds to your own traffic with `sprintzero tune` (see below).

## Configuration

Write a commented config file:

```bash
sprintzero init            # writes ./sprintzero.yaml (use --force to overwrite)
```

Config lookup order: `--config/-c PATH`, then `$SPRINTZERO_CONFIG`, then `./sprintzero.yaml`, `./sprintzero.yml`, `$SPRINTZERO_HOME/config.yaml` (`SPRINTZERO_HOME` defaults to `~/.sprintzero`). If none exists, the zero-config environment setup above is used. `sprintzero config` prints what was resolved.

```yaml
providers:
  openai:
    base_url: https://api.openai.com/v1
    api_key: ${OPENAI_API_KEY}
  local:
    base_url: http://localhost:11434/v1   # Ollama, vLLM, a gateway, Groq, Together, ...
    api_key: ""                           # empty: forward the caller's Authorization header

# Tiers, cheapest first. Prices are USD per million tokens.
tiers:
  - name: small
    model: gpt-4o-mini
    provider: openai
    price: { input: 0.15, output: 0.60 }
  - name: frontier
    model: gpt-4o
    provider: openai
    price: { input: 2.50, output: 10.00 }
    fallbacks:                            # tried in order on 429, 5xx or network errors/timeouts
      - { provider: local, model: llama3.1:70b }

routing:
  mode: direct              # direct | cascade
  thresholds: [0.2]         # one boundary per pair of tiers, ascending
  weights: { length: 0.20, tools: 0.15, code: 0.25, reasoning: 0.20, tier: 0.15, turns: 0.05 }
  tier_header: x-sprintzero-tier
  customer_tiers: { free: 0.0, pro: 0.5, enterprise: 1.0 }

cascade:
  judge: null               # optionally a tier name that grades cheap answers 1-10
  judge_bar: 7
  check_refusals: true

shadow: false               # serve the top tier, also call the routed tier, and log the diff

server:
  host: 127.0.0.1
  port: 8080
  api_keys: []              # require one of these bearer tokens from clients
  admin_token: null         # required for remote pin/unpin when set

storage:
  path: ~/.sprintzero/sprintzero.db
```

Notes:

- **Providers.** Any endpoint that speaks the OpenAI chat completions API works, including local servers. Each provider also accepts `headers` (extra request headers), `timeout` (seconds, default 120) and `stream_usage` (default `true`; set `false` if the upstream rejects `stream_options.include_usage`).
- **Tiers.** `name` and `model` are required; `provider` defaults to the first provider. Names must be unique. The last tier is the "top" tier, used for baseline cost, cascade escalation and shadow serving.
- **Fallbacks.** A tier's targets are its own model followed by `fallbacks`, tried in order when the upstream returns 408, 409, 425, 429, 500, 502, 503, 504, 520, 522, 524 or 529, or the connection fails. A fallback's `provider` defaults to the tier's provider and `model` to the tier's model.
- **Environment interpolation.** `${VAR}` is replaced with the environment variable; `${VAR:-default}` supplies a default. Unset variables become empty strings.
- **Caller credentials.** If a provider's `api_key` is empty or missing, SprintZero forwards the caller's `Authorization` header to that provider.
- `server.api_keys` may also be a comma-separated string, which is convenient with `${...}` interpolation.

## Modes: direct, cascade, shadow

**direct** (default). The request goes to the routed tier and the response is returned as is.

**cascade** (`routing.mode: cascade` or `sprintzero serve --mode cascade`). For auto-routed requests that land below the top tier, the cheap tier is called first (non-streaming) and its answer must pass `quality.check`, a deterministic, free check with no model call. The answer escalates to the top tier if:

- the upstream call failed;
- the response has no choices;
- `finish_reason` is `content_filter`;
- `finish_reason` is `length` and the caller did not set `max_tokens` / `max_completion_tokens` (truncated);
- the answer is empty and has no tool calls;
- any tool call's `arguments` is not valid JSON;
- `response_format` is `json_object` or `json_schema` and the answer is not valid JSON;
- with `cascade.check_refusals: true`, the answer is under 600 characters and matches a refusal or uncertainty pattern ("I can't help", "as an AI", "I'm not sure", "I don't have access", ...).

Optionally set `cascade.judge` to a tier name. That tier is asked to grade the cheap answer with a single integer from 1 to 10; a grade below `cascade.judge_bar` (default 7) escalates. If the judge call fails or returns no number, the answer is accepted. Judge cost and the cost of a rejected cheap answer are added to the request's `cost_usd`. Escalations are recorded with a reason and returned in the `x-sprintzero-escalated` header.

**shadow** (`shadow: true` or `sprintzero serve --shadow`). For auto-routed requests that would go below the top tier, the caller is served by the top tier, and the routed tier is called in the background with the same request. The trace records the shadow tier and model, the shadow call's cost, and a text similarity (0..1, `difflib` ratio on the first 4000 characters) between the two answers. Shadow mode takes precedence over cascade. Use it to see what routing would have done to real traffic without changing what users get.

## Choosing the model per request

The `model` field and a few optional fields control routing per request:

| You send | What happens |
|---|---|
| `model="auto"` (also `sprintzero`, `sprintzero/auto`, `router`, or empty) | Scored and routed. Decision `auto`. |
| `model="<tier name>"`, e.g. `"frontier"` | Sent to that tier, priced at its price. Decision `forced`. |
| `model="<a tier's model or fallback model>"`, e.g. `"gpt-4o"` | Sent to that model on the matching tier's provider, priced at that tier's price. Decision `named`. |
| `model="<provider>/<model>"`, e.g. `"local/llama3.1:8b"` | Sent to that model on that configured provider. Not priced (`cost_usd` is `null`). Decision `named`. |
| any other model name | Passed through to the top tier's provider. Not priced. Decision `named`. |
| `force_model` in the body, `sprintzero.force_model` in the body, or `x-sprintzero-force` header | Overrides everything above, including the pin. Accepts the same values (tier name, model, `provider/model`). Decision `forced`. |

`force_model` and the `sprintzero` object are stripped before the request is sent upstream.

```python
# force a tier from the openai client
client.chat.completions.create(model="auto", messages=msgs, extra_body={"force_model": "frontier"})
# or with a header
client.chat.completions.create(model="auto", messages=msgs, extra_headers={"x-sprintzero-force": "frontier"})
```

**Customer tier.** The `tier` feature reads the caller's plan from the `x-sprintzero-tier` header (configurable via `routing.tier_header`), or `metadata.tier` in the body, or `sprintzero.tier` in the body. Values are looked up in `routing.customer_tiers`; unknown values count as 0. Note that `metadata` is forwarded to the upstream unchanged.

```python
client.chat.completions.create(model="auto", messages=msgs, extra_headers={"x-sprintzero-tier": "enterprise"})
```

## Kill switch: pin and unpin

Send all auto-routed traffic to one tier, without a restart:

```bash
sprintzero pin frontier     # takes effect within about a second
sprintzero unpin            # resume routing
```

The pin is stored in the SQLite database, which every router process using the same database re-reads at most once a second. Requests that name a tier or model, or use `force_model`, are not affected by the pin. Pinned requests have decision `pinned`.

For a router on another host or in a container, pin over HTTP:

```bash
sprintzero pin frontier --url http://router:8080 --admin-token "$SPRINTZERO_ADMIN_TOKEN"
sprintzero unpin --url http://router:8080
```

`--admin-token` defaults to `$SPRINTZERO_ADMIN_TOKEN`. When `server.admin_token` is set, the pin endpoints require it as a bearer token (or an `x-sprintzero-admin` header). When it is not set, they only accept requests from localhost. The CLI validates the tier name against its own local config, so run it with a config that has the same tier names.

## What comes back

Responses are standard OpenAI chat completions with additions:

- `model` is the model that actually answered.
- `usage.cost_usd` is the cost of this request at the configured prices, including any rejected cascade attempt and judge call. `null` for unpriced named models.
- `usage.baseline_cost_usd` is the cost of the same tokens at the top tier's price.
- `usage.estimated: true` appears when the upstream did not return token counts and they were estimated.
- A top-level `sprintzero` object: `trace_id`, `tier`, `decision` (`auto`, `forced`, `named`, `pinned`, `single`, `shadow`), `score`, `escalated`, `escalation_reason`, `routing_ms`, `provider`.

Response headers:

| Header | Value |
|---|---|
| `x-sprintzero-tier` | Tier that served the request |
| `x-sprintzero-score` | Difficulty score |
| `x-sprintzero-decision` | Decision type |
| `x-sprintzero-trace` | Trace id (matches `sprintzero.trace_id` and the trace table) |
| `x-sprintzero-escalated` | Escalation reason, only when cascade escalated |

```python
raw = client.chat.completions.with_raw_response.create(model="auto", messages=msgs)
print(raw.headers.get("x-sprintzero-tier"), raw.headers.get("x-sprintzero-score"))
resp = raw.parse()
print(resp.sprintzero)  # extra fields are kept on the response object
```

Upstream errors are passed through with the upstream's status code and body.

## Streaming

`stream: true` is supported.

- SprintZero always asks the upstream for usage in streams (`stream_options.include_usage`, unless the provider sets `stream_usage: false`) so it can price the call. The final usage chunk is passed to the caller only if the caller asked for it with `stream_options: {"include_usage": true}`; in that case it carries `cost_usd`, `baseline_cost_usd` and the `sprintzero` object.
- If the upstream sends no usage, completion tokens are estimated from the streamed text.
- In cascade mode the cheap tier is called without streaming, so its answer can be checked before anyone sees it. If it passes, it is replayed to the caller as a stream (text in small chunks, tool calls, finish reason, and the usage chunk if requested). If it fails, the request escalates and the top tier's stream is relayed live. Time to first token is therefore the cheap tier's full response time on cascaded requests.
- Routing headers are sent with the stream's response headers.

## Measure before you route: replay and shadow

**Replay** prices a JSONL file of logged requests both ways, all on the top tier and routed, without sending any traffic:

```bash
sprintzero replay logs.jsonl
sprintzero replay logs.jsonl --escalation-rate 0.1 --output-tokens 400 --json
```

Each line is a JSON object in one of these shapes:

```jsonl
{"model": "gpt-4o", "messages": [...]}                                    # a bare request body
{"request": {"messages": [...]}, "response": {"choices": [...], "usage": {...}}}
{"body": {"messages": [...]}}                                             # OpenAI Batch API input line
{"custom_id": "...", "response": {"body": {"choices": [...], "usage": {...}}}, "request": {"body": {...}}}
```

An optional `"headers": {...}` object on a line is used for features such as the customer tier header. Lines without a non-empty `messages` list are skipped and counted.

Token counts: prompt tokens come from the logged `usage` if present, otherwise they are estimated. Completion tokens come from `usage.completion_tokens`, else are estimated from the logged answer text, else default to `--output-tokens` (300, capped at the request's `max_tokens` if set). `--escalation-rate` (0 to 1) adds that fraction of the top-tier cost for every request routed below the top tier, to approximate cascade escalations.

Synthetic sample files for `replay` and `tune` are in [router/examples](https://github.com/prantikmedhi/sprintzero/tree/main/router/examples).

**Shadow** runs on live traffic: `sprintzero serve --shadow` serves everything from the top tier and records what the routed tier would have answered, with similarity and cost. See the shadow mode description above.

## Tuning thresholds on your own evals

```bash
sprintzero tune --eval evals.jsonl                 # target recall 0.95, prints results
sprintzero tune --eval evals.jsonl --recall 0.98 --write
```

Each eval line holds a request (any shape accepted by `replay`) and the cheapest tier that answers it well:

```jsonl
{"messages": [{"role": "user", "content": "What is 2+2?"}], "label": "small"}
{"messages": [{"role": "user", "content": "Find the race condition in this code: ..."}], "label": "frontier"}
```

The label must be a tier name; `tier` or `needs` are accepted as the key too. For two-tier setups you can instead write `"pass_small": true|false`, or a boolean label (`true` means the top tier is needed).

For each tier boundary, `tune` picks the highest threshold that still sends at least `--recall` of the prompts labelled at or above that tier to that tier or higher. Higher thresholds keep more traffic cheap. It prints old and new thresholds, recall (worst boundary), accuracy, under- and over-routed shares, the share kept below the top tier, and a confusion matrix. `--write` saves the thresholds into the config file in use; this rewrites the YAML and does not preserve comments. It requires a config file (run `sprintzero init` first).

## Observability

Every request writes a trace row to SQLite: decision, tier, model, provider, score, features, tokens, cost, baseline cost, latency, routing time, status, escalation and shadow results. The default path is `~/.sprintzero/sprintzero.db` (`$SPRINTZERO_HOME/sprintzero.db`); change it with `storage.path` or `--db`.

- **Dashboard:** `http://localhost:8080/` shows spend, all-top-tier spend, savings, escalation rate, routing p50/p99, errors, per-tier counts and the 40 most recent requests. It refreshes every 10 seconds.
- **JSON:** `GET /v1/sprintzero/stats?since=<unix seconds>` and `GET /v1/sprintzero/traces?n=50` (max 500).
- **CLI:** `sprintzero stats [--hours 24] [--json]` and `sprintzero traces [-n 20] [--json]` read the same database directly.
- **Logs:** one log line per request on the server's stdout (`--quiet` lowers the level to warnings).

## CLI reference

All commands except `init` accept `--config/-c PATH` and `--db PATH`. `sprintzero --version` prints the version.

| Command | Purpose | Options |
|---|---|---|
| `sprintzero init [PATH]` | Write a commented `sprintzero.yaml` | `--force` |
| `sprintzero serve` | Run the OpenAI-compatible router | `--host`, `--port`, `--mode direct\|cascade`, `--shadow`, `--quiet/-q` |
| `sprintzero replay FILE` | Price logged requests both ways; sends no traffic | `--escalation-rate`, `--output-tokens`, `--json` |
| `sprintzero tune --eval FILE` | Fit thresholds to a labelled eval set | `--recall` (default 0.95), `--write` |
| `sprintzero pin TIER` | Kill switch: send all auto traffic to one tier | `--url`, `--admin-token` |
| `sprintzero unpin` | Resume routing | `--url`, `--admin-token` |
| `sprintzero stats` | Spend, savings and escalations from the trace table | `--hours`, `--json` |
| `sprintzero traces` | Show recent requests | `-n`, `--json` |
| `sprintzero score TEXT` | Score a prompt (`-` reads stdin) and show its tier | `--tools N`, `--customer-tier NAME` |
| `sprintzero config` | Show the resolved configuration | |

## HTTP endpoints

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/v1/chat/completions` | Chat completions (also served at `/chat/completions`) | `server.api_keys` if set |
| GET | `/v1/models` | `auto` plus one entry per tier | `server.api_keys` if set |
| GET | `/healthz` | Version, current pin, tier names | none |
| GET | `/v1/sprintzero/stats` | Aggregate stats; `?since=` unix seconds | client key or admin |
| GET | `/v1/sprintzero/traces` | Recent traces; `?n=` (max 500) | client key or admin |
| POST | `/v1/sprintzero/pin` | Body `{"tier": "<name>"}` | admin |
| POST | `/v1/sprintzero/unpin` | Resume routing | admin |
| GET | `/` | HTML dashboard | client key or admin, if `server.api_keys` is set |

"Admin" means a bearer token (or `x-sprintzero-admin` header) equal to `server.admin_token` when one is set, or a request from localhost when it is not.

## Security

- The server binds to `127.0.0.1` by default. Binding to another interface (`--host 0.0.0.0`, as in the Docker image) exposes it to the network.
- With `server.api_keys` empty (the default), anyone who can reach the port can send requests on your provider keys and read stats and traces. Set `server.api_keys` to require a bearer token from clients before exposing the router.
- Set `server.admin_token` to allow remote pin/unpin; without it, pin/unpin only works from localhost.
- Keep provider keys in environment variables and reference them with `${VAR}` rather than writing them into the YAML.
- The trace database stores routing metadata, token counts and costs, not prompt or completion text. Upstream error bodies are stored (truncated) for failed requests.

## Docker

The repository includes a `Dockerfile` in `router/`. The image runs as a non-root user, keeps its config and database in `/data` (`SPRINTZERO_HOME=/data`), and serves on port 8080 on all interfaces.

```bash
docker build -t sprintzero ./router
docker run --rm -p 127.0.0.1:8080:8080 -e OPENAI_API_KEY -v sprintzero-data:/data sprintzero
```

Published images (once released): `ghcr.io/prantikmedhi/sprintzero:<version>` and `:latest`.

To use a config file, mount it as `/data/config.yaml` (or pass `-c`), and set `storage.path: /data/sprintzero.db` so traces land on the volume:

```bash
docker run --rm -p 127.0.0.1:8080:8080 -e OPENAI_API_KEY \
  -v "$PWD/sprintzero.yaml:/data/config.yaml:ro" -v sprintzero-data:/data sprintzero
```

Other commands run against the same volume, for example `docker exec <container> sprintzero pin frontier` or `docker exec <container> sprintzero stats`. Requests that reach the container through a published port do not come from localhost, so remote pin/unpin over HTTP needs `server.admin_token`.

## Limitations

- **The scorer is a heuristic.** It uses keyword, length, code and tool signals, not a learned model. It will misroute some prompts. Measure with `replay` and shadow mode, and fit thresholds to your own labelled prompts with `tune` before relying on it.
- **Token counts may be estimated.** When the upstream omits usage, tokens are estimated at about 4 characters per token, and cost figures are approximate (flagged with `usage.estimated: true`).
- **Baseline cost is an approximation.** `baseline_cost_usd` and savings assume the top tier would have used the same number of tokens as the model that answered.
- **Cascade quality checks are shallow.** They catch empty, truncated, malformed and refusing answers, not answers that are confidently wrong. The optional judge helps, at the cost of an extra call.
- **Prices are what you configure.** SprintZero does not fetch provider pricing.
- **Only the OpenAI chat completions API is proxied** (`/v1/chat/completions` and `/v1/models`). Embeddings, the Responses API, legacy completions, images, audio and other endpoints are not.

## License

MIT. See [LICENSE](https://github.com/prantikmedhi/sprintzero/blob/main/router/LICENSE).
