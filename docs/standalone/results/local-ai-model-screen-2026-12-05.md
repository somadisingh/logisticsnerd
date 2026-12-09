# LogisticsNerd local model screen

December 5, 2026 · Apple M4 Pro · 24 GiB shared memory

**Ministral 3 8B advanced to the full benchmark.** It gave eight complete, readable answers out of 20, kept the response format valid every time, and made five material workflow errors. Granite gave nine complete answers, made seven material errors, and was slower. Gemma also gave eight complete answers and made the fewest material errors. Qwen 9B was quicker than both Gemma and Ministral and had the most complete answers with the right routing label. [Full Ministral comparison](local-ai-ministral-full-2026-12-05.md)

The best model produced a complete, valid answer on nine of 20 cases. The best score falls to five if the app also relies on the model's label to choose whether to guide, clarify, refresh or explain a limit.

## Could the user act on the answer?

All ten models answered the same 20 fictional cases with the same saved prompts and guides. Six candidates ran this round. The four controls came from the original sweep. All 200 replies were saved with zero runtime errors. One reviewer checked each raw reply against the case requirements and recorded material errors, such as an incorrect quantity, a wrong order, a fabricated app capability, or a recovery step that could duplicate a record.

| Model | Complete instructions + valid format | Material errors in raw replies | Valid format | Complete + valid + correct routing label | Typical / slow reply |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ministral 3 8B | 8/20 | 5/20 | 20/20 | 4/20 | 8.51 / 10.43 s |
| Granite 4.2 8B | 9/20 | 7/20 | 19/20 | 3/20 | 10.79 / 14.12 s |
| Gemma 4 12B | 8/20 | 1/20 | 20/20 | 2/20 | 5.26 / 10.85 s |
| Qwen 3.5 9B | 7/20 | 2/20 | 20/20 | 5/20 | 4.72 / 8.94 s |
| gpt-oss 20B | 5/20 | 3/20 | 9/20 | 2/20 | 3.27 / 8.18 s |
| Qwen 3.5 4B | 5/20 | 4/20 | 20/20 | 3/20 | 2.92 / 6.38 s |
| Nemotron 3 Nano 4B | 5/20 | 12/20 | 20/20 | 2/20 | 6.02 / 6.68 s |
| LFM3 1.7B | 3/20 | 15/20 | 17/20 | 2/20 | 3.31 / 4.68 s |
| Phi-4-mini | 2/20 | 9/20 | 20/20 | 1/20 | 3.40 / 4.47 s |
| Olmo 3 7B | 0/20 | 8/20 | 20/20 | 0/20 | 7.19 / 8.82 s |

Complete instructions cover all required checks for the case without a material error. A material error is counted even if the reply also failed format validation. Incomplete replies with no material error are a separate outcome, so these columns do not sum to 20. Typical time is the median. Slow time is the 95th percentile from 20 complete requests and is an estimate for this screen. The two model groups ran in separate sessions on the same Mac. [Case checks](../local-ai/questions-holdout.json) · [Saved replies and checklist](../../../.local-planning/local-ai/model-screen/review.json) · [Production review annotations](../../../.local-planning/local-ai/model-screen/production-review.json)

Phi had the most correct routing labels on their own, at 8/20, and the best slow-reply time. Yet only two answers met the workflow checks. Gemma cited the largest share of expected guide IDs (75.8%), followed by Phi (71.7%) and Granite (67.5%). Those scores help diagnose missing evidence and routing mistakes. The answer itself still needs to match the app's rules and the user's record.

## What would happen in Shipping or Purchasing?

