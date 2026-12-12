# Meridian Performance Audit Baseline

Captured 11 December 2026 before performance code changes. Project root was verified as this checkout; remote remained `https://github.com/ethanplusai/harvey.git`. Measurements were read-only against the running dashboard except for one real business-profile generation executed with a temporary SQLite database seeded from the saved business profile. The generation test was interrupted at six minutes and did not touch the project's database.

## Measured environment

- Windows host: 15.6 GB RAM, 12 logical CPUs, NVIDIA GeForce RTX 3050 A Laptop GPU, 4,094 MiB VRAM.
- `/api/status` reported Ollama, `qwen3:4b`, and the cached Sentence Transformers model available.
- Ollama `/api/tags` listed `qwen3:4b` (2.497 GB on disk). `/api/ps` reported 3.535 GB model allocation, of which 2.264 GB was VRAM: 64.1% GPU / 35.9% CPU-side memory. Host available RAM during the capture was 0.9 GB; GPU utilization fluctuated (38% idle snapshot, 84% while the long generation was active).

## HTTP timings

Four sequential local GETs per endpoint, using a warm connection path. Values are milliseconds; median is the lower middle sample for four observations.

| Endpoint | HTTP status | Samples (ms) | Median (ms) |
|---|---:|---|---:|
| Ollama `/api/tags` | 200 | 172.1, 26.9, 14.3, 17.9 | 17.9 |
| Ollama `/api/ps` | 200 | 0.8, 0.6, 0.8, 0.5 | 0.6 |
| Meridian `/` | 200 | 15.2, 6.1, 3.7, 3.9 | 3.9 |
| Meridian `/api/status` | 200 | 771.1, 820.6, 812.4, 926.4 | 812.4 |
| Meridian `/api/business` | 200 | 10.9, 3.7, 3.2, 3.6 | 3.6 |
| Meridian `/api/products` | 200 | 5.5, 3.5, 3.4, 3.7 | 3.5 |
| Meridian `/api/prospects` | 200 | 23.5, 33.8, 21.6, 11.5 | 21.6 |
| Meridian `/api/logs` | 200 | 18.0, 14.5, 12.4, 16.2 | 14.5 |

The dashboard's initial JavaScript starts `loadStatus()` directly and also starts `load()`, which calls `loadStatus()` again. That creates two concurrent ~0.8-second status requests on every full load. Navigating to Local AI also refreshes status and logs each time. The frontend does not poll continuously.

`inference.status()` runs `nvidia-smi` synchronously on each status request and also calls Ollama `/api/tags`. `generate()` repeats this preflight before each LLM call. The measured GETs show the dominant dashboard-read delay is hardware/status probing, not SQLite or normal list endpoints.

## Generation baseline

A real `POST /api/business/generate` using the saved business profile was run through an isolated temporary Meridian database against local `qwen3:4b`. It remained active for over 360 seconds and was stopped before returning. This is a lower-bound latency, not a completed inference measurement. During the request GPU utilization reached 84%; model placement remained about 64% GPU / 36% CPU-side memory.

The running application's `/api/business` response contained nonblank values for all seven profile fields. Source inspection shows the Pydantic schema, PUT update, SQLite storage, GET decode, and JSON prompt construction all carry those fields. The missing/incorrect output issue is therefore not explained by a missing PUT or an empty database row. The baseline code returns raw model text without JSON schema validation, source-field reconciliation, or useful field-level diagnostics. Prompt and model-output validation are the remaining data-flow points to measure/fix.

## Code-derived concurrency and UI findings

- FastAPI synchronous path operations run in Starlette's worker pool rather than directly on the event loop, so one inference does not synchronously block the ASGI loop. However, inference has no dedicated concurrency limit and shares that pool with status/list requests; repeated long requests can exhaust workers and saturate Ollama/GPU/RAM.
- Business/profile/ICP/workflow POSTs have no common in-flight deduplication. Several frontend AI buttons stay enabled and expose no progress state, so double-clicking can create duplicate generations and persisted task rows.
- The shared Ollama request timeout is 240 seconds. Generation sends no `keep_alive`, `num_predict`, or task-specific output bound. Qwen3 thinking is not explicitly disabled for these routine structured tasks. Consequently token generation can dominate API latency; generation is persisted as completed only after the blocking call returns.
- Sentence Transformers is lazily initialized in a process-global variable, so sequential calls reuse it, but simultaneous first calls can each initialize the model because there is no load lock. Embedding work is synchronous and has no independent concurrency bound.
- `GET /api/prospects` performs one evidence query per prospect. Product/prospect/evidence indexes exist, but the evidence list is an N+1 query pattern. Each DB helper opens a new SQLite connection, uses a 10-second busy timeout, and does not enable WAL or an explicit write-serialization policy. Current small-list timing is low, but this pattern grows with prospect count.
- Landing page/static dashboard is fast (~4 ms after warmup). Slow reloads are attributable to duplicate status probing (~812 ms per request); section navigation is mostly local, except Local AI navigation explicitly refetches status and logs. Business generation is a separate model-latency issue, not a slow business PUT/GET.
