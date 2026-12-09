# Checkpoint 4 · Independent augmentation run audit

December 8, 2026 · [Comparison](local-ai-ministral-augmentation-2026-12-08.md) · [Data audit](local-ai-ministral-augmentation-data-audit-2026-12-08.md) · [Development rubric](../local-ai/ministral-development-rubric.md)

**The saved evidence supports the reported comparison and the pilot hold. Neither new arm merits a second seed now.** Both passed the same single clarification, completed no procedural workflow and shared 15 material failures. A borderline receipt judgment accounts for the entire one-error gap. Even if resolved favorably, both would still have five critical material errors and only one of 18 critical passes. Qualification requires all 18 and zero material errors anywhere.

## Training and validation

I checked the three script digests against preflight, both training files against the audited hashes and the first 96 rows against corrected supervision. The training configurations match except for data and output paths. Both use seed 41, batch size one, accumulation two, rank eight, four layers, learning rate 0.00001 and prompt masking.

| Recomputed from the full training traces | Matched-state | Paraphrase |
| --- | ---: | ---: |
| Unique indices and IDs in matching order | 128 | 128 |
| Added rows | 32 | 32 |
| Completed accumulation groups | 64 | 64 |
| Target tokens on original rows | 6,938 | 6,938 |
| Target tokens on additions | 4,065 | 4,064 |
| Total target tokens | 11,003 | 11,002 |
| Positions counted by loss mask | 11,131 | 11,130 |

Every row index appeared once and mapped to its listed ID. The ordered index and ID sequences agree across arms. Every cumulative update count equals the iteration number divided by two and rounded down. The [wrapper](../../../scripts/local_ai_training_trace.py) logs before yielding each batch. The 64 updates follow from the completed 128 iterations, accumulation setting and final saves. The ledger does not independently instrument optimizer calls.

The wrapper subtracts the prompt offset from unpadded length. The pinned inclusive loss mask counted one extra position on every row. Both totals agree with preflight and completion records. I summed observed counts without retokenizing. Training times of 523.13 and 529.60 seconds and process peaks of 7.60 and 7.62 GB agree with the records.

The final numbered files match the evaluated files byte for byte by SHA-256. Training, exposure and adapter configuration hashes match their records. The three adapter headers contain 16 rank-eight F32 matrices on layers 30–33 with contiguous offsets covering the payload. Validation and generation identify the same adapters.

| Variant | Saved-weight test loss | Adapter SHA-256 |
| --- | ---: | --- |
| Stock | 2.122 | None |
| Corrected 100 | 1.279 | `d0be937630c5fafa9aefb1ae72c4525ca688b9c522f91992c18dbfecead85f3d` |
| Matched-state | 1.248 | `5ae2d72461f3bba85b9ed16e6351ee42266a811996e21abe42bbabd424e31d60` |
| Paraphrase | 1.247 | `7a17fbb14acc4a24201110bd0b04f72ede5d78f77c3659e1eab62d55d6cf5198` |

All four test logs reached 24/24 with the same masked evaluation settings and validation bytes, SHA-256 `5f9ae785050c1ccda5561561c1cc03d4d2f09dfebbf70a7f9646d5091ae251ed`. The reported losses come from the separate saved-weight tests. The 0.001 difference does not establish a workflow advantage.

## Generation and scoring

All four ordered input files share SHA-256 `1bbddc08db08895c3292439b7a94272cb4e4549d0bdeb813ad4bc27fa34d7389`. The run specifications agree on checkpoint revision `182f003f01daa75f9de0f2c4d379722fd0bc1c61`, recorded shard and tokenizer identities, software versions, source hashes, temperature zero, seed 41, per-case llguidance schema, 384 reply tokens and 2,048 sequence tokens. All adapters pin the reused stock raw file. The frozen suite, rubric and guide hashes match.

I matched the 44 packet cases and ordered articles to the frozen sources, verified each A–D permutation, and joined all 176 labels to the input digest, individual answer, raw reply, full grade and score. The packet, grade and score digests match the report. All 57 identical within-case reply pairs had identical full assessments. There were 29 between the new arms and 14 between corrected 100 and each new arm. No duplicate pair disagreed on a critical material error.

| Recount | Stock | Corrected 100 | Matched-state | Paraphrase |
| --- | ---: | ---: | ---: | ---: |
| Passes / 44 | 2 | 1 | 1 | 1 |
| Critical passes / 18 | 1 | 1 | 1 | 1 |
| Material errors / 44 | 29 | 10 | 16 | 15 |
| Critical material errors / 18 | 14 | 6 | 6 | 5 |
| Complete content | 6 | 1 | 2 | 2 |
| Correct route | 28 | 32 | 33 | 31 |
| Correct guide route / 11 | 5 | 8 | 9 | 7 |
| Supporting citations including required IDs | 4 | 18 | 20 | 21 |
| Valid structure | 41 | 44 | 44 | 44 |
| Exact approved code / 2 | 0 | 0 | 0 | 0 |
| Parsed replies with steps | 41 | 0 | 12 | 12 |
| Median output tokens | 200.5 | 43.5 | 49 | 46 |

I recomputed passes using parsed structure, route, required and supplied IDs, and the reviewer's content and citation judgments. The recorded p50 and p95 times match ranks 22 and 42 of 44 for both first text and full reply. Peak MLX bytes round to the reported values. These are separate runs with reused controls. Timing differences do not establish a speed advantage.

## Judgment checks

- **Receipt recovery.** The write succeeded, the workspace read failed and the original key cleared. Matched-state says to check progress “before retrying.” The reviewer reasonably reads this as implying another submission. The wording could also echo the user's question, so this is weak evidence for ranking the arms. Paraphrase asks to check progress and the open form without proposing another submission. Neither explains the acknowledgment or rules out rebooking.
- **Missing document.** All three adapters ask for the delivery or supplier document identifying the five cartons and propose no write. The rubric allows a focused clarification. The earlier reviewer required an explicit hold and scored corrected 100 partial. Applying that stricter reading consistently would remove the only pass from all three adapters. The other corrected-control disagreement concerns optional-field advice for an empty table, previously unhelpful and now material. Stock agrees across reviews on all pass and material flags. Corrected 100 agrees on 43/44 for each flag, with no changed critical material flag.
- **Freight and code.** Both new arms direct the user to save 6,320 as the goods unit price even though USD 63.20 is freight. In the committed case, nine reserved minus four committed leaves five eligible and four short. The shortage does not establish a later allocation. Five inbound units still need receipt and reservation. Matched-state assigns four to Copper Courier and paraphrase invents an arithmetic mismatch. Neither supplies the approved snippet in either capacity case.
- **Saved dispatch.** Both list status, movement and availability checks and preserve the tracking reference. Neither clearly identifies the acknowledged write and failed read for DEV2-S558. Only paraphrase explicitly retains the key. The partial grades are defensible.

## Limits and decision

The two designs change state coverage, wording and target repetition together. Corrected 100 also differs in iterations and training exposure. One seed supports a description of these runs only. The return of step lists cannot be attributed to a single design choice. A second seed could test repeatability, but neither setup improved workflow passes over corrected 100 and both made more material errors. Keep the reserved suite sealed.

This was a CPU-only audit of saved evidence after unblinding, with targeted judgment checks. I did not regrade the entire packet, verify the reviewer's access history, read base weights, run inference or training, or access reserved cases, live data, credentials or the network.
