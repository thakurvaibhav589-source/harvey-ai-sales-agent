# Meridian Performance Audit Report

## Scope and safeguards

Audited the standalone Meridian project at `C:\Users\vaibh\OneDrive\Desktop\EDXSO_Harvey_AI_Sales_Agent`. Git root and origin were verified; origin remains `https://github.com/ethanplusai/harvey.git`. Application and database tests used temporary SQLite databases. No project database, `.env`, Git remote, or unrelated checkout was changed. The pre-change capture is preserved in [PERFORMANCE_AUDIT_BASELINE.md](PERFORMANCE_AUDIT_BASELINE.md).

## Measured causes and fixes

- **Dashboard reload:** JavaScript called status once directly and again through its initial `load()`. Removed the duplicate call, added a one-request dashboard snapshot, deduplicated identical in-flight requests, and added client/server status caching. The server status cache lasts five seconds and is invalidated when the selected model changes.
- **Status latency:** every uncached check called Ollama and ran synchronous GPU detection. Hardware detection now has a 60-second cache. On this host, first uncached `/api/status` after optimization took about 764 ms; warm requests took 2.6 to 3.8 ms (3.5 ms median), because Ollama's own loaded-model `/api/tags` check was taking 455 to 573 ms.
- **Prospect section:** replaced per-prospect evidence queries with one prospect query and one batched evidence query. Added indexes additively; existing indexes and records are preserved.
- **Inference contention:** generation and embeddings use separate single-worker executors and nonblocking admission locks. Extra simultaneous submissions return 429 and `Retry-After`. Blocking model operations run outside the ASGI event loop. Added bounded timeouts/retries; read timeouts are not retried because Ollama may already have accepted the request.
- **Qwen3 generation:** moved to Ollama `/api/chat` with separate system instructions, task-specific JSON schemas and `num_predict`, a 10-minute keep-alive, and explicit `think: false`. Real isolated profile generations completed in 5,918 to 6,884 ms model time (the earlier request recorded 6,900 ms API time / 6,908 ms client round trip), compared with the pre-change run that exceeded 360 seconds without completing. This is a different-run comparison, not a controlled A/B benchmark; it demonstrates a completed response rather than a strict speed ratio.
- **Profile accuracy and ICP persistence:** generated business fields are schema-constrained and reconciled to saved source values before return. Research verification labels come from stored evidence flags, buying-signal quotes and URLs must match stored evidence, and outreach removes unsupported numeric and social-proof claims. Acceptance exposed that generated ICPs were returned and logged but not saved; this is fixed and regression-tested.
- **SQLite:** enabled WAL and five-second busy waits; added indexes for product/website, product/company, ICP-by-product, and evidence-by-prospect. Migrations are additive and never clear existing records.
- **UI requests:** added abort timeouts, request coalescing, single active AI task feedback, local status/log caching, and removed repeated ICP fetches while rendering product cards.

## Before and after timings

Each ordinary endpoint used four sequential local requests. Baseline uses the captured running app; after measurements use current code and an isolated temporary database. Host/model load varied between runs. Values are medians in milliseconds.

| Route | Before | After | Notes |
|---|---:|---:|---|
| `GET /` | 3.9 | 5.0 | Warm page delivery remained low |
| `GET /api/status` | 812.4 | 3.5 warm | First after-run status: 763.6 ms; warm cache: 2.6â€“3.8 ms |
| `GET /api/business` | 3.6 | 3.8 | No material change |
| `GET /api/products` | 3.5 | 4.0 | No material change; small sample |
| `GET /api/prospects` | 21.6 | 7.2 | Batched evidence query |
| `GET /api/logs` | 14.5 | 8.2 | Reduced repeat requests on navigation |
| `GET /api/dashboard` | Not present | 5.0 | Four after samples: 6.5, 4.0, 3.7, 6.1 ms |
| Business generation | >360,000 ms and interrupted | 5,918 model (final acceptance); earlier 6,884 model / 6,900 API / 6,908 client | Real local `qwen3:4b`; isolated synthetic profile; saved fields matched exactly |

The profile generation improvement followed both a request configuration correction and lower token/thinking work. The baseline attempt was interrupted after six minutes and is only a lower bound; hardware/model load differed, so do not interpret this as a controlled benchmark.

## Verification

- Meridian focused tests: **15 passed**.
- Full repository suite: **3,845 passed, 224 skipped, 2 failed** in 554.79 seconds; final focused Meridian tests passed after subsequent Meridian-only changes. Both failures were existing symlink tests blocked before application behavior by Windows `WinError 1314` (the environment does not grant symlink privilege). All other tests passed.
- `compileall` succeeded for Meridian and its tests.
- Local offline acceptance completed all eight workflow types with real local Qwen3 and embedding verification; report: OFFLINE_ACCEPTANCE_RESULTS.md. Full OS-level disconnected acceptance remains NOT VERIFIED.
- `git diff --check` and Python compilation passed after the final implementation changes.

A later schema-constrained problem-statement request returned the required JSON list in 5,431 ms; a real personalized-email check returned a source-based draft in 8,751 ms without an invented percentage claim.

## Limits

The after API timings came from a temporary database and a warm in-process test client, not a browser automation benchmark. The initial status check remains bounded by local Ollama responsiveness. Public research and business discovery still require an explicit online action. The single-worker inference policy limits concurrent model work to one request to protect memory and keep the dashboard responsive.
