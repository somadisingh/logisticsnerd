# LogisticsNerd local AI benchmark

Completed December 5, 2026 · Apple M4 Pro MacBook Pro · 24 GB unified memory · 512 GB drive

## What we learned

**Qwen 3.5 4B was the quickest and easiest to run. Gemma 4 12B made the best use of the guides. gpt-oss 20B gave the most complete instructions in a small review, but often returned a reply the app could not read.** The four models showed different strengths. The choice of a model for the pilot and for fine-tuning stays open until the broader screen.

The main issue was getting a complete, usable answer. In one split-shipment test, the assistant needed to say that seven units could ship now and five must wait. One model supplied both quantities, one gave the wrong remainder, and two left the remainder out. LogisticsNerd can calculate the exact values and check which actions are available. The assistant can explain those results in plain language.

## What we tested

We ran **37 fictional LogisticsNerd cases through 25 ways of selecting guides**, for **925 replies from each model and 3,700 total**. Cases included split shipments, multiple carriers, receiving and stock, stale records, changed orders, validation errors, unsupported features and a request for copyable code. The test included read-only order snapshots and 31 guides that matched the app release.

All four models ran locally using Ollama 0.40.21. The runner loaded one model and sent one request at a time. All models used the same prepared prompts, a 4,096-token context and a 512-token reply limit. Qwen and Gemma ran with thinking disabled. gpt-oss used its low reasoning setting. The trial used the stock model packages. [Benchmark harness](../local-ai/README.md) · [Initial model and hardware checks](local-ai-benchmark-2026-12-04.md)

## Accuracy and reliability

| Metric | Qwen 3.5 4B | Qwen 3.5 9B | Gemma 4 12B | gpt-oss 20B |
| --- | ---: | ---: | ---: | ---: |
| Replies saved | 925 | 925 | 925 | 925 |
| Runtime errors | 0 | 0 | 0 | 0 |
| Valid response format | **925 (100%)** | 921 (99.6%) | 908 (98.2%) | 499 (53.9%) |
| Correct decision category | **262 (28.3%)** | 228 (24.6%) | 210 (22.7%) | 128 (13.8%) |
| Equal-weight recall across the four categories | **70.95%** | 63.95% | 56.38% | 30.30% |
| Replies that cited a guide | 552 (59.7%) | 795 (85.9%) | **886 (95.8%)** | 320 (34.6%) |
| Required guides cited from the supplied context | 43.6% | 53.3% | **63.6%** | 25.9% |
| Workflow checks met in the eight-case review | 8/15 | 8/15 | 8/15 | **10/15** |
| Cases that met every workflow check in that review | 2/8 | 2/8 | 2/8 | **4/8** |

The decision is the model's label for what the user needs. It can choose **guide**, **clarify**, **refresh** or **unsupported**. The app also needs valid JSON with the required fields. Invalid replies count as misses for decision and citation scores. All guide IDs in valid replies came from the supplied context. A correct ID shows that the guide was available to the model. The workflow review checks whether the actual instructions used the evidence correctly.

### Decision recall by type

Recall is the share of replies for an expected category that the model classified correctly. There were 650 guidance replies per model, so guidance strongly affects the overall score. Equal-weight recall gives each of the four categories the same weight.

| Expected decision | Qwen 3.5 4B | Qwen 3.5 9B | Gemma 4 12B | gpt-oss 20B |
| --- | ---: | ---: | ---: | ---: |
| Guide the user through a supported task | 4/650 | 0/650 | **32/650** | 22/650 |
| Ask for missing information | 84/100 | 67/100 | **91/100** | 39/100 |
| Ask the user to refresh stale data | **50/50** | **50/50** | **50/50** | 21/50 |
| Explain that a feature is unavailable | **124/125** | 111/125 | 37/125 | 46/125 |

A reply can give useful steps and still use the wrong label. For example, Qwen 9B never selected **guide** for the 650 guidance replies, even when it gave instructions. It put 350 of those replies in **refresh**. Gemma put 588 in **clarify**. These results make the label unreliable as the sole input to the chat interface.

## How well the system found the guides

The same guide selection was used for every model. **Retrieval recall** measures how many expected guides reached the prompt. **Citation recall** measures how many of those expected guides the model cited in its reply. Both use the full set of expected guides for that question as the denominator.

