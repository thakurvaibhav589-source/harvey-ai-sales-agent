# Meridian Hardware Requirements

## Verified hardware and model on the acceptance host

At inspection on 12 December 2026, Windows reported 15.6 GB system RAM (2.6 GB available at that moment), Intel i5-13420H, 12 logical CPU cores, NVIDIA GeForce RTX 3050 A Laptop GPU, 4,094 MiB VRAM. The app uses psutil for total/available RAM, OS CPU identification/core count, and `nvidia-smi` for NVIDIA model/VRAM. It does not currently detect every AMD/Intel accelerator; ?not detected? is not proof no GPU exists.

Installed Ollama 0.40.22 and `qwen3:4b` (2.5 GB Q4_K_M, digest prefix `359d7dd4bcda`) were verified. The model is loaded on demand and Ollama decides CPU/GPU layer offload. RTX 3050 is not mandatory: Ollama can run on CPU and use system RAM. The local model tag worked on this laptop, but available memory was low and generation speed is workload/load dependent. See measured per-task runs in `OFFLINE_ACCEPTANCE_RESULTS.md`. Do not treat them as guarantees.

## Practical starting configurations

| Class | Practical starting hardware | Suggested model | Trade-offs / verification |
|---|---|---|---|
| Standard laptop, CPU-only or integrated graphics | 16 GB RAM and a recent 4+ core CPU; keep several GB free | `qwen3:4b` Q4_K_M if memory permits; use `qwen3:1.7b` if memory pressure is high | CPU inference is supported but can be slower. Dedicated GPU is optional. Only 4B was tested here. |
| Constrained laptop | 8?12 GB RAM, CPU | `qwen3:1.7b` or `qwen3:0.6b` | Lower memory needs and likely lower output quality; neither recommendation was benchmarked in this audit. |
| Higher-performance workstation | 32 GB+ RAM; 8 GB+ VRAM can help with quantized 4B/8B workloads; more VRAM is needed for larger model weights/context | `qwen3:8b` only after checking the exact quantized model size and Ollama's reported VRAM/offload | Not tested here. Qwen3 8B Q4 distribution is several GB; GPU memory must also hold runtime/KV cache. CPU/RAM operation remains possible with slower throughput. |

Do not estimate GPU memory from parameter count alone. Quantization, context length/KV cache, runtime buffers, and other GPU use affect peak memory. As a practical check, use the downloaded tag's size, keep RAM headroom, and inspect Ollama's process/offload diagnostics before selecting a larger tag. The dashboard model suggestion is advisory; Meridian does not change the model automatically.

## Setup and offline readiness

Initial Ollama and embedding downloads require internet and disk space. After setup, verify `ollama list` includes the intended tag and Local AI & Logs reports the Sentence Transformers package/weights cached. Run the complete offline procedure in `OFFLINE_ACCEPTANCE_TEST.md` before presenting an offline-capability claim. Fresh OSM discovery and website research still require a network connection.
