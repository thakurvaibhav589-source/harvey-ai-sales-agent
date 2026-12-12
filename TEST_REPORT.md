# Meridian Test and Verification Report

Report date: 13 December 2026. All checks ran in the standalone Meridian checkout unless explicitly identified as the user-supplied latest result.

## Automated tests

- Focused Meridian and discovery suites after queue/error-handling and acceptance updates: **212 passed in 46.02 seconds** (latest run). Python compilation passed for Meridian, its focused tests, and the offline acceptance runner.
- Full repository suite (latest submission result supplied for this review): **3,878 passed, 224 skipped, 0 failed**. This documentation review did not rerun the suite. An earlier 12 Dec run had two Windows symlink-privilege failures; that historical result is superseded by the latest supplied result.
- Python compilation passed for `meridian`, its focused tests, and the offline acceptance runner. `git diff --check` passed.
- Node and Playwright's bundled Chromium are unavailable. Installed Chrome was used for the final browser smoke test: all eight navigation sections, delayed company switching, refresh restoration, and desktop/mobile widths passed with no JavaScript errors. A local status request was cancelled by the deliberate full-page refresh.

## Local workflow validation and offline status

On 12 December 2026, `scripts/offline_acceptance.py` completed all **8/8 workflow types** with real local `qwen3:4b`; the deterministic prospect score, cached `sentence-transformers/all-MiniLM-L6-v2` embedding, temporary SQLite persistence, and product isolation checks passed. Per-workflow results, times, and genuine sanitized local endpoint/model log lines are in [OFFLINE_ACCEPTANCE_RESULTS.md](OFFLINE_ACCEPTANCE_RESULTS.md).

This run used a Python-level DNS/socket guard. The attempt to additionally block external egress with temporary Windows Defender Firewall rules scoped to the confirmed Meridian Python and Ollama executable paths was denied by Windows (`Access is denied`). Therefore full disconnected/offline acceptance is **NOT VERIFIED**; the 8/8 local functional run is not represented as an OS-level disconnected test. Fresh web research and OSM discovery are internet-dependent and excluded.

The acceptance runner uses only a temporary SQLite database and synthetic records. It does not touch the user's application database.

## Performance

The measured baseline and before/after values are documented in [PERFORMANCE_AUDIT_BASELINE.md](PERFORMANCE_AUDIT_BASELINE.md) and [PERFORMANCE_AUDIT_REPORT.md](PERFORMANCE_AUDIT_REPORT.md). A real saved-profile generation returned in 5.9–6.9 seconds in isolated runs versus a pre-change attempt that exceeded six minutes and did not complete. Status cache cold/warm and list/dashboard endpoint measurements are reported separately.

## Local application

Meridian's own `/` dashboard serves HTTP 200, the `/assets/app.js` asset is available, and `/api/dashboard` returns the initial dashboard snapshot. Developer API documentation remains disabled in this product app. The selected Ollama model is `qwen3:4b`, and the default inference endpoint is restricted to local loopback.

## Environment

The host has Ollama 0.40.22 with `qwen3:4b` installed, cached embedding package/weights, 15.6 GB RAM (2.6 GB available at inspection), 12 CPU logical cores, and an NVIDIA RTX 3050 Laptop GPU with 4,094 MiB VRAM. The user's persistent project database and `.env` file were not used by synthetic acceptance. No paid or hosted text-generation API was configured; the captured inference logs identify `http://127.0.0.1:11434` and `qwen3:4b`.

## Elevated Windows runner

`scripts/run_offline_acceptance.ps1` checks for Administrator before creating temporary, executable-scoped outbound rules. It wraps the existing genuine eight-workflow runner, verifies external blocking and local loopback Ollama access, and removes only its own rules in `finally`. This current session lacks firewall-administration permission (Windows previously returned `Access is denied`); the runner was invoked unelevated and correctly exited 5 before making changes. It was not executed as Administrator. Full disconnected acceptance remains NOT VERIFIED until an administrator runs it and the updated `OFFLINE_ACCEPTANCE_RESULTS.md` records active-rule evidence, eight workflow results, and successful cleanup.
