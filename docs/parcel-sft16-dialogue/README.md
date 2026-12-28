# Phase 5 results for conversational training and Adam bias correction

**Keep the frozen corrected Phase 3.3 model.** The combined 16-layer adapter averaged 33.33 of 56 fresh scenarios, up 1.33 from 3.3. Every extra pass came from a single-turn question. The preselected seed tied 3.3 on fresh scenarios and gained eight passes on the historical 670, with seven lost passes and five newly incorrect answers. It fails the release criteria in the [registered protocol](protocol.md).

All 16 scheduled evaluations finished. Rescoring the saved traces reproduced the [complete comparison](comparison.json) exactly. The reference was `parcel-phase33-corrected-baseline` at `e5d101540e6304613294ff3ad0c62b94b4cab9e4`. All 50 application files matched its manifest. No serving, prompt or scoring changes were made for the adapter.

## Fresh unseen questions

The same 56 scenarios covered 96 unique turns in 16 related families. They included 24 single-turn scenarios, 24 two-turn scenarios and eight three-turn scenarios. All 70 numeric keys matched the PostgreSQL checks. The frozen model ran once as the common reference. An entire conversation must pass to earn a scenario pass.

| Training data | Adam bias correction | Seed 41 | Seed 73 | Seed 109 | Mean pass rate | Change vs 3.3 |
|---|---|---:|---:|---:|---:|---:|
| Frozen 3.3 | — | 32 | 32 | 32 | 57.14% | — |
| Earlier balanced | Off | 27 | 35 | 34 | 57.14% | 0.00 pp |
| Earlier balanced | On | 29 | 33 | 33 | 56.55% | −0.60 pp |
| Conversational | Off | 23 | 35 | 34 | 54.76% | −2.38 pp |
| Conversational | On | 32 | 34 | 34 | 59.52% | +2.38 pp |

The confirmatory comparison was the combined model at 41 against 3.3. It gained one pass and lost one. The difference was 0.00 percentage points with a 95% family bootstrap interval of −5.17 to +5.17 points and a two-sided family sign-flip p-value of 1.00. The interval covers variation across question families. The three training seeds share questions, so their scores are descriptive and cannot be pooled as 168 independent observations.

## What each change contributed

The starting point for these differences is the earlier balanced **Phase 5** adapter. Each row changes one factor while holding the other fixed. Seed columns show additional passes out of 56. Changes in percentage points use unrounded counts.

| Change | Seed 41 | Seed 73 | Seed 109 | Mean passes gained | Mean rate change |
|---|---:|---:|---:|---:|---:|
| Conversational data with correction off | −4 | 0 | 0 | −1.33 | −2.38 pp |
| Conversational data with correction on | +3 | +1 | +1 | +1.67 | +2.98 pp |
| Adam correction with earlier data | +2 | −2 | −1 | −0.33 | −0.60 pp |
| Adam correction with conversational data | +9 | −1 | 0 | +2.67 | +4.76 pp |

Averaging each factor over both settings of the other gives **+0.17 passes (+0.30 pp)** for the data and **+1.17 passes (+2.08 pp)** for Adam correction. The interaction was +3.00 passes (+5.36 pp), the difference between the two conditional effects of either factor. These are two ways to describe the same four training configurations. Adding the interaction to the averaged effects would count it twice.

With Adam correction on, the new data recovered a three-turn freight estimate after a destination change in every seed (D16-01). The frozen model already passed it. The improvement from enabling correction on conversational data was concentrated in seed 41. That seed went from 28 to 13 withheld scenarios, 5 to 10 incorrect, and 23 to 32 passes, with one poor clarification.

### Seed stability and model behavior

All runs shared 77 byte-identical requests to the adapted stage. The three seeds disagreed on at least one decision for 18 of these requests with the earlier training, 10 with correction alone, 29 with conversational data alone and 7 with both. With conversational data, enabling correction narrowed the gap between the highest and lowest scores from 12 passes to 2. The number of inputs labeled as missing data fell from 33 to 12 for seed 41, from 9 to 8 for seed 73 and from 8 to 7 for seed 109.

On seed 41 with the earlier data the measured first parameter update norm fell from 0.06864 to 0.02172 when correction was enabled. The change in training step size is consistent with less variation, but the experiment does not isolate it from the rest of bias correction. Initialization and order were identical between configurations within each seed. Both varied together between seeds, so this experiment cannot attribute the seed differences to one of them.

## What happened in conversations

