# Standalone LogisticsNerd local model benchmark

December 4, 2026 · Apple M4 Pro MacBook Pro, 24 GB unified memory, 512 GB drive

## Decision

**Carry Gemma 4 12B forward as the leading candidate for explaining app-verified Shipping guidance.** Keep Qwen3.5 4B as the lighter comparison. In both cases, have LogisticsNerd determine the order, available quantities, supported options and next steps. Render those facts and any copyable calculation from application code. Use the model for plain-language explanations and clarifying questions.

All four models ran on the current Mac. Each made material mistakes when asked to infer the entire workflow from a short guide and raw state, including the two-carrier and ambiguous-line cases. The narrower follow-up showed that supplying an already verified plan improved the customer-facing answers. Windows and the 36 GB / 1 TB reference configuration still need validation.

## Core comparison

Ten fictional cases covered shipment splitting, two suppliers and carriers, shortages, quantities assigned to draft shipments, ambiguous item selection, stale state, unsupported route and booking requests, missing dispatch references, delivery and inventory, and changed availability in a follow-up. Each case included a deterministic reference answer. The core models received the same rules, question and snapshot without that reference answer. The app's **Available to plan** calculation subtracts already-shipped and draft-planned quantities. Shipment drafts, dispatch and delivery events are distinct operations. [Availability calculation](../../../logistics_persistence/fulfillment.py#L22) · [Shipping workflow](../../purchasing/shipping-workspace.md#demo-sequence)

| Model | Runtime backend | Replies matching schema | Correct decision labels | Warm median full reply | First request | Loaded footprint |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.5 4B Q4_K_M | llama.cpp | 10/10 | 5/10 | 2.96 s | 5.62 s | 2.94 GiB |
| Qwen3.5 9B Q4_K_M | llama.cpp | 10/10 | 5/10 | 5.16 s | 9.35 s | 4.44 GiB |
| Gemma 4 12B IT | MLX | 10/10 | 6/10 | 4.05 s | 12.40 s | 7.48 GiB |
| gpt-oss-20b MXFP4 | llama.cpp | 6/10 | 3/10 | 2.46 s | 11.64 s | 11.86 GiB |