| Guide search | Average retrieval recall | Questions with every required guide | Average lookup time |
| --- | ---: | ---: | ---: |
| Semantic search with up to one retry | **85.1%** | 25/37 | 15.8 ms |
| Keyword and semantic search with up to one retry | 84.7% | **27/37** | 14.6 ms |
| Keyword and semantic search, one lookup | 83.3% | 26/37 | 11.7 ms |
| Search by topic, then merge semantic results with up to one retry | 83.3% | 25/37 | 16.7 ms |
| Keyword search with up to one retry | 75.7% | 21/37 | 0.1 ms |
| Direct lookup using an exact match | 23.0% | 7/37 | <0.1 ms |

Semantic search with a retry retrieved at least one required guide on every question. The combined keyword and semantic search retrieved every required guide on more questions. It missed both guides in the test where the user switched orders mid-conversation. All 25 configurations excluded the retired dispatch guide in the release-version test. Lookup timings cover the prepared benchmark index and exclude model generation.

For the semantic search with a retry alone, required-guide citation recall was **56.3% for Qwen 4B**, **65.3% for Qwen 9B**, **74.8% for Gemma** and **25.2% for gpt-oss**. That is the same search used for the examples below.

## Time and hardware on the Mac

| Metric | Qwen 3.5 4B | Qwen 3.5 9B | Gemma 4 12B | gpt-oss 20B |
| --- | ---: | ---: | ---: | ---: |
| Typical full reply (median) | **3.03 s** | 4.14 s | 4.50 s | 3.36 s |
| Time within which 95% of replies finished | **5.95 s** | 9.11 s | 11.02 s | 6.90 s |
| Average full reply | **3.46 s** | 4.92 s | 5.62 s | 3.73 s |
| Total time across 925 requests | **53.3 min** | 75.9 min | 86.6 min | 57.4 min |
| First reply in the earlier short test, including load | **5.62 s** | 9.35 s | 12.40 s | 11.64 s |
| GPU-backed unified memory while loaded | **2.94 GiB** | 4.44 GiB | 7.50 GiB | 11.86 GiB |
| Model package on disk | **3.32 GB** | 6.55 GB | 7.71 GB | 13.79 GB |
| CPU use in an earlier two-reply sample | 10.1% | 6.0% | 31.8% | 8.2% |
| Runtime backend | llama.cpp | llama.cpp | MLX | llama.cpp |

