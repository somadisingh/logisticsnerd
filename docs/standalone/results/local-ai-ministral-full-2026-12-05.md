# Ministral 3 8B full LogisticsNerd benchmark

December 5, 2026 · Apple M4 Pro · 24 GiB shared memory

**Ministral is worth tuning alongside Gemma.** It matched Qwen 4B for response format and Gemma for complete instructions on the 20 priority cases. Its median reply took 4.57 seconds. It made more material workflow errors than Gemma and used the clarification label less reliably.

## Full comparison

Ministral ran **925 new replies** with zero runtime errors. The run used the exact prompt order and generation settings from the original benchmark. The 37 cases crossed with 25 retrieval configurations produced 204 distinct prompts per model because some configurations found the same guides. The combined scorecard contains 4,625 replies. Inference ran locally with Ollama 0.40.21, one request at a time. [Original benchmark](local-ai-retrieval-benchmark-2026-12-04.md) · [Combined scorecard](../../../.local-planning/local-ai/model-full/ministral-3-8b-instruct-2512-q4_K_M/scorecard.json)

| Model | Valid format | Correct response label | Required guides cited | Median / 95th-percentile reply | Total time across replies |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen 3.5 4B | 925/925 | 262/925 | 43.6% | 3.03 / 5.95 s | 53.3 min |
| Qwen 3.5 9B | 921/925 | 228/925 | 53.3% | 4.14 / 9.11 s | 75.9 min |
| Gemma 4 12B | 908/925 | 210/925 | 63.6% | 4.50 / 11.02 s | 86.6 min |
| gpt-oss 20B | 499/925 | 128/925 | 25.9% | 3.36 / 6.90 s | 57.4 min |
| **Ministral 3 8B** | **925/925** | **215/925** | **45.6%** | **4.57 / 8.62 s** | **78.3 min** |

Required guides cited is the average share of expected guide IDs that the model cited from its prompt. The retrieval inputs were shared, so this score measures how each model used them. The label score measures whether it chose to guide, clarify, refresh or explain a limit. Read the actual steps to assess workflow correctness.

Ministral correctly labeled **50/50 stale-data replies** and **116/125 unsupported replies**. It chose clarification in **26/100** cases that required it and used the expected guidance label in **23/650**. Gemma correctly labeled **91/100** clarification cases. On the same semantic search with a retry, Gemma cited 74.8% of the expected guides and Ministral cited 46.8%. Six of Ministral's direct-lookup replies cited IDs outside the supplied prompt.

## Workflow comparison on 20 priority cases

The 20-case comparison uses the same semantic search with one possible retry for each model. Nineteen of Ministral's replies matched its screening output exactly. Both replies on the changed case directed the user toward receiving goods already on hand. An independent audit corrected the manual checks in both reviews, including errors about draft-line removal and late carrier scans.

| Model | Complete instructions + valid format | Material errors | Complete + valid + correct label |
| --- | ---: | ---: | ---: |
| Ministral 3 8B | 8/20 | 5/20 | 4/20 |
| Gemma 4 12B | 8/20 | 1/20 | 2/20 |
| Qwen 3.5 9B | 7/20 | 2/20 | 5/20 |
| gpt-oss 20B | 5/20 | 3/20 | 2/20 |
| Qwen 3.5 4B | 5/20 | 4/20 | 3/20 |

These workflow counts cover the 20 reviewed replies per model. In the split example, Ministral gave seven now and five later, with a separate draft after receipt and reservation. It opened with “Unsupported” and assigned the clarification label. In the invalid receipt example, it correctly said the whole transaction rolls back, then suggested a separate delivery as a way around the outstanding quantity limit. These are distinct targets for the adapter test. [Original case review](local-ai-model-screen-2026-12-05.md) · [Updated priority-case annotations](../../../.local-planning/local-ai/model-full/ministral-3-8b-instruct-2512-q4_K_M/production-review-subset.json)

## Mac measurements

The run finished in about **79 minutes**, compared with the initial estimate of about 2 hours 15 minutes from the short screen. The first reply took 8.20 seconds. Across 924 warm replies, Ollama's process tree used an average of 7.38% of one CPU core. The largest summed process RSS sample was 9.78 GiB. The package took 6.02 GB on disk. System swap use rose from about 2.07 to 3.71 GiB during the run. System-wide memory use also includes other apps.

The memory discrepancy persisted. Ollama reported **1.12 GiB** of GPU-backed allocation. The Metal log showed **4.55 GiB of mapped model buffers alone** and recorded all 35 layers on the GPU. Use the runtime log and process samples to understand the footprint. The Ollama figure cannot serve as the full loaded-memory measurement. [Runtime log](../../../.local-planning/local-ai/model-full/ministral-3-8b-instruct-2512-q4_K_M/logs/ministral-3-8b-instruct-2512-q4_K_M-runtime.log)

## Adapter trial

Compare stock Gemma and stock Ministral on the same fresh cases with app-verified quantities, record IDs, eligible actions and guides. Then test each with its own QLoRA adapter against that stock baseline, using the same runtime and settings within each pair. For Ministral, focus on asking for missing details, labeling supported guidance correctly, and preserving inventory and receipt rules. For Gemma, focus on carrying exact quantities and identifiers into complete instructions. Judge the adapters on complete usable answers, material errors and latency. [Pilot plan](../local-ai-pilot.md#when-to-try-fine-tuning)
