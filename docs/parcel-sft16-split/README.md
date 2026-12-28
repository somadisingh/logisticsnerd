# Phase 5 • Separate conversational adapter, seed 109

**Keep corrected 3.3 in the application.** The split model preserved the previous 109 coverage model's answers on all 915 historical turns. It gained one complete conversation on 48 new scenarios. The evidence for better conversation handling is limited to one seed and one additional pass. None of the seven historical scenarios responsible for lost passes or newly incorrect answers against 3.3 invoked the new adapter.

## What changed

The [training lock](training-lock.json) pins a read-only copy of the earlier 109 coverage checkpoint that scored 526/670. A separate rank-8 adapter trained on the last 16 layers of the stock quantized model. It saw only 112 reviewed reference decisions from the earlier joint experiment, with the same initialization and relation example order. Removing the coverage gradients changed the effective weighting of the 56 updates. The new adapter was enabled only for the existing disputed-reference grammar. The write classifier and every other model stage outside coverage and disputed references remained stock.

The experiment used the [registered comparison](protocol.md) and frozen `parcel-phase33-corrected-baseline` at `e5d101540e6304613294ff3ad0c62b94b4cab9e4`. The original checkpoint and the read-only copy retained matching hashes. The runner checked the active tensors after switching in both directions. Shared coverage requests returned the same decisions on 99 distinct fresh inputs and 808 distinct historical inputs. Both adapted decisions ran live. Other structured stock calls could reuse exact request matches, so timing cannot be used to compare production latency.

## Fresh application conversations

The [new holdout](holdout-lock.json) contains 114 turns across 12 families. All 92 numerical keys matched PostgreSQL. A conversation passes only if every turn passes. These 48 conversations differ from the earlier 96-scenario benchmark.

| Measure | Frozen 3.3 | Coverage 109 | Split 109 |
|---|---:|---:|---:|
| Complete conversations /48 | 14 | 16 | 17 |
| Pass rate | 29.17% | 33.33% | 35.42% |
| Correct opening turns /48 | 36 | 38 | 38 |
| Correct follow-up turns /66 | 25 | 27 | 28 |
| Correct numeric turns /92 | 42 | 46 | 47 |
| Correct clarification turns /14 | 11 | 11 | 11 |
| Correct unsupported turns /8 | 8 | 8 | 8 |
| Incorrect conversations | 5 | 6 | 5 |
| Withheld conversations | 29 | 26 | 26 |

Against coverage alone, split gained one pass, lost none and introduced no new incorrect answers. The change was +2.08 percentage points, with an exact two-sided family sign-flip p-value of 1.00 and a family bootstrap 95% interval of 0.00 to +6.25 points. Against 3.3 the gain was three passes (+6.25 points, p = 0.25). No 3.3 pass was lost, although SR-18 changed from withheld to incorrect. Neither comparison establishes a statistically significant gain.

Only two conversations changed grades compared with coverage alone.

- **ST-10** improved from withheld to passed. The adapter retained the IB01 to São Paulo lane and the promised-date comparison when the user narrowed the period from 114 to 57 days. Previously the model asked for the origin again.
- **SR-05** improved from incorrect to withheld. Coverage alone substituted a maximum single freight charge for the requested highest total. Split retained the context but still failed to provide the requested total.

Across 34 identical reference requests, five decisions in four conversations changed from independent to continuation. On ST-05, a later coverage decision rejected the edit. On both follow-ups in SR-07, the model failed to supply evidence for the requested ranking. Both conversations remained withheld.

Of the 31 failed split conversations, 10 first failed on the opening turn and seven more failed before any disputed-reference review. The other 14 reached review by the first failed turn. This describes when the adapter could intervene. It does not establish the cause of all 14 failures. See the [first failed turns](review.json) and [full transcripts](fresh.json).

## Separate reference diagnostic

The [48 direct prompts](contrast.md) tested three branches for each of 16 histories. Both models received the same stock focus. Coverage alone uses the stock model for this decision.

| Correct decisions | Stock | Split |
|---|---:|---:|
| Continuation /16 | 14 | 14 |
| Independent report /16 | 16 | 16 |
| Ambiguous /16 | 0 | 1 |
| All decisions /48 | 30 | 31 |
| Entire families /16 | 0 | 1 |

All three changed predictions were on ambiguous requests. Only one became correct. The split model labeled 14 ambiguous inputs independent and one a continuation. It never selected ambiguous in the 34 reference reviews on fresh app conversations or the 27 on the 670. The [direct gain](direct.json) and the ST-10 gain occurred on different examples.

## Historical evaluation

| Measure | Frozen 3.3 | Coverage 109 | Prior joint 109 | Split 109 |
|---|---:|---:|---:|---:|
| Passes /670 | 499 | 526 | 521 | 526 |
| Incorrect | 61 | 58 | 66 | 58 |
| Withheld | 107 | 84 | 80 | 84 |
| Poor clarification | 2 | 1 | 2 | 1 |
| Control failures | 1 | 1 | 1 | 1 |

All 670 scenario grades, all 915 displayed answers and all 915 model proposal sequences matched coverage alone. Compared with joint 109, split gained nine passes and lost four, a net gain of five. Compared with 3.3, it gained 31 and lost four, a net gain of 27 (+4.03 points). Six previously non-incorrect scenarios now had wrong numbers or scope. Three overlap the four losses. The same write control failed. The targeted checks stayed at 8/12, the professor subset at 5/5 and the browser at 18/24 with the same six failures as 3.3.

| Outstanding cases versus 3.3 | Issue |
|---|---|
| U-aggregates-19, U-aggregates-20, U-aggregates-26 | Per-group or overall extremes were confused with selecting a winning group. |
| U-unsupported-53, X-unknown-38, Y-unsupported-48 | Damage data, an unlisted destination and temperature-controlled transport were mishandled. |
| Y-recover-93 | The recovery after a rejected toll filter dropped the earlier carrier and warehouse. |

Six of those seven cases were single-turn requests. The remaining recovery did not reach the disputed-reference decision. Another reference-only training run cannot address these cases under the fixed application routing.

## Recommendation

Keep Phase 6 on hold. For Phase 5, preserve the original 109 checkpoint as a control. Test a separate coverage experiment on aggregates versus rankings, unsupported attributes and unlisted entities. Trace the recovery failure separately. Recheck promising changes on independent families across seeds before considering preference training. The 109 selection was exploratory and these inspected questions are now regression material.

[Complete results](results.json) · [Adapter verification](checkpoint.json) · [Evaluation manifest](evaluation-lock.json)
