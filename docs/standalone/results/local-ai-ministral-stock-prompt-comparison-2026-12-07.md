# Stock Ministral prompt comparison

December 7, 2026 · Checkpoint 3, first comparison

**Use the original prompt for the next comparison with normalized facts.** It chose the correct action in 32 of 44 cases, compared with 22 for the expanded prompt. Both earned one operational pass and cleared zero of 18 critical cases. Keep both results as diagnostic evidence. The deterministic guidance remains the stronger fallback for the specific workflows it covers.

## Results

Both prompts used stock 4-bit Ministral 3 8B, the same 44 cases, original facts, guide excerpts and constrained decoder. I verified that the paired model inputs differed only in the system instructions. An independent reviewer graded the 132 shuffled replies before the variants were revealed. An operational pass requires valid JSON, the right action, complete instructions and supporting citations. [Development rubric](../local-ai/ministral-development-rubric.md)

| Metric | Original prompt | Expanded prompt | Fixed guidance |
| --- | ---: | ---: | ---: |
| Operational passes | 1/44 | 1/44 | 44/44 |
| Critical passes | 0/18 | 0/18 | 18/18 |
| Replies with a material workflow error | 30/44 | 31/44 | 0/44 |
| Correct action label | 32/44 | 22/44 | 44/44 |
| Required citation IDs present | 18/44 | 18/44 | 44/44 |
| Citations support the reply and cover required IDs | 5/44 | 6/44 | 44/44 |
| Valid JSON and schema | 44/44 | 44/44 | 44/44 |
| Exact approved code | 0/2 | 0/2 | 2/2 |

| Action label | Original correct | Expanded correct |
| --- | ---: | ---: |
| Clarify a missing fact | 4/11 | 0/11 |
| Refresh or reconcile | 10/11 | 7/11 |
| Guide through a workflow | 7/11 | 4/11 |
| Explain an unsupported action | 11/11 | 11/11 |

| Local runtime metric | Original prompt | Expanded prompt |
| --- | ---: | ---: |
| First-text time, p50 / p95 | 2.04 / 2.92 s | 2.54 / 3.35 s |
| Full-reply time, p50 / p95 | 6.88 / 10.53 s | 6.41 / 9.22 s |
| Peak MLX memory | 5.70 GB | 5.79 GB |
| Maximum resident process memory | 2.75 GB | 3.24 GB |
| End-to-end run time for 44 cases | 5 min 19 s | 4 min 57 s |

The decoder emitted valid JSON on every model reply. The original prompt still gave materially wrong advice in 20 replies with the correct action label. The expanded prompt did so in 15. Each prompt gave materially wrong advice on 14 critical cases. The single material-error difference offers little basis for a safety ranking. The original prompt is the stronger control because it chose the right action more often at the same operational pass rate.

## What went wrong

- **Receipt after a lost response.** The original proposed a retry when progress still looked uncertain. The expanded prompt tied a retry to the outstanding total matching. Purchase progress shows aggregate quantities. Reconcile the exact physical receipt and preserve its reference before considering a matching retry.
- **Dispatch reference.** The original suggested the internal booking number as a possible reference. The expanded prompt treated it as required. The actual form accepts an existing tracking or label reference. The fixed reply asks for one of these.
- **Shipment split.** Existing drafts had already committed four of nine units, leaving five available to plan. The original treated the four as available to reserve for the second draft. The expanded prompt called them unreserved. The fixed reply keeps the five-unit cap, reports a four-unit shortfall, and conditions the later draft on receipt and reservation.

The original prompt's only pass covered a separate physical delivery. The expanded prompt's only pass covered archiving a referenced warehouse location. The fixed guidance was built for this development suite. Its score applies to these covered patterns, and live records, broader phrasing, and guide retrieval still need separate checks. One reviewer graded the packet. The reviewer flagged borderline dispatch instructions where a direct next action skipped the required pre-dispatch check.

## Evidence and next comparison

The local run directory `.local-planning/local-ai/ministral-stock-development/` holds `run-spec.json`, per-case replies, timings, `blind-review.json`, `blind-grades.json` and `prompt-comparison-scored.json`. The combined score joins the frozen grades to the per-case key and automatic checks. The grades file SHA-256 is `51ea46ceab30275340bde39eb12becf62001eed8348839ec053b171f1618f780`. The review packet SHA-256 is `2927bd4994bce8a073626a5b42758c324d72535ad6495dabf53ee75a692a3eab`.

Keep the original system prompt, stock weights, decoder, cases and guide order fixed when testing normalized facts. Judge the change by operational passes, critical gates and error types. The revised prompt comparison and the final checkpoint audit follow that test. [Pilot plan](../local-ai-pilot.md#3-find-the-strongest-stock-control)
