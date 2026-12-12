# Cost and Dependencies

## Inference model

- Text generation uses local Ollama with qwen3:4b by default. The application code has no paid LLM API integration and no cloud inference fallback.
- Sentence Transformers provides local embeddings using the configured model (default sentence-transformers/all-MiniLM-L6-v2).
- Python libraries and model weights are installed/downloaded locally. Initial setup requires internet access; cached model use can continue offline.
- Public website research and OpenStreetMap discovery require network access. These are data collection operations, not cloud LLM inference.

## Costs and hardware

The application contains no paid LLM API client or cloud fallback; local inference logs and the local workflow matrix are the evidence for the recorded execution. Full disconnected acceptance remains unverified; see the limitations in the results file. A local `provider=ollama endpoint=http://127.0.0.1:11434 model=qwen3:4b` line proves the app request target. This supports $0 paid LLM inference for that run, not zero operating cost. Local runtime uses the machine's electricity, storage, and maintenance. No exact monetary estimate is made because it depends on usage, hardware, electricity tariff, and future maintenance.

The measured machine was a Windows laptop with an optional RTX 3050 4 GB GPU and approximately 15.6 GB RAM (2.6 GB free during hardware inspection). The 4B model ran locally, with per-task latency ranging from about 4 to 33 seconds in the recorded workflow check. Results depend on hardware load, model warmth, prompt length, and Ollama configuration. No larger model is required or silently selected.

## Main runtime dependencies

- Python 3.11 or later
- FastAPI and Uvicorn for the local app/API
- SQLite (Python standard library) for persistence
- Ollama plus the locally pulled qwen3:4b model
- sentence-transformers and its model for embedding workflows
- httpx, BeautifulSoup, and the existing public HTTP/discovery helpers for optional public research

See pyproject.toml, requirements.txt, MODEL_AND_DEPENDENCY_LICENSES.md, and HARDWARE_REQUIREMENTS.md for declared versions and attribution/licensing notes.

## Offline availability

After dependencies and weights are installed, saved business/product/prospect data, local inference, saved-evidence synthesis, deterministic scoring, and reply classification can operate without fresh web access. Fresh site collection and OpenStreetMap search cannot return fresh results offline. If Ollama is busy or unavailable, the app persists a local task for explicit retry; non-transient failures remain clear errors. Meridian does not forward prompts to another provider.