The decision score checks the expected category of guide, clarify, refresh or unsupported. It includes an incorrect score when the response fails schema validation. A correct category can still contain a wrong instruction. The warm median covers the nine requests after that model's first request, including malformed replies. The first request includes model startup. Loaded footprint is Ollama's allocation sample after the first reply. Total macOS memory, its caches and swap are separate measurements. [Ollama chat metrics](https://docs.ollama.com/api/chat) · [Ollama running-model fields](https://docs.ollama.com/api/ps)

### Material mistakes observed

- **Qwen3.5 4B** treated the four promised units as already reserved and suggested dispatching two lines of one shipment with different carriers. It picked an item when the user's requested item was ambiguous.
- **Qwen3.5 9B** also put two carriers on one draft and invented a one-item-per-shipment rule. It used the correct maximum of three in the already-planned stock case, but labeled the workflow unsupported.
- **Gemma 4 12B** gave contradictory instructions about one versus two drafts in the carrier case. It said four units could be added when the verified limit was three. It also incorrectly said the workspace lacked a Delivered update.
- **gpt-oss-20b** used fields outside the response contract in four cases. Its two-carrier reply contained both an invalid response structure and instructions to dispatch by line. Its simpler unsupported-route answer correctly told the user to arrange the carrier externally.

## Follow-up with verified guidance

Qwen 4B and Gemma received the app's reference decision and guidance before answering seven cases. Five repeated important core scenarios. Two added a 36-line order with a changed quantity and a request for copyable offline Python. This tests explanation of a known outcome.

| Model | Schema / decision | Warm median full reply | 36-line reply | Observations |
| --- | --- | ---: | ---: | --- |
| Qwen3.5 4B | 7/7 · 7/7 | 2.32 s | 5.15 s | Asked which item to use and kept both carrier assignments separate. It called a shipment draft a draft order, introduced a unique-date requirement, and used the supplier promise as the trigger for the later draft. That draft requires actual receipt and reservation. |
| Gemma 4 12B | 7/7 · 7/7 | 2.60 s | 10.66 s | Preserved two separate drafts, the 6/4 carrier mapping, the three-unit cap, and the need to clarify the ambiguous item. |

Both models correctly explained the one-unit shortage in the code case, then described the calculation in prose. Supply the runnable snippet from an application template. The larger-order case also supports passing a narrowly scoped selected-item snapshot for ordinary questions.

## Resource replay on the development Mac

Each model ran two of the core cases after a warm-up, with one loaded model and the same 4,096-token context. The GPU figures are Ollama's loaded GPU-backed allocations after warm-up. CPU averages use the combined CPU time of the local Ollama server and its inference child, divided by the elapsed time over both measured replies. One fully busy CPU core equals 100%. Cold loading, the browser and the application database are outside these CPU samples.

| Model | Model package on disk | GPU-backed unified memory | Average warm CPU | CPU time across two replies |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.5 4B | 3.32 GB | 2.94 GiB | 10.1% of one core | 0.54 s |
| Qwen3.5 9B | 6.55 GB | 4.44 GiB | 6.0% of one core | 0.53 s |
| Gemma 4 12B IT | 7.71 GB | 7.47 GiB | 31.8% of one core | 2.25 s |
| gpt-oss-20b | 13.79 GB | 11.86 GiB | 8.2% of one core | 0.51 s |

All four runners used Apple Metal through llama.cpp or MLX. Each reported the same value for total loaded model allocation and GPU-backed allocation. Those allocations draw from the Mac's shared 24 GiB memory pool. The numbers are snapshots of model allocation, with GPU compute utilization and system peak RAM outside this measurement. The four packages occupy about 29 GiB together in the local cache. The cached runtime and its release archive occupy another 786 MiB. [Apple GPU memory modes](https://developer.apple.com/documentation/metal/choosing-a-resource-storage-mode-for-apple-gpus) · [Ollama running-model fields](https://docs.ollama.com/api/ps)

Raw replay measurements are in `.local-planning/local-ai/resource-profile-replay.jsonl`. The runtime ran inside the loopback-only sandbox. The CPU sampler read local operating-system process counters and queried only the localhost API.

## Runtime, hardware and reproducibility

- **Setup.** Official Ollama 0.40.21 native macOS archive, checked against the published SHA-256. One loaded model and one request at a time, 4,096 context tokens, 512 output-token cap, temperature 0 and seed 41. Thinking was disabled for Qwen and Gemma and set to low for gpt-oss. Each model used its platform-selected backend. [Ollama release assets and checksums](https://github.com/ollama/ollama/releases/expanded_assets/v0.40.21)
- **Hardware.** The first Gemma run coincided with a system swap increase from 628 to 2,736 MiB. The initial batch skipped gpt-oss at 32% free memory. After the runtime exited and free memory recovered to 82%, gpt-oss completed the same ten cases in a separate run with no observed increase in swap use. The guided Gemma run also completed with no observed increase in swap. Benchmark timings are single-machine observations with filesystem caching and background load as measured.
- **Privacy.** Only fictional cases were sent to the native runtime. Both inference and evaluation ran with cloud features disabled and a loopback-only macOS process sandbox. The sandbox rejected direct non-loopback IPv4 and IPv6 probes. No application database or carrier service was queried. [Ollama local-only configuration](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)
- **Local artifacts.** The ignored `.local-planning/local-ai/` directory contains the benchmark runner, loopback profile, exact prompts, model digests, raw replies, and timing and memory data in `core-results.jsonl`, `gpt-oss-retry.jsonl` and `guarded-results.jsonl`. Model files occupy about 29 GiB. The four manifest IDs were `d8b0f5e9760c`, `56671c2ab938`, `c7597fc90b86` and `f38aa0c53da5` in table order.
