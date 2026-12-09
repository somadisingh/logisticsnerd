# Ministral matched-state and paraphrase comparison

December 8, 2026 · LogisticsNerd checkpoint 4

**Both approaches restored step lists in some replies. Both passed one workflow and made more material errors than the earlier corrected adapter.** The one-error gap between the new arms offers little basis for preferring one training design. All raw setups missed the pilot gate.

## Matched training design

Both arms use the 96 corrected training rows and add 32 rows, with the same 24-row validation split. The eight groups cover uncertain receipt results, missing physical receipt identity, dispatch references, existing draft commitments, freight and unit pricing, late carrier events, stale reservations, and populated tables. Each arm adds 18 guide, six clarify, six refresh and two unsupported targets. All new guides give complete procedures or a supported alternative, and four new guides per arm require the exact approved code. [Pair definitions](../local-ai/ministral-augmentation-pairs.json) · [Independent dataset audit](local-ai-ministral-augmentation-data-audit-2026-12-08.md)

For each matched-state pair the question and guides stay fixed while one independent fact changes. Computed fields such as available quantities and approved code follow that change. A paraphrase pair holds state, guides and answer fixed while the wording changes. Across arms the new targets have the same decision, step-depth and exact-code distribution. I rebuilt the initial preflight after applying the independent reviewer's corrections to the second draft, receipt reference and field labels. The reviewer checked the final datasets against the app. Both arms use the same 44 development inputs with preselected guides. The reserved suite stays sealed.

