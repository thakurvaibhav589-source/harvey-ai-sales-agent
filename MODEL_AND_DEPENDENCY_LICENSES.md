# Meridian Model and Dependency Licenses

## Models and runtime

| Artifact | Exact identifier/distribution | Declared license | Authoritative evidence |
|---|---|---|---|
| Text-generation model | `Qwen/Qwen3-4B`; local Ollama `qwen3:4b`, digest prefix `359d7dd4bcda`, Q4_K_M, about 2.5 GB | Apache License 2.0 | [Qwen model card](https://huggingface.co/Qwen/Qwen3-4B) declares `apache-2.0`; [Ollama qwen3:4b tag](https://ollama.com/library/qwen3:4b) and its [registry license blob](https://registry.ollama.com/library/qwen3%3A4b/blobs/d18a5cc71b84) identify Apache License 2.0. Local `ollama show qwen3:4b` reported Apache License Version 2.0 and the installed tag digest/quantization above. |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` (cached locally) | Apache License 2.0 | [Model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and its [LICENSE file](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/main/LICENSE). |
| Inference runtime | Ollama 0.40.22, local desktop installation | MIT | [Ollama source license](https://github.com/ollama/ollama/blob/main/LICENSE). |

“Open weight” is not itself a license. These findings record the specific repositories/distribution declaring Apache-2.0; they are not a legal opinion about training data, third-party datasets, output rights, export controls, or every future model tag. Recheck the pinned manifest and notices before redistributing the downloaded quantization.

## Installed direct dependencies

Versions below are from the project `.venv`; license names come from installed distribution metadata and are checked against the linked upstream license/metadata. Conditional tray/image packages are platform-specific. The project does not have a fully hash-locked SBOM, so this is not an exhaustive audit of every transitive package.

| Distribution (installed version) | Exact declared license | Upstream license/metadata |
|---|---|---|
| PyYAML 6.0.4 | MIT License | [PyYAML](https://github.com/yaml/pyyaml/blob/main/LICENSE) |
| python-dotenv 1.2.4 | BSD 3-Clause License | [python-dotenv](https://github.com/theskumar/python-dotenv/blob/main/LICENSE) |
| HTTPX 0.29.0 | BSD 3-Clause License | [HTTPX](https://github.com/encode/httpx/blob/master/LICENSE.md) |
| Playwright 1.65.3 | Apache License 2.0 | [Playwright Python](https://github.com/microsoft/playwright-python/blob/main/LICENSE) |
| Beautiful Soup 4.15.0 | MIT License | [Beautiful Soup](https://bazaar.launchpad.net/~leonardr/beautifulsoup/bs4/view/head:/LICENSE) |
| dnspython 2.9.2 | ISC License | [dnspython](https://github.com/rthalley/dnspython/blob/master/LICENSE) |
| aiosmtplib 5.1.3 | MIT License | [aiosmtplib](https://github.com/cole/aiosmtplib/blob/main/LICENSE) |
| aiosqlite 0.22.1 | MIT License (confirmed from upstream license; package metadata omits a license identifier) | [aiosqlite](https://github.com/omnilib/aiosqlite/blob/main/LICENSE) |
| keyring 25.7.0 | MIT License | [keyring](https://github.com/jaraco/keyring/blob/main/LICENSE) |
| pystray 0.19.5 | GNU Lesser General Public License v3.0 | [pystray](https://github.com/moses-palmer/pystray/blob/master/COPYING) |
| Pillow 11.3.0 | MIT-CMU License | [Pillow](https://github.com/python-pillow/Pillow/blob/main/LICENSE) |
| Pydantic 2.14.4 | MIT License | [Pydantic](https://github.com/pydantic/pydantic/blob/main/LICENSE) |
| pytz 2026.6 | MIT License | [pytz](https://github.com/stub42/pytz/blob/master/LICENSE.txt) |
| FastAPI 0.166.0 | MIT License | [FastAPI](https://github.com/fastapi/fastapi/blob/master/LICENSE) |
| Uvicorn 0.56.0 | BSD 3-Clause License | [Uvicorn](https://github.com/encode/uvicorn/blob/master/LICENSE.md) |
| MCP 2.3.0 | MIT License | [MCP SDK](https://github.com/modelcontextprotocol/python-sdk/blob/main/LICENSE) |
| psutil 7.2.2 | BSD 3-Clause License | [psutil](https://github.com/giampaolo/psutil/blob/master/LICENSE) |
| Sentence Transformers 5.7.0 (optional local-ai extra) | Apache License 2.0 | [Sentence Transformers](https://github.com/huggingface/sentence-transformers/blob/main/LICENSE) |

### Important transitive model dependencies

- Transformers 5.27.0: Apache License 2.0 ([upstream license](https://github.com/huggingface/transformers/blob/main/LICENSE)).
- Hugging Face Hub 2.7.0: Apache License 2.0 ([upstream license](https://github.com/huggingface/huggingface_hub/blob/main/LICENSE)).
- PyTorch 2.15.0 distribution metadata declares a compound expression: `Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib`. It bundles third-party components under these different notices; consult the [PyTorch license and third-party notices](https://github.com/pytorch/pytorch/blob/main/LICENSE) for redistribution. This project-level summary is not a package-by-package notice replacement.

The `pyproject.toml` ranges permit dependency updates; there is no complete transitive lockfile. **Further confirmation required before a redistribution/release:** generate and review a full SBOM/license report for the exact shipping environment, including platform-specific wheels and all transitive notices; check the exact current Ollama model manifest at release time. No dependency is presented as ?open source? solely because its weights are accessible.

## Upstream code licenses and attribution

This checkout retains the upstream `LICENSE` and `NOTICE`. `pyproject.toml` declares AGPL-3.0-only for the Sellbird code; the NOTICE preserves MIT notices for Harvey 0.3.x and earlier code. Keep and comply with applicable notices. Model licenses do not replace these code licenses.
