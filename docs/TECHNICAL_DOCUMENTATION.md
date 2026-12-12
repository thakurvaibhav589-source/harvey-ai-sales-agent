# Meridian Technical Documentation

## Architecture

`meridian.main:app` is the application entry point. `meridian.cli` starts Uvicorn on loopback port 8765 and opens `/`, which serves Meridian's own dashboard. The app disables OpenAPI, ReDoc, and developer docs in its product experience. `meridian.api` owns HTTP validation and sales workflows; `meridian.inference` is the only local text-generation/embedding boundary; `meridian.db` owns Meridian persistence; `meridian/web/` contains its brand, navigation, HTML, CSS, and browser logic.

The app uses `data/meridian.db` for business/products/ICPs/prospects/evidence/analysis and `data/meridian_discovery.db` for the upstream discovery engine's different company/prospect schema. It never opens or migrates `data/sellbird.db` through the Meridian launcher. Product IDs are validated at every workflow boundary; a prospect linked to Product A cannot be analyzed with Product B context.

```text
Browser (Meridian dashboard)
       │ /api/*
       ▼
Meridian FastAPI ── SQLite data/meridian.db
       ├── local Ollama only (127.0.0.1:11434)
       ├── local Sentence Transformers (optional embedding endpoint)
       └── public research/discovery (explicit, separate network actions)
```

## Main workflow and API

All endpoints are on the Meridian app; interactive docs are intentionally disabled.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Process health |
| GET | `/api/status` | Ollama/model/hardware status |
| GET, PUT | `/api/business` | Read or save known business facts |
| POST | `/api/business/generate` | Locally generate business profile |
| GET, POST | `/api/products` | List/create product contexts |
| PUT | `/api/products/{id}` | Update product |
| GET | `/api/products/{id}/icps` | Read saved ICP history |
| POST | `/api/products/{id}/icp` | Generate and save selected product ICP |
| GET, POST | `/api/prospects` | List/create product-specific prospect |
| POST | `/api/prospects/import` | Import UTF-8 CSV (`name`, `company`, `product_id` required) |
| POST | `/api/discover` | Run Sellbird's free OSM discovery for a product/category/location |
| POST | `/api/prospects/{id}/research` | Read the supplied public company website, respecting robots and public-IP checks |
| POST | `/api/prospects/{id}/evidence` | Attach a sourced excerpt and verification state |
| POST | `/api/prospects/{id}/score` | Calculate persisted explainable deterministic score |
| POST | `/api/workflows/run` | Stored research synthesis, buying signals, problem statements, email draft, or reply classification |
| POST | `/api/embeddings` | Generate local Sentence Transformers vectors |
| PUT | `/api/settings/model` | Select an Ollama model tag and persist selection locally |
| GET | `/api/logs` | Task and analysis history |

## Database and evidence

`meridian/db.py` creates tables idempotently and never drops or resets data. `business` contains supplied company profile fields. `products` stores separate product context. `icps` records generated ICP snapshots per product. `prospects` belongs to one product. `evidence` stores source URL, excerpt, human verification flag, source description, and collection time. `tasks` records running/completed/failed state. `analyses` stores task type, product/prospect linkage, response or error, provider, model, duration, success and timestamp. The upstream migration machinery adds its own company/discovery tables to `meridian_discovery.db` to support existing OSM discovery.

Fresh research uses the upstream `sellbird.public_http.public_http_client`, which checks DNS targets and redirects against private/special networks and disables ambient proxies. Meridian first checks `robots.txt` for the supplied page. A read is bounded to 2 MB; collected text is marked unverified. User-provided claims are not promoted to verified facts. Fresh public research and OSM discovery need internet; previously stored evidence remains available offline.

## Local model and failure behavior

Every generative workflow calls `meridian.inference.generate`. It accepts only `http://127.0.0.1`, `http://localhost`, or `http://[::1]` Ollama URLs and disables proxy environment variables. Before generation it checks the local Ollama health endpoint and confirms that the configured model tag is installed. It posts structured chat requests to Ollama's `/api/chat` endpoint, retries connection failures and HTTP 429/5xx responses up to the configured bounded retry count; ambiguous read timeouts are not retried, then stops. There is no SaaS provider configuration in Meridian and no fallback path. Ollama/model failure creates a failed task and analysis record and returns HTTP 503 with a distinct service/model failure and setup instruction. The operator can retry by submitting the same workflow again after recovery. Deterministic prospect scoring, CRUD, CSV import, and saved evidence continue when Ollama is offline.

The dashboard exposes Ollama health, installed model tags and selected model, RAM/CPU/GPU data, model recommendation, embedding package/cache/offline status, combined offline readiness, and analysis history with provider/model/duration/failure information. It can run a local embedding check and retry the last AI action using its captured workflow inputs. To change the selected tag, choose a model shown as installed or enter a tag and ensure it is pulled. `MERIDIAN_MODEL` provides the initial default; a dashboard model selection is persisted in Meridian's SQLite settings table.

