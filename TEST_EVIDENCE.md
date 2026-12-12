# Meridian Test Evidence

Consolidated test evidence for EDXSO AI Engineer Intern Assignment 2 — Harvey AI Sales Agent.
All results are dated and sourced from existing project reports. Nothing is fabricated.

## Automated Tests

| Suite | Result | Date | Notes |
|-------|--------|------|-------|
| Focused Meridian and discovery suites (`tests/test_meridian.py`, `tests/test_discover.py`) | 212 passed | 12 Dec 2026 | 46.02 seconds |
| Full repository suite (latest submission result) | **3,878 passed, 224 skipped, 0 failed** | 13 Dec 2026 | User-supplied latest result; no test run performed during this documentation review |
| Historical full-repository symlink failures | 2 failed | 12 Dec 2026 | Superseded historical run: Windows `WinError 1314` — account lacked symlink privilege |
| Python compilation | Passed | 12 Dec 2026 | Meridian, focused tests, offline acceptance runner |
| `git diff --check` | Passed | 12 Dec 2026 | Line-ending normalization notices only |

## Eight Required Sales Workflows — Local Functional Checks

All eight workflows completed with real local Ollama `qwen3:4b` inference on synthetic data in a temporary SQLite database. Python-level DNS/socket guard blocked non-loopback traffic. Per-workflow evidence is in `OFFLINE_ACCEPTANCE_RESULTS.md`.

| # | Workflow | Result | Model | Duration |
|---|----------|--------|-------|----------|
| 1 | Business profile generation | PASS | qwen3:4b | 14,061 ms |
| 2 | Product-specific ICP generation | PASS | qwen3:4b | 7,724 ms + 7,565 ms |
| 3 | Stored prospect research | PASS | qwen3:4b | 10,448 ms |
| 4 | Buying-signal classification | PASS | qwen3:4b | 8,817 ms |
| 5 | Problem statement generation | PASS | qwen3:4b | 4,785 ms |
| 6 | Personalized email generation | PASS | qwen3:4b | 10,092 ms |
| 7 | Deterministic prospect scoring | PASS | deterministic rubric | 41 ms |
| 8 | Reply classification | PASS | qwen3:4b | 4,464 ms |

**Important distinction:** These are functional checks using a Python process-level DNS/socket guard. They are NOT full OS-level disconnected acceptance.

## Local AI Verification

| Component | Status | Evidence |
|-----------|--------|----------|
| Ollama `qwen3:4b` | Available | `ollama list` includes `qwen3:4b`; `ollama show qwen3:4b` confirmed Q4_K_M |
| Ollama endpoint | `http://127.0.0.1:11434` | `/api/tags` returned HTTP 200; inference logs confirm endpoint |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` | Cached locally; `offline_ready=true` |
| Offline readiness | Both `offline_ready=true` | `MERIDIAN_OFFLINE=1`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` |
| Local inference logs | Sanitized | 8 log lines showing `provider=ollama endpoint=http://127.0.0.1:11434 model=qwen3:4b` |

## Browser Verification

| Check | Result | Notes |
|-------|--------|-------|
| Dashboard `/` | HTTP 200 | Local dashboard serves correctly |
| `/assets/app.js` | Available | Frontend asset loads |
| `/api/dashboard` | HTTP 200 | Initial dashboard snapshot |
| Eight navigation sections | Passed | All sections navigable |
| Company switching | Passed | Delayed company switch handled |
| Refresh restoration | Passed | Selected company restored after refresh |
| Desktop/mobile widths | Passed | 1440px and 390px tested |
| JavaScript errors | None | No console errors during smoke test |

## Offline Acceptance — Windows Firewall Isolation

| Check | Result | Notes |
|-------|--------|-------|
| Controlled PowerShell firewall diagnostic (`scripts/test_firewall_diagnostic.ps1`) | PASS | External connectivity blocked twice (TimedOut), Ollama loopback HTTP 200, temporary rule removed and verified absent |
| Full offline acceptance runner (`scripts/run_offline_acceptance.ps1`) | NOT VERIFIED | External probe returned `connected` despite verified executable-scoped outbound block rules. Windows Firewall outbound block rules were not enforced on this host. All three temporary rules were removed. Firewall profile states restored in `finally`. |
| Pre-existing `codex_sandbox_offline_block_outbound` rule | Not enforced | Blocks all non-loopback outbound from all programs, yet external connectivity succeeds |

## Known Limitations

- Full OS-level disconnected acceptance is **NOT VERIFIED**. The external probe returned `connected` despite verified temporary outbound block rules. This is an observed Windows Firewall engine behaviour on this host, not a claimed defect.
- An earlier 12 Dec full-suite run had two Windows symlink-privilege failures (`WinError 1314`); the latest supplied result is clean.
- Live OSM discovery was not tested in the final review.
- The earlier 12 Dec symlink-privilege failures are historical; the latest supplied full-suite result is clean.
- The demo video and GitHub repository submission are pending.

## Environment

| Item | Value |
|------|-------|
| OS | Windows |
| RAM | 15.6 GB (2.6 GB available at inspection) |
| CPU | 12 logical cores |
| GPU | NVIDIA RTX 3050 Laptop GPU, 4,094 MiB VRAM |
| Ollama | 0.40.22 |
| Model | `qwen3:4b` (Q4_K_M, ~2.5 GB) |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| Python | 3.11+ with `.venv` |
| Git origin | `https://github.com/ethanplusai/harvey.git` (unchanged) |

## What Is NOT Claimed

- Full disconnected/offline acceptance at the OS level is NOT claimed.
- Eight workflows executed under verified external network blocking is NOT claimed.
- Zero operating cost (electricity, storage, maintenance) is NOT claimed; only $0 paid LLM API inference cost is claimed.
