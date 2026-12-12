# Meridian Testing and Verification

Verification date: 12 December 2026. Test data for end-to-end runs was kept in isolated temporary SQLite databases; the persistent project database was not reset or used for destructive tests.

## Automated checks

- Focused command: python -m pytest tests/test_meridian.py tests/test_discover.py -q
- Latest focused result after the company-switch race fix: **212 passed in 40.79 seconds**.
- Python compilation: passed for meridian and tests.
- git diff --check: passed (Git printed only line-ending normalization notices).
- Full repository suite: the previously completed run reported **3,871 passed, 224 skipped, 2 failed**. The two failures were Windows symlink privilege failures (WinError 1314) in tests/test_connect.py::test_desktop_symlink_is_left_alone and tests/test_sending_mode.py::test_the_writer_keeps_a_symlinked_config_a_symlink. The full suite was not rerun after the final JavaScript-only change.

## Live local AI workflow check

A browser run used local Ollama qwen3:4b. The server and database were the temporary clone; Python DNS/socket calls and browser requests to external hosts were blocked for offline checks. Measured model durations vary by machine and warm/cold state.

| Workflow | Result | Measured duration |
|---|---|---:|
| Business profile | Saved for Nexora fixture; local Ollama | 17.9 s |
| Product ICP | Saved against Nexora product | 33.3 s |
| Saved-evidence research synthesis | Used one unverified example.com excerpt; no verified claims | 18.9 s |
| Buying signals | No supported signal; UI said so | 11.3 s |
| Problem statements | No evidence-backed problem; UI said so | 18.6 s |
| Personalized email | Rendered subject/body using selected fixture context | 14.6 s |
| Prospect scoring | Deterministic rubric; no LLM call | 0 ms |
| Reply classification | Local Ollama result with explanation/confidence | 4.3 s |

Fresh public website collection was exercised separately against https://example.com/ while network was available. The stored excerpt remained explicitly unverified. That does not establish offline fresh research. OSM was not exercised live in this final review; category mapping and provider-error cases are covered by tests.

## Browser checks

Chrome smoke checks exercised all eight navigation sections, company switching while an earlier company's profile request was delayed, selected-company restoration after refresh, and 1440px desktop / 390px mobile widths. No browser JavaScript errors occurred. One local status request was cancelled by the test's deliberate full-page refresh (net::ERR_ABORTED); it was a browser navigation cancellation, not an API error response. Earlier workflow browser checks recorded no failed API requests.

Business profile, ICP, research, buying signals, problems, email, scoring, and reply outputs were confirmed in the isolated database with the selected company/product/prospect associations. Research and outreach selections/results were directly checked after refresh.

## Limitations

- The complete suite's two symlink failures need a Windows environment with symlink privileges to verify cleanly.
- The full suite was not repeated after the final frontend change because the previous run took substantially longer; focused tests were rerun.
- Live OSM discovery was not tested in this final review.
- Website collection depends on a real public site, network access, robots.txt policy, and site availability. example.com is a QA target, not a prospect or customer.

## Current compliance evidence

See [TEST_REPORT.md](../TEST_REPORT.md), [offline method](../OFFLINE_ACCEPTANCE_TEST.md), and [dated offline results](../OFFLINE_ACCEPTANCE_RESULTS.md). The offline runner uses temporary synthetic data and requires true executable-scoped firewall isolation in addition to its process DNS/socket guard. The report lists all eight workflow outcomes individually; do not count the earlier online browser check or process guard by itself as a complete disconnected test. The full test suite has two Windows symlink-privilege failures documented in TEST_REPORT.md.