## Performance and concurrency

Local Ollama generation and Sentence Transformers embedding run in separate one-worker executors so their blocking libraries do not occupy the ASGI event loop. A nonblocking admission lock permits one generation and one embedding operation at a time; additional submissions receive HTTP 429 with `Retry-After` instead of queuing duplicate model work. Model calls use a 180-second default timeout, bounded connection/service retry, a 10-minute Ollama keep-alive, task-specific output token limits, and Ollama?s explicit `think: false` option and task-specific JSON schemas for Qwen3. Hardware discovery is cached for 60 seconds and full Ollama status for 5 seconds; changing the selected model invalidates status. The browser loads `/api/dashboard` once for the initial business/product/prospect/ICP/task snapshot, deduplicates identical in-flight requests, applies per-request abort timeouts, and caches status/log reads. Prospect/evidence loading is two batched SQL reads instead of N+1 evidence queries. SQLite uses WAL, a 5-second busy timeout, normal synchronous mode, and additive product/company/evidence indexes. Generated business-profile fields are reconciled to the saved business facts before returning. Generated product ICPs are persisted by product id. See [PERFORMANCE_AUDIT_REPORT.md](../PERFORMANCE_AUDIT_REPORT.md) for measured timings.

## Explainable prospect scoring

Score parts are 0–100 and use fixed weights: ICP fit 35%, buying intent 25%, business relevance 20%, and evidence quality 20%. ICP fit is the share of configured target-industry/problem terms found as substrings in the prospect's supplied fields and evidence. Intent awards 25 points per distinct matched word/phrase from a small explicit list (hiring, expansion, funding, launch, investment, growth, new office, procurement), capped at 100. Business relevance is 100 when any evidence exists, otherwise 0. Evidence quality is the proportion of evidence both marked human-verified and attached to HTTP(S) URLs. The weighted result is rounded to an integer; priorities are high (70+), medium (40–69), low (<40). These are transparent heuristics, not calibrated conversion probabilities.

## Local embeddings

The optional `/api/embeddings` route uses `sentence-transformers/all-MiniLM-L6-v2`, normalizes vectors, reports execution time and keeps inference local. The first model download must occur during setup. `MERIDIAN_OFFLINE=1` makes Sentence Transformers load from local cache only. `/api/status` reports package installation, Hugging Face model-cache presence and readiness. Embeddings are verified as a local capability but are not used to rank or alter prospect scores.

## Installation and offline run

Follow the root README. Download Ollama model and embedding weights before disconnecting. Then set `MERIDIAN_OFFLINE=1`, start the local Ollama service, and run `python -m meridian.cli`. The dashboard stays at `http://127.0.0.1:8765/`. Do not use the legacy `sellbird dashboard` command for the Meridian demo; it opens the upstream Sellbird user interface.

## Limitations

- Real local inference is available when Ollama is installed and its selected model is pulled. The latest isolated workflow acceptance result and environment limits are recorded in `TEST_REPORT.md` and `OFFLINE_ACCEPTANCE_RESULTS.md`.
- Fresh web research and OSM discovery require internet and remain separate from offline AI.
- Product ICPs and generative analysis quality require user review; model output is not treated as verified evidence.
- Meridian drafts emails but does not send email or connect mailboxes.
- Hardware recommendations are RAM-based starting points and do not benchmark model tokens/sec or non-NVIDIA accelerators.
- Embeddings are local and exposed but are not yet wired into semantic ranking.
- The legacy Sellbird/Harvey project has its own UI, docs, and model runtime; Meridian is an independent app layer that selectively reuses its research and persistence primitives.

## Eight workflow implementation and acceptance

Business profile, product ICP, stored prospect research synthesis, buying-signal classification, problem statements, personalized email, and reply classification all use the configured local Ollama model. The eighth workflow, prospect scoring, is explicitly a deterministic weighted rubric and its analysis row identifies `deterministic rubric` rather than an LLM. Each generative action saves model, provider, elapsed milliseconds, success or failure, and selected product/prospect IDs.

Stored research synthesis reads evidence already attached to the selected prospect and returns verified facts, unverified information, missing information, source URLs, and a summary. It does not fetch websites; fresh site research remains an explicit separate online action. Every generation includes saved business context; prospect workflows also receive only their selected product, its ICP, the linked prospect and stored evidence. Reply classification may include an optional selected prospect and rejects product/prospect mismatches.

Run the local functional matrix with `python scripts/offline_acceptance.py`. It uses temporary SQLite data and rejects non-loopback DNS/socket activity from its Python process. The latest run completed all eight workflow types with real local Qwen3 and cached embeddings. Windows denied the additional OS firewall block for the Python and Ollama executables, so this is not a complete disconnected acceptance; that mandatory result remains NOT VERIFIED. See `OFFLINE_ACCEPTANCE_RESULTS.md` for per-workflow times, endpoint/model logs, and the exact limitation.
