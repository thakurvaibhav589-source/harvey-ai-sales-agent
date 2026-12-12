# Meridian Final Submission Checklist

EDXSO AI Engineer Intern Assignment 2 — Harvey AI Sales Agent.
Statuses: DONE = completed and evidenced; PENDING = not yet completed; NOT VERIFIED = cannot honestly be claimed.

## Application

| Item | Status | Evidence |
|------|--------|----------|
| Working local FastAPI dashboard | DONE | `/` returns HTTP 200; `/api/dashboard` returns snapshot; eight navigation sections verified |
| Local Ollama inference (`qwen3:4b`) | DONE | `/api/tags` HTTP 200; inference logs confirm `endpoint=http://127.0.0.1:11434 model=qwen3:4b` |
| SQLite persistence | DONE | `data/meridian.db`, separate from Sellbird DB; additive schema |
| Sentence Transformers embeddings | DONE | `all-MiniLM-L6-v2` cached; `offline_ready=true` |
| Multi-company and multi-product support | DONE | Product CRUD, product-keyed ICPs, prospect-product relationships |
| Eight required sales workflows | DONE (functional) | All eight completed with real local Qwen3 on synthetic data |

## Documentation

| Item | Status | Evidence |
|------|--------|----------|
| README with setup instructions | DONE | Prerequisites, Python env, Ollama, model download, startup |
| Architecture documentation | DONE | `docs/ARCHITECTURE.md` — components, data flow, eight workflows, isolation |
| Technical documentation | DONE | `docs/TECHNICAL_DOCUMENTATION.md` — API, DB, failure behavior, embeddings |
| Cost and dependencies statement | DONE | `COST_STATEMENT.md`, `docs/COST_AND_DEPENDENCIES.md` |
| Model and dependency license inventory | DONE | `MODEL_AND_DEPENDENCY_LICENSES.md` — exact model and dependency licences |
| Hardware requirements | DONE | `HARDWARE_REQUIREMENTS.md` — RAM/CPU/GPU, configurations, recommendations |
| Offline acceptance procedure | DONE | `OFFLINE_ACCEPTANCE_TEST.md` — scope, preparation, Windows isolation |
| Offline acceptance results | DONE | `OFFLINE_ACCEPTANCE_RESULTS.md` — dated results, per-workflow matrix |
| Test report | DONE | `TEST_REPORT.md` — automated tests, workflow validation, environment |
| Audit report | DONE | `AUDIT_REPORT.md` — requirement-to-code matrix |
| Performance audit reports | DONE | `PERFORMANCE_AUDIT_REPORT.md`, `PERFORMANCE_AUDIT_BASELINE.md` |
| Demo script | DONE | `docs/DEMO_SCRIPT.md` — 7–9 minute demo, 11 sections |
| Central test evidence | DONE | `TEST_EVIDENCE.md` — consolidated evidence |
| Submission checklist | DONE | This document |

## Testing Evidence

| Item | Status | Evidence |
|------|--------|----------|
| Focused tests: 212 passed | DONE | `TEST_REPORT.md`, `TEST_EVIDENCE.md` |
| Full suite: **3,878 passed, 224 skipped, 0 failed** | DONE | Latest result supplied for this review; no test run performed during documentation review |
| Eight workflow functional checks | DONE | `OFFLINE_ACCEPTANCE_RESULTS.md` — all PASS with real Qwen3 |
| Browser smoke test | DONE | Chrome, eight sections, no JS errors |
| Full OS-level disconnected acceptance | NOT VERIFIED | External probe returned `connected` despite verified outbound block rules; Windows Firewall enforcement not confirmed on this host |

## Deliverables

| Item | Status | Notes |
|------|--------|-------|
| GitHub repository | DONE | [harvey-ai-sales-agent](https://github.com/thakurvaibhav589-source/harvey-ai-sales-agent); current `origin` remote matches |
| Screen-recorded demo (5–10 min) | DONE | [Watch Project Demo](https://drive.google.com/file/d/1f6kIJonnmq26D0t19WJ2lMIru5-Al0JZ/view?usp=drive_link); also linked from `README.md` |
| Submission link | DONE | The GitHub repository is the single submission link; the demo is accessible through the README |
| Version consistency (GitHub ↔ demo) | NOT VERIFIED | The repository and demo link are available, but the recorded demo contents were not independently compared with the current repository state |

## Known Limitations (Honestly Disclosed)

1. Full OS-level disconnected acceptance is **NOT VERIFIED**. The Windows Firewall outbound block rules were created and verified active, yet the external socket probe still returned `connected`. All temporary rules were removed and profile states restored.
2. Live OSM discovery was not tested in the final review.
3. An earlier 12 Dec full-suite run had two Windows symlink-privilege failures (`WinError 1314`); the latest supplied result is clean.
4. Paid LLM API cost is $0, but local hardware, electricity, storage, and maintenance are not zero-cost.

## Sign-off

- Application code: Not modified during documentation preparation
- Database: Not modified
- Git remotes: `origin` is `https://github.com/thakurvaibhav589-source/harvey-ai-sales-agent`; `upstream` is `https://github.com/ethanplusai/harvey.git`
- No firewall changes made
- No unverified functionality claimed
