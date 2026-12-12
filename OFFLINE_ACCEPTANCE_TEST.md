# Meridian Offline Acceptance Test

## Scope and network boundary

This acceptance exercises the eight required workflows against a temporary SQLite database using real local Qwen3 inference and cached local embeddings. Fresh public website research and OSM discovery are network-dependent and are not run offline; saved-evidence synthesis is tested with evidence already stored in the temporary database.

The runner itself blocks every non-loopback DNS lookup and socket connection. A full acceptance pass for this submission additionally runs Python and the Ollama service under temporary Windows Defender Firewall outbound block rules scoped to those exact executables, excluding IPv4 loopback (the app talks to Ollama at `127.0.0.1`). It probes the loopback Ollama endpoint and an external IP while those rules are active. The rules must be removed in a `finally` block. This is OS firewall isolation of the inference/test executables, not a claim that every application on the host lost internet access. Do not count the process guard alone, a DNS check, or an online run as proof of network-disconnected execution.

## Preparation (online)

1. Install Python 3.11+, project dependencies, and Ollama.
2. In the checkout run `python -m pip install -e ".[dev,local-ai]"`.
3. Start Ollama and run `ollama pull qwen3:4b`.
4. Cache embeddings with `python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"`.
5. Confirm `ollama list` includes the selected model and Local AI & Logs reports local Ollama plus cached embedding weights.
6. Stop any Meridian activity that could initiate online research. The automated runner uses synthetic records in a disposable temporary database; it never resets the user's database.

## Administrator-executed Windows isolation

The reproducible runner is `scripts/run_offline_acceptance.ps1`. It stops before changes unless PowerShell is elevated. From **Windows PowerShell started with Run as administrator**, execute:

```powershell
Set-Location 'C:\Users\vaibh\OneDrive\Desktop\EDXSO_Harvey_AI_Sales_Agent'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\scripts\run_offline_acceptance.ps1' -TemporarilyEnableActiveFirewallProfile
```

It checks every connected network category against its effective Windows Firewall profile and refuses to proceed if an active profile is disabled unless the explicit `-TemporarilyEnableActiveFirewallProfile` switch is supplied. With that switch, it records and temporarily enables only disabled profiles used by active network connections, then restores each original `Enabled` state in `finally`. It never changes firewall profiles silently. It verifies the exact `.venv\Scripts\python.exe`, running Ollama executable paths, Qwen3 4B availability, cached embeddings, and local loopback API before isolation. It also enumerates running Meridian processes and refuses if any use an executable outside the narrow rule list; it does not kill processes or add broad rules for shared interpreters. It creates unique outbound-only rules for the verified paths, blocking external IPv4/IPv6 ranges while excluding `127.0.0.0/8` and `::1`. A direct socket probe through the rule-scoped Python must fail to reach `1.1.1.1:443`, while a loopback Ollama tags request must return HTTP 200. No workflow starts unless both checks pass and the effective active profiles remain enabled. Without the switch, disabled active profiles cause a safe preflight exit before any rules or settings change. It then invokes the existing `scripts/offline_acceptance.py` without changing its routes or test payloads. The Python runner uses temporary synthetic SQLite databases; it does not reset or open the production database. Hugging Face and Transformers offline flags prevent model-download fallback.

The PowerShell runner removes only rules created by its run in `finally`, verifies their absence, and records paths, rule names, probe results, timestamps, per-workflow outcomes, model/endpoint logs, and cleanup status in `OFFLINE_ACCEPTANCE_RESULTS.md`. It never disables firewall profiles or changes inbound or unrelated rules. If cleanup fails, the report and console name the rule(s) needing inspection.

The eight workflow checks are business profile, product ICP, saved-evidence research synthesis, buying signals, problem statements, personalized email, deterministic prospect scoring, and reply classification. Fresh public website research and OSM discovery are network-dependent and intentionally excluded. The persistent local AI queue has explicit user-triggered retry; it is not an automatic worker.

The app's persistent deferred queue stores unavailable/busy local AI tasks in SQLite. A user can retry a queued task from Local AI & Logs after starting Ollama; retries increment attempts and retain state across refresh/restart. This queue has an explicit user-triggered retry, not an automatic worker.

See `OFFLINE_ACCEPTANCE_RESULTS.md` for the latest dated execution. Historical runs using only process-level DNS/socket guards are not full disconnected acceptance.