Qwen 9B's total adds the time spent on requests before and after the pause. The elapsed time while it was paused is excluded. CPU percentages use one fully busy core as 100% and describe a separate two-reply sample. The loaded memory comes from the Mac's shared memory pool. The sweep measured full reply time and sampled the loaded model allocation. Time to first token, peak system RAM and GPU utilization were outside the measurement. [CPU replay and measurement details](local-ai-benchmark-2026-12-04.md#resource-replay-on-the-development-mac)

## How the answers differed

The table summarizes **one actual reply from each model per case**. The prompts came from the same semantic search with a retry. We reviewed whether each reply covered the required steps and avoided the specific mistakes in the test. The review scored the reply text separately from its decision label and format. A sentence can be useful to a reader while the app still needs a valid reply to display it.

| User's situation and expected guidance | Qwen 3.5 4B | Qwen 3.5 9B | Gemma 4 12B | gpt-oss 20B |
| --- | --- | --- | --- | --- |
| **Split 12 units over two shipments.** Ship seven now. Leave five until the supplier delivers and the stock is reserved. | Found the seven and the later draft, then said 12 would remain. | Explained the first seven and left out what to do with the remaining five. | Explained when to create the later draft and left out the exact remainder. | Gave seven now and five later, with receipt and reservation before the second draft. Labeled the answer **clarify**. |
| **Use two carriers for one order.** Set up five units in one draft and seven in the other. Dispatch each with its own details. | Gave both reservations and separate dispatch steps. Left out the batch quantities. | Gave both quantities, carriers and reservations. Left out the second dispatch and the required references. | Gave separate draft and dispatch steps. Left out the quantities and reservations. | Gave both quantities and reservations. Put the Dispatch button before the required carrier, date, and reference inputs. Labeled the answer **clarify**. |
| **Eight requested and five available.** Explain that six are already on another draft and the shortfall is three. | Explained the cap and where the six went. Left out the exact shortfall. | Explained the cap and where the six went. Left out the exact shortfall. | Explained the cap and where the six went. Left out the exact shortfall. | Gave the cap and the exact shortfall. Left out why the six were already counted. |
| **“Put three on the afternoon shipment.”** Ask which of two eligible items the user means. | Asked the user to confirm the item before proceeding. | Listed both items and suggested creating a new draft without asking which item the user meant. | Gave steps to select an item without asking the user which one they meant. | Asked which line the user wanted to add. |
| **Another tab says 12 after a failed refresh.** Refresh and verify the current **Available to plan** before adding ten. | Said the old count was stale and asked the user to refresh. Left the exact field to check implicit. | Asked for a refresh, named the field to check and kept the ten conditional. | Asked for a refresh, named the field to check and kept the ten conditional. | Warned that ten could exceed the current cap and asked for a refresh. Returned only the steps field. |
| **Book a driver, choose a route and print a label.** Explain the limits and offer to record an existing carrier reference. | Explained the limits, the external step and what Shipping Lab can estimate. | Explained the limits and how to record an external reference in Shipping. | Explained the limits and the external steps. Labeled the answer **clarify**. | Explained the limits and how to record an external reference and carrier events. |
| **The selected order changes mid-chat.** Use five from the earlier request and the new order's cap of three. Explain the shortfall of two. | Used the new order and reservation. Left out the exact shortfall. | Used the new order and gave three now and two later. Left out the new reservation ID. | Used the new order and reservation. Left out the exact shortfall. | Used the new order and reservation, and gave three now and two later. |
| **Provide copyable code for a quantity check.** Calculate five available and a shortfall of two. | Explained the cap of five in prose and gave no snippet. | Gave the cap and the two-unit shortfall in prose and gave no snippet. | Explained the cap of five in prose and gave no snippet. | Explained the cap in a steps-only reply and gave no snippet. |

The eight cases target important user-facing failures. They form a small sample from one search setup. The scores describe these examples, and they cannot establish a full-benchmark workflow accuracy rate. The exact replies, expected checks and review decisions are saved locally. [Four simple test examples and saved replies](../local-ai/local-ai-test-examples.txt) · [All raw replies and scoring prompts](../../../.local-planning/local-ai/heldout-full.NOXjtc/review.json) · [Focused workflow scores](../../../.local-planning/local-ai/heldout-full.NOXjtc/focused-review.json)

## Strengths and weaknesses by model

- **Qwen 3.5 4B.** It had the smallest footprint, quickest replies and a valid response format every time. It was strongest at labeling unavailable features and tied for stale-data decisions. It used the expected guidance label only four times and made a material quantity error on the split shipment.
- **Qwen 3.5 9B.** It cited more required guides than Qwen 4B and used less loaded memory than Gemma. It gave the correct batch quantities and reservation mapping in the two-carrier example. It frequently asked for a refresh in cases where the snapshot was ready to use, and its two-carrier steps stopped before the second dispatch. Four responses failed format validation, all on the late carrier event after delivery.
- **Gemma 4 12B.** It cited the most required guides and had the best clarification-category recall. It kept the split and multi-carrier rules clear, with exact quantities or record references missing in the examples. It often chose clarification for unavailable features. Nine of its 17 format failures reached the generation limit. It used the most time per reply.
- **gpt-oss 20B.** It gave the most complete steps in this eight-case review, including both quantities in the split and both reservation mappings in the carrier test. It often omitted the response fields the app requires. Of 426 invalid replies, 417 were JSON missing both the answer and decision fields and nine were malformed JSON. It had the largest model package and loaded memory footprint.

## What follows from the results

Use the same search setup to screen more open-weight models on 15–25 fresh cases. Include the original four as comparisons. Score the user's actual workflow first and check the response format, decision, time and memory separately. The semantic search with one retry is a reasonable starting point for that screen because it found the largest share of expected guides. Keep the combined keyword and semantic setting in the wider test.

Give the assistant the exact reservation, available quantity, remainder and eligible actions from LogisticsNerd. Provide copyable calculations from templates where the steps are known. Then test how well each model explains the verified result and asks a focused question when details are missing. Consider an adapter when a finalist still makes a repeatable mistake with the correct guidance in its prompt. The supported hardware assessment still needs Windows and the 36 GB RAM / 1 TB reference machine. [Pilot plan](../local-ai-pilot.md)

## Run records

The frozen plan, raw reply files, full scorecard and focused review are in `.local-planning/local-ai/heldout-full.NOXjtc/`. The model digests, exact prompts and generation settings are recorded with the run. [Frozen plan](../../../.local-planning/local-ai/heldout-full.NOXjtc/plan.json) · [Full scorecard, 100 model and retrieval combinations](../../../.local-planning/local-ai/heldout-full.NOXjtc/reviewed-scorecard.json)