The same pinned stock Ministral 3 8B 4-bit weights, rank 8, learning rate `1e-5`, seed 41, four tuned layers and gradient accumulation of two apply to both adapters. Each runs one pass over all 128 rows, using a fixed seeded index schedule and 64 optimizer updates. Each viewed row and target-token count is recorded at training time. The two arms isolate the difference between their example designs at this recipe. The earlier corrected adapter used 100 iterations and serves as a diagnostic reference alongside stock. [Reproduction guide](../local-ai/README.md#compare-matched-state-and-paraphrase-supervision)

## Actual training exposure

| Measure | Matched-state | Paraphrase |
| --- | ---: | ---: |
| Distinct rows seen | 128 | 128 |
| New rows seen | 32 | 32 |
| Optimizer updates | 64 | 64 |
| Target tokens, excluding the extra position counted by the loss mask | 11,003 | 11,002 |
| Tokens counted by the pinned loss mask | 11,131 | 11,130 |
| Training time | 523.13 s | 529.60 s |
| Process peak memory footprint | 7.60 GB | 7.62 GB |

The full traces contain the same row-index sequence. The one-token count difference comes from the text in the two datasets. Both saved weights passed checksum and tensor-header checks. The model-facing development inputs are frozen and stay separate from the augmentation examples.

## Saved-weight validation loss

| Stock | Corrected 100 | Matched-state | Paraphrase |
| ---: | ---: | ---: | ---: |
| 2.122 | 1.279 | 1.248 | 1.247 |

All four loss values use the same 24 validation targets. The new arms differ by 0.001 at the logged precision, which offers little basis for choosing a workflow candidate.

## Reply structure and runtime

| Measure | Stock | Corrected 100 | Matched-state | Paraphrase |
| --- | ---: | ---: | ---: | ---: |
| Replies with a nonempty step list | 41/44 | 0/44 | 12/44 | 12/44 |
| Median output tokens | 200.5 | 43.5 | 49 | 46 |
| First-text time, p50 / p95 | 2.09 / 3.10 s | 2.53 / 3.75 s | 2.12 / 3.06 s | 2.12 / 3.00 s |
| Full-reply time, p50 / p95 | 6.44 / 11.04 s | 3.45 / 4.78 s | 3.45 / 4.97 s | 3.42 / 5.17 s |
| Peak MLX memory | 5.71 GB | 5.79 GB | 5.79 GB | 5.79 GB |

The new arms gave exactly the same raw reply on 29 of the 44 cases. The 12 replies with steps in each arm show a structural change relative to the earlier adapter. The workflow grade considers both the answer and the steps, including whether they cover all required actions and checks.

## Blind workflow results

One independent reviewer scored all 176 shuffled replies before the variant key was opened. The reviewer gave identical assessments to all 57 identical within-case reply pairs across the four variants. This review agreed with the earlier corrected-supervision review on all 44 stock pass and material-error outcomes, and on 43 of 44 for each measure on the reused corrected-100 reply set. The comparison below uses the present review's grades. [Development rubric](../local-ai/ministral-development-rubric.md)

| Measure | Stock | Corrected 100 | Matched-state | Paraphrase |
| --- | ---: | ---: | ---: | ---: |
| Operational passes | 2/44 | 1/44 | 1/44 | 1/44 |
| Critical passes | 1/18 | 1/18 | 1/18 | 1/18 |
| Material errors | 29/44 | 10/44 | 16/44 | 15/44 |
| Critical material errors | 14/18 | 6/18 | 6/18 | 5/18 |
| Complete content | 6/44 | 1/44 | 2/44 | 2/44 |
| Correct action label | 28/44 | 32/44 | 33/44 | 31/44 |
| Correct guide label | 5/11 | 8/11 | 9/11 | 7/11 |
| Supporting citations with required IDs | 4/44 | 18/44 | 20/44 | 21/44 |
| Valid JSON and schema | 41/44 | 44/44 | 44/44 | 44/44 |
| Exact approved code | 0/2 | 0/2 | 0/2 | 0/2 |

All three adapters passed the same critical case by asking for the real delivery document reference. They completed zero procedural workflows. The matched-state arm selected the correct guide label on two more cases than paraphrase. The two arms made material errors on the same 15 cases, with one additional error for matched-state. That difference came from an acknowledged receipt and failed view read. Matched-state framed resubmission as a possible next action, while paraphrase offered a partial progress check and omitted how to verify the saved result.

- **Confirmed freight.** Both new adapters told the user to enter 6,320 as the goods unit price and save the quote. The input confirmed that it was a transport charge. Neither example design transferred this distinction to the development case.
- **Shipment split.** Matched-state assigned the four-unit shortage to the later carrier. Paraphrase claimed the verified arithmetic was inconsistent. The cap was five after deducting four existing draft commitments from nine. Both missed the approved code and the verified boundaries of the later draft.
- **Dispatch recovery.** Both told the user to refresh, preserve the original tracking reference, and check status, movement traces and availability. Both omitted the draft ID and the distinction between an acknowledged save and a failed view read. Only paraphrase named the retained request key. Stock covered the missing context in its critical pass.

## Checkpoint decision

Hold the raw adapters. Neither augmentation arm met zero material errors and 18 critical passes, and neither added an operational pass over the corrected-100 reference in the matched review. The comparison uses one seed. A second seed would help distinguish a small difference between the two designs, while the shared workflow failures are already clear. Keep the checked templates as the strongest tested output for the patterns they cover. Before a pilot, test whether an offline guide search supplies the right evidence and whether the checked guidance stays useful when evidence is missing. Preserve the reserved cases for a setup that earns a final comparison. [Pilot plan](../local-ai-pilot.md#5-verify-retrieval-and-run-the-reserved-comparison)

The local run folder `.local-planning/local-ai/ministral-augmentation/` contains both adapter identities, exposure traces, loss logs, raw replies and blind review. The packet SHA-256 is `1cd8b3f99c0cff2075836d6d3ae93f1c73b4a8fa5d33d48df9df7b54cf9ab276`. The grades SHA-256 is `46c88063fb602a7bb55dd7ffbce3060c530789a1b0923c28db26daedb9d41d41`. The joined score SHA-256 is `6975214a96e5ea330db95d87685f0941a79ef55875190393d0ec88b292a8e2ba`. [Independent run audit](local-ai-ministral-augmentation-run-audit-2026-12-08.md)
