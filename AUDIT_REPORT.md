# Repository and Assignment Audit

## Repository identity and preservation

The cloned remote is `https://github.com/ethanplusai/harvey.git`. The checked-out code identifies itself as **Sellbird**, the successor/renamed product to Harvey: the README says â€œHarvey is now Sellbird,â€ `pyproject.toml` packages `sellbird` and the compatibility `harvey` command, and `sellbird/dashboard.py` titles the legacy app â€œSellbird Dashboard.â€ This is the requested assignment starting repository, but its existing brand and experience are not Meridian. The original `LICENSE`, `NOTICE`, Harvey compatibility package, Sellbird modules, and upstream functionality are retained. Meridian runs as its own FastAPI app and SQLite database.

## Existing architecture traced

- **Backend:** Python 3.11+, FastAPI dashboard in `sellbird/dashboard.py`, CLI/heartbeat pipeline in `sellbird/main.py`, modular agents in `sellbird/agents/`, connectors and collectors in `sellbird/integrations/` and `sellbird/collectors/`.
- **Frontend:** A comprehensive local HTML/CSS/JS dashboard in `sellbird/web/`, backed by numerous authenticated FastAPI endpoints. It is Sellbird-branded and is not Meridian's final UI.
- **Persistence:** `sellbird/state.py` defines append-only SQLite schema migrations and `StateManager`; `sellbird/storage.py` supplies SQLite and pluggable storage locators. It persists companies, contacts, campaigns, conversations, outbox, evidence-like observations, runs, suppression and consent records.
- **Research:** `sellbird/collectors/discover.py` provides OpenStreetMap and optional paid providers. `sellbird/public_http.py` validates public IP destinations on each request and disables environment proxies. `sellbird/collectors/profile.py` researches company sites and buying signals.
- **AI:** `sellbird/brain.py` routes to Claude CLI or Codex CLI (`BRAIN_PROVIDERS` in `sellbird/config.py`); the config validator rejects Ollama. Thus the existing runtime is not local inference and cannot satisfy the assignment unchanged. Meridian introduces an independent localhost-only Ollama inference boundary.
- **Products and ICP:** upstream Pydantic configuration models (`ProductConfig`, `ICPConfig` in `sellbird/config.py`) model a single configured product/ICP. Meridian adds product rows and product-keyed ICPs in its own database.
- **Tests and licenses:** upstream has a large pytest suite in `tests/`; package dependencies live in `pyproject.toml` and `requirements.txt`. The repository declares AGPL-3.0-only for current Sellbird versions and retains earlier Harvey MIT notices in `NOTICE`.

## Requirement-to-code matrix

Status refers to Meridian implementation after this audit; test evidence is in `TEST_REPORT.md`.

| Requirement | Status | Existing/updating code | Remaining / verification |
|---|---|---|---|
| A. Local inference architecture | Implemented in Meridian | `meridian/inference.py` is the sole generation boundary; APIs call it | Verified through real offline acceptance on local Qwen3 and contract tests |
| B. Ollama integration | Implemented | `/api/tags` health and schema-constrained `/api/chat` requests to loopback only | Real local Qwen3 inference and embeddings passed offline acceptance |
| C. Qwen3/licensed model | Implemented, runtime unverified | Default `qwen3:4b`; license evidence in `MODEL_AND_DEPENDENCY_LICENSES.md` | Pull and execute locally for live proof |
| D. SQLite persistence | Implemented | Additive `meridian/db.py`; default `data/meridian.db`, distinct from Sellbird DB | Persistence and startup tests |
| E. Sentence Transformers embeddings | Partially implemented | Optional local embedding endpoint in `meridian/inference.py` | Local embedding generated successfully from cached Sentence Transformers weights |
| F. Hardware detection | Implemented | `meridian/inference.py` reports RAM, CPU threads, NVIDIA GPU/memory when available | API contract test; hardware values depend on host |
| G. Model recommendations | Implemented | RAM-based 4B/8B guidance returned by hardware API | Documented; heuristics are estimates, not benchmarked on this host |
| H. Ollama failure handling | Implemented | Visible 503, error/task row, retry by repeating workflow; no fallback | Test unavailable endpoint and status |
| I. Multi-product configuration | Implemented | Product CRUD, distinct product IDs and prospect relationship | Test distinct products and context mismatch |
| J. Business profile | Implemented | Save business facts and locally generate structured profile | Real local generation passed; saved factual fields are grounded by API normalization |
| K. Product-specific ICP | Implemented | ICP route and persisted ICP keyed by product | Real local generation, product-keyed persistence, and separate product IDs passed |
| L. Prospect discovery/research | Partially implemented | CSV/manual CRUD; reuses OSM discovery and public-safe research; evidence table keeps source/verification | OSM/research need network; automated contact-finding is not implemented in Meridian UI |
| M. Buying signals | Implemented | Ollama workflow receives only selected product, prospect and attached evidence | Real local generation with stored-source verification |
| N. Problem statements | Implemented | Grounded, evidence-referencing local workflow | Real local generation with stored-source verification |
| O. Prospect scoring | Implemented | Deterministic rubric with component weights and evidence/match explanation | API test; score rubric disclosure in Technical Documentation |
| P. Personalized email | Implemented | Local workflow constrained to selected product/evidence; persisted execution | Real local draft generation, evidence filtering, and unsupported-claim cleanup, no send integration in Meridian UI |
| Q. Reply classification | Implemented | Local workflow outputs label, rationale and confidence prompt | Real local generation passed offline acceptance |
| R. Dashboard integration | Implemented as standalone application | `meridian/main.py`, `meridian/web/*`; product-oriented nav and forms call Meridian APIs | Startup/API response and frontend asset checks |
| S. Offline acceptance | Partially implemented | Offline procedure and smoke-test suite documented | Passed: eight workflows and local embeddings with non-loopback DNS/socket blocked. Executable-scoped OS firewall isolation runner remains NOT VERIFIED: external probe returned connected despite verified temporary outbound block rules; Windows Firewall outbound rule enforcement not confirmed on this host. |
| T. Documentation and deliverables | Implemented | README, audit, technical, licenses, hardware, offline test, test report, env sample | Keep test report current after environment runs |

## Known implementation boundaries

Meridian has intentionally independent product/prospect/evidence tables plus a separate discovery database because the upstream prospects schema differs. It uses the mature Sellbird public HTTP safety layer and OSM discovery, but does not silently invoke the legacy Claude/Codex â€œBrain.â€ Meridian only creates outreach drafts; no email sending or mailbox connector is enabled from the Meridian UI. Fresh discovery and website research require a permitted network connection; stored records and local inference do not. Sentence Transformers and Ollama are separate local model packages and need an initial download.


## Performance and offline verification update (11 December 2026)

Meridian?s isolated performance audit is documented in `PERFORMANCE_AUDIT_REPORT.md`, with the original measurements preserved in `PERFORMANCE_AUDIT_BASELINE.md`. The final offline acceptance completed all eight workflows using local `qwen3:4b`, verified local embeddings and SQLite provenance, confirmed product ICP isolation, and rejected cross-product context. Source verification and email claims are grounded at the API boundary; details are recorded in `OFFLINE_ACCEPTANCE_RESULTS.md`. The final Meridian focused suite reports 15 passing tests. The complete repository run reported 3,845 passed, 224 skipped, and two Windows symlink-privilege failures (`WinError 1314`).