| Run | Single /24 | Multi /32 | Follow-up turns /40 | Incorrect scenarios | Withheld scenarios | Gains / losses vs 3.3 | Newly incorrect scenarios |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen 3.3 | 15 | 17 | 23 | 9 | 14 | — | — |
| Balanced 41 | 17 | 10 | 12 | 5 | 24 | 4 / 9 | 2 |
| Balanced 73 | 19 | 16 | 21 | 7 | 14 | 4 / 1 | 1 |
| Balanced 109 | 20 | 14 | 17 | 5 | 17 | 6 / 4 | 1 |
| Adam correction only 41 | 15 | 14 | 18 | 9 | 17 | 0 / 3 | 1 |
| Adam correction only 73 | 17 | 16 | 21 | 9 | 13 | 2 / 1 | 1 |
| Adam correction only 109 | 17 | 16 | 21 | 8 | 14 | 2 / 1 | 1 |
| Conversational only 41 | 15 | 8 | 12 | 5 | 28 | 3 / 12 | 2 |
| Conversational only 73 | 19 | 16 | 21 | 7 | 14 | 4 / 1 | 1 |
| Conversational only 109 | 17 | 17 | 22 | 9 | 12 | 2 / 0 | 1 |
| Both 41 | 16 | 16 | 21 | 10 | 13 | 1 / 1 | 1 |
| Both 73 | 17 | 17 | 22 | 9 | 12 | 2 / 0 | 1 |
| Both 109 | 17 | 17 | 22 | 9 | 12 | 2 / 0 | 1 |

Averaged over the other factor, the conversational data added 1.67 correct follow-up turns out of 40 and correction added 3.33. Together they raised the earlier adapter from 16.67 to 21.67 correct follow-ups, still below 23 for 3.3. All runs passed all four fresh write controls.

The following five scenarios account for every change in turn-level grades between 3.3 and the combined seeds.

- **D16-43** — All three seeds correctly identified IB01 with 604 units received. The baseline withheld.
- **D16-37** — Seeds 73 and 109 removed an unrequested on-time filter and returned 390 deliveries. Seed 41 and 3.3 returned 385.
- **D16-07** — Seed 41 rejected a valid request for lateness instead of asking which shipper to use. The other seeds and 3.3 completed the conversation.
- **D16-18** — All 12 adapters answered a request for the lowest city freight total with a warehouse minimum of BRL 5.88 for a different period. The expected result was Belo Horizonte at BRL 1,332.48. The frozen model withheld. The proposal trace shows a scope reset in both models before the adapted decision. The adapter allowed the faulty plan to proceed.
- **D16-25** — All combined seeds grouped by customer when asked for a delivery time slot the data did not contain. The frozen model correctly declined that follow-up. The opening answer was already wrong, so this extra error is hidden in the scenario pass counts.

## Historical and browser checks

Only the combined seed 41 was scheduled for the larger checks in this trial. The [prior balanced run](../parcel-sft16/batch-comparison.json) used the same checkpoint as the seed 41 balanced control. Its 670 scenario IDs and frozen baseline log matched this trial. Only the fresh comparison included both single-change configurations, so the historical improvement cannot be split between data and optimizer.

| Check | Frozen 3.3 | Earlier balanced 41 | Combined 41 |
|---|---:|---:|---:|
| Historical passes | 499/670 (74.48%) | 432/670 (64.48%) | 507/670 (75.67%) |
| Withheld | 107 | 198 | 102 |
| Incorrect | 61 | 39 | 59 |
| Poor clarification | 2 | 0 | 1 |
| Write control failure | 1 | 1 | 1 |
| Targeted cases | 8/12 | 8/12 | 8/12 |
| Professor subset of the 670 | 5/5 | 3/5 | 5/5 |
| Browser checks | 18/24 | 14/24 | 18/24 |

Against 3.3 the combined checkpoint gained 15 passes and lost 7 for a net +8 (+1.19 pp). The first change on four losses was a rejection for missing data. Two added an on-time filter and one added a lowest rank. Three of the lost passes became incorrect answers, and two other previously unsuccessful scenarios also became incorrect. The same write control failed, and the browser failed the same six checks.

## Reproducibility

The [training lock](training-lock.json) records 144 replacements across 36 contexts, keeping 288 examples and the same 192/48/48 coverage labels and seeded slot order. Each model used 48 batches of six, rank 8 over 16 layers, zero dropout and learning rate 0.00002. The only optimizer change was enabling MLX Adam bias correction. The [control replication](reproduction.json) matched 96 tensors, all 48 training steps and validation predictions. The [training grid](grid.json) and [evaluation lock](evaluation-lock.json) record the paired runs and input checks.

All adapted coverage decisions ran live. For unchanged model stages the runner reused only byte-identical structured requests with stock responses. These are quality comparisons. They should not be used to estimate latency.
