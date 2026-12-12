# Meridian Architecture

Meridian is a local-first sales intelligence dashboard. The standalone product surface is served from meridian/web and does not expose Sellbird's developer dashboard.

## Components and data flow

- **Browser:** index.html, app.css, and app.js implement navigation, company/product selection, forms, evidence review, and structured workflow results. Requests use the FastAPI JSON API and carry the selected company in X-Company-ID.
- **API:** meridian/api.py validates requests and company/product/prospect ownership. Long local inference runs off the async event loop through the inference service.
- **Persistence:** meridian/db.py stores Meridian state in SQLite, enables WAL and a busy timeout, and creates indexes. Schema changes are additive. The default application database is data/meridian.db; discovery state uses data/meridian_discovery.db. Both paths can be overridden with environment variables. Sellbird uses its separate database.
- **Text generation:** meridian/inference.py calls only the configured local Ollama HTTP service (default loopback) with the selected model (qwen3:4b by default). Expensive generation is concurrency-limited and bounded by timeouts; there is no hosted-model fallback.
- **Embeddings:** Sentence Transformers loads the configured local embedding model and caches weights locally. Initial package/model downloads need internet; cached use can be offline.
- **Public data:** Business discovery uses the existing OpenStreetMap-backed Sellbird discovery code. Website research uses a public-HTTP client, respects robots.txt, restricts destinations to public HTTP(S) hosts, limits page size, and stores the source URL, title, excerpt, time, and verification state.

## Eight workflows

1. Business profile generation reads saved company fields and persists the latest successful profile and generation metadata.
2. Product ICP generation reads a product's saved context and saves the result against that product.
3. Prospect research summarizes stored evidence; fresh website collection is a separate network operation.
4. Buying-signal classification requires supporting evidence and does not create a signal when none is supported.
5. Problem statements are grounded in saved evidence and are shown as hypotheses.
6. Personalized email generation uses the selected product, prospect, and available evidence; it creates a draft and does not send it.
7. Prospect scoring uses a deterministic, explainable rubric rather than a model prediction.
8. Reply classification uses local inference and displays its classification, explanation, and confidence estimate.

## Isolation and security boundaries

Each company owns its business profile and products. Products own their ICPs; prospects belong to products; evidence and analyses are associated with the relevant prospect/product/company. The API checks these relationships at request time. Company deletion requires explicit confirmation and applies scoped referential rules.

The dashboard binds to loopback by default. Fresh website research and OpenStreetMap discovery require network access and are unavailable offline; saved evidence can still be analyzed locally. Ollama accepts only a credential-free loopback URL. Busy/unavailable local AI requests enter a company-scoped SQLite queue and can be explicitly retried after Ollama recovers; no cloud provider is configured.
