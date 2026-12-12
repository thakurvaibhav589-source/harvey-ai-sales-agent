# Meridian Cost Statement

## Inference and application costs

- Meridian has no paid LLM API integration and no cloud inference fallback. Text generation uses the locally installed Ollama service and the local `qwen3:4b` model. Paid inference cost: **$0**.
- The selected Qwen3-4B and all-MiniLM-L6-v2 model repositories declare Apache-2.0. This is a license statement, not a guarantee about hardware, support or electricity costs.
- Ollama and the Python application run on the user's machine. Ongoing costs are local electricity, storage, and maintenance of the machine. No price is estimated here because it depends on the user's utility tariff and usage.
- Initial downloads require internet bandwidth and several GB of storage for the Ollama runtime, Qwen model, Python dependencies, embedding package and embedding weights. Model download is a one-time setup transfer unless the user changes models or clears cache.
- Public OpenStreetMap discovery and public website research use network connectivity; they do not call a paid LLM. Respect the upstream provider's policies and rate limits.
- Email sending, mailbox access, and paid contact-data enrichment are not part of the Meridian workflow.

## Verified execution status

A local workflow verification on 12 December 2026 used Ollama qwen3:4b and the cached local embedding model. All eight workflow types completed on isolated synthetic data; measured model-task times were 3.9?11.9 seconds per call in this run (two ICP calls took 6.7 and 6.8 seconds), while deterministic scoring took 36 ms. Captured sanitized logs show `provider=ollama endpoint=http://127.0.0.1:11434 model=qwen3:4b` for each generated task. The code enforces loopback-only Ollama and has no paid LLM client/cloud fallback; thus paid inference for this execution was $0.00. Windows denied the additional firewall setup, so this is not evidence of a complete disconnected acceptance. These are measured results for one host/load, not latency guarantees or a claim that power, hardware, storage, and maintenance are free.