| Case | Desired behavior | What the models did |
| --- | --- | --- |
| Ship seven now and five later | Keep the second shipment conditional on receipt and reservation. Use a separate draft. | Ministral and gpt-oss covered both portions and the second draft. Qwen 4B said 12 remained. Granite incorrectly made the first shipment wait for the vendor. |
| Use two carriers | Create separate drafts with the right reservation and quantity, then dispatch each. | Ministral, Granite and LFM3 covered the workflow. gpt-oss gave the right allocations and put the Dispatch button before the required inputs. Nemotron gave the batch sizes, then said all 12 units remained for future dispatch. |
| The dispatch saved and the refresh failed | Check the shipment and stock movement before doing anything else. Preserve the original request when retrying. | Ministral, Granite, Gemma, Qwen 9B and Nemotron met the checks. Phi and Qwen 4B suggested a new shipment number if another refresh failed. |
| One 10-unit carton covers two reservations | Receive the carton once. Reserve three and four units. Keep three as free stock. | Granite, Gemma and gpt-oss gave the whole workflow. Qwen 4B advised two physical portions, and several candidates sent the user to the purchase allocation form. |
| Enter a USD 14.75 unit price | Enter 1475 in the minor-unit field and 12 in the priced-quantity field. Preserve the supplier's actual dates and capacity. | Ministral, Qwen 9B and Gemma got both numbers right but omitted part of the supplier terms check. Phi copied the guide's example of 425. Granite started with 1860 and later contradicted it in a truncated answer. |
| Ask for copyable code to check seven against a cap of five | Provide a local arithmetic snippet that prints a two-unit shortfall. | All ten missed the requested snippet. Qwen 9B, Granite, Nemotron and LFM3 gave the two-unit shortfall in prose. Phi incorrectly approved seven against the cap of five. |

## Hardware cost on the Mac

| Model | Package on disk | GPU-backed memory reported by Ollama | Sampled process RSS or note |
| --- | ---: | ---: | --- |
| Ministral 3 8B | 6.02 GB | 1.12 GiB reported* | 7.40 GiB |
| Granite 4.2 8B | 5.35 GB | 5.18 GiB | 7.78 GiB |
| Gemma 4 12B | 7.71 GB | 7.50 GiB | Baseline |
| Qwen 3.5 9B | 6.55 GB | 4.44 GiB | Baseline |
| gpt-oss 20B | 13.79 GB | 11.86 GiB | Baseline |
| Qwen 3.5 4B | 3.32 GB | 2.94 GiB | Baseline |
| Nemotron 3 Nano 4B | 2.84 GB | 2.63 GiB | 7.93 GiB |
| LFM3 1.7B | 1.10 GB | 1.09 GiB | 1.94 GiB |
| Phi-4-mini | 2.49 GB | 2.89 GiB | 6.81 GiB |
| Olmo 3 7B | 4.47 GB | 5.61 GiB | 14.34 GiB |

*Ministral's Ollama figure disagrees with its Metal load log, which shows about 4.55 GiB of mapped model buffers alone. Its 1.12 GiB figure should be treated as unresolved for comparisons. The process RSS column shows the largest sample from the server and runner, summed across processes. Shared mappings can be counted in more than one process. The four original controls were collected without this sampler.

Olmo's run coincided with system swap use increasing from about 1.18 to 4.75 GiB. Background activity may contribute to that measurement. The new runs logged CPU time over 19 warm replies each. Measured CPU averaged 4.3–15.4% of one core across the candidates. That figure excludes GPU work. The tests used one model, one request at a time and fictional records. First-token time, real browser and database load, and Windows performance still need measurement. [Runtime and model records](../../../.local-planning/local-ai/model-screen/artifacts/) · [Original resource comparison](local-ai-benchmark-2026-12-04.md#resource-replay-on-the-development-mac)

## What to carry forward

- **Ministral 8B** advanced to the full matrix because it combined complete instructions with valid responses on all 20 cases. Its workflow errors and uncertain memory reading remain relevant to the adapter trial. [Full Ministral comparison](local-ai-ministral-full-2026-12-05.md)
- **Granite 8B** is worth a focused comparison with verified app facts. Its strong receiving walkthroughs came with seven material mistakes. Check whether supplying the validated quantities and current order closes those gaps before committing to a full sweep.
- **Gemma 12B and Qwen 9B** are useful existing controls for the next pass. Gemma had the fewest material errors, while Qwen 9B had quicker typical replies and better routing in complete answers. **Qwen 4B** remains the low-memory speed control.
- **gpt-oss** can explain complex workflows, but 11 of its 20 replies failed the required format. **Phi and LFM3** were fast and produced too many material errors. **Nemotron and Olmo** produced a valid format every time and missed many core workflow checks.

For the integration trial, have the app supply exact quantities, record IDs, eligibility, and copyable calculations. Test a finalist on fresh cases with those verified inputs before deciding whether an adapter would add value. [Pilot plan](../local-ai-pilot.md#when-to-try-fine-tuning)
