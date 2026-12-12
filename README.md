# Harvey AI Sales Agent

**Harvey AI Sales Agent is the submitted project; Meridian is its user-facing local-first, multi-product AI sales intelligence application layer.** It takes you from business context and product-specific customer profiles through prospect discovery, sourced research, explainable prioritization, tailored outreach, and reply classification. The standalone Meridian dashboard opens directly in your browser; it does not expose Sellbird's developer UI or API documentation.

## Start the Harvey AI Sales Agent (Meridian) dashboard

Requirements: Python 3.11+, [Ollama](https://ollama.com/download), and internet access for the initial package/model downloads and optional public business research.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[local-ai]"
ollama pull qwen3:4b
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
python -m meridian.cli
```

`python -m meridian.cli` opens the application at <http://127.0.0.1:8765/>. It listens on localhost only. To start without launching a browser, use `python -m meridian.cli --no-browser`. On macOS/Linux, use `.venv/bin/activate` and the same Python commands.

Meridian's model service accepts only a local Ollama URL. It preflights service and model availability, uses bounded retry for transient local connection failures, and never falls back to a hosted LLM. The app records model, task, duration, provider, retry count and failure state. A missing service or model returns an error. Public web research and OpenStreetMap discovery are separate network operations; they are not represented as offline model work.

The default `qwen3:4b` model is declared Apache-2.0 by its official model card and Ollama registry. On a 12 GB RAM laptop with 4 GB VRAM, Ollama can offload model layers to system RAM/CPU; Meridian recommends the 4B quantized tag for 12–23 GB RAM. Confirm the recommendation in Local AI & logs before pulling the model.

## Workflow

1. Save known business information.
2. Configure two or more products, each with independent value, industries, and problems solved.
3. Generate and review an ICP for each product.
4. Discover public business listings, add prospects, or import a CSV with `name`, `company`, and `product_id` columns.
5. Research a supplied company website or attach an existing source excerpt. Research keeps its URL and verification status. The Synthesize saved research action uses stored excerpts only and works offline.
6. Review buying signals and potential problems, calculate an explainable deterministic score, and draft product-specific outreach.
7. Classify a sample reply and review the local execution history.

Meridian never claims a prospect fact without evidence. Automatically collected and user-entered evidence remains marked unverified until a person reviews it. Emails are drafts; sending is not enabled in Meridian's product flow.

## Configuration

Copy `.env.example` to `.env` if you need settings. Meridian uses `MERIDIAN_OLLAMA_URL`, `MERIDIAN_MODEL`, `MERIDIAN_DATABASE`, `MERIDIAN_MODEL_TIMEOUT`, `MERIDIAN_MODEL_RETRIES`, `MERIDIAN_RETRY_BACKOFF`, `MERIDIAN_DISCOVERY_DATABASE`, `MERIDIAN_EMBEDDING_MODEL`, and `MERIDIAN_OFFLINE`. The default database is the separate `data/meridian.db`; Sellbird's existing `data/sellbird.db` is not used or migrated by the Meridian launcher. Model and embedding weights are downloaded once and run locally afterwards.

## Submission documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Testing and verification](docs/TESTING.md)
- [Demo script](docs/DEMO_SCRIPT.md)
- [Costs and dependencies](docs/COST_AND_DEPENDENCIES.md)
- [Model and dependency license inventory](MODEL_AND_DEPENDENCY_LICENSES.md)
- [Hardware guide](HARDWARE_REQUIREMENTS.md)
- [Offline acceptance procedure](OFFLINE_ACCEPTANCE_TEST.md)
- [Latest offline acceptance results](OFFLINE_ACCEPTANCE_RESULTS.md)

## Demo Video

[Watch Project Demo](https://drive.google.com/file/d/1f6kIJonnmq26D0t19WJ2lMIru5-Al0JZ/view?usp=drive_link)

## Project identity and attribution

Harvey AI Sales Agent is the submission and repository identity. Meridian is the independent product layer and the actual local dashboard included in this Harvey starting repository; its Python package, launcher, settings, database names, and UI intentionally retain the `meridian` name. It reuses the repository's public-network-safe research transport, SQLite state machinery, and OpenStreetMap discovery code where useful. The existing `sellbird/`, `harvey/`, `LICENSE`, `NOTICE`, and upstream docs remain in the checkout. The original upstream license applies to copied code; Meridian changes and additions are distributed within that licensing context. See [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md), [audit](AUDIT_REPORT.md), [model and dependency licenses](MODEL_AND_DEPENDENCY_LICENSES.md), [hardware guide](HARDWARE_REQUIREMENTS.md), and the [offline acceptance procedure](OFFLINE_ACCEPTANCE_TEST.md).

The upstream project retains its existing recommended-service links for Sellbird users. Meridian does not require these services:

- Mailbox warmup: [TrulyInbox](https://trulyinbox.com/?via=sellbird) (affiliate link).
- Address verification: [Reoon](https://www.reoon.com/email-verifier/) and [ZeroBounce](https://www.zerobounce.net/members/signup).
- Optional upstream discovery/contact services: [DataForSEO](https://app.dataforseo.com/register) and [Hunter](https://hunter.io/users/sign_up).

TrulyInbox links in this project are affiliate links: the maintainer may earn a commission, at no extra cost to you.

## Quality status

The latest performance audit and before/after measurements are in [PERFORMANCE_AUDIT_REPORT.md](PERFORMANCE_AUDIT_REPORT.md); its pre-change capture is preserved in [PERFORMANCE_AUDIT_BASELINE.md](PERFORMANCE_AUDIT_BASELINE.md). Automated and local workflow results are recorded in [TEST_REPORT.md](TEST_REPORT.md) and [OFFLINE_ACCEPTANCE_RESULTS.md](OFFLINE_ACCEPTANCE_RESULTS.md). The current 8/8 local workflow run used a Python socket guard, but Windows denied OS firewall isolation; full disconnected acceptance remains unverified.

See [cost statement](COST_STATEMENT.md) for recurring inference costs, [technical documentation](docs/TECHNICAL_DOCUMENTATION.md), [license inventory](MODEL_AND_DEPENDENCY_LICENSES.md), and [hardware notes](HARDWARE_REQUIREMENTS.md).
