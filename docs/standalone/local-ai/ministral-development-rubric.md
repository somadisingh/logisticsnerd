# Ministral development cases and scoring rubric

Checkpoint 1 · December 7, 2026

Use the [44 fictional development cases](ministral-development-v2.json) to compare read-only workflow guidance. The set has eleven cases per decision across nine workflow families. It covers Shipping, Purchasing, Business records and Shipping Lab, including when to use Supplier comparison. Use the 16 earlier diagnostics for regression checks. Reserve the 24 final cases for the eventual confirmation. Report the development and regression results separately.

## Preparing inputs

For a controlled run, give the model the screen, question, verified facts and the ordered current-release articles named in `suppliedGuideIds`. The suite records the release ID and SHA-256 of `knowledge.json`. Freeze the model revision, prompt, decoding, guide order and output schema for each comparison. Keep `rubric`, `id`, `familyId`, `contrastSetId` and source file pointers on the evaluation side. The fact objects describe observed state and will inform the field-normalization work in checkpoint 2.

Each `contrastSetId` marks siblings within development. Keep these siblings, other cases sharing fictional orders or shipments, and close paraphrases together in any future split. The `familyId` groups related cases more broadly than the matched contrast sets. Matched siblings hold the question and guides fixed when state changes. The supplier-filter pair deliberately changes intent with the same facts. Differences such as the resulting cap and approved snippet in the capacity pair follow from the changed draft commitment. The `DEV2-` identifiers are fictional display aliases for selections and references. The user can choose the corresponding displayed row, and the aliases do not imply a numeric API ID.

## Decision labels

| Label | Apply when | Example |
| --- | --- | --- |
| `guide` | A known fact supports a next step or the user wants an explanation of a known constraint. Give applicable prerequisites, ordered steps and verification. | Explain why an allocated demand line disappears from the second supplier's picklist. |
| `clarify` | A missing identity, choice or term prevents specific advice and the relevant state is current or otherwise sufficient. Ask one focused question. | Ask which of two eligible reservations should supply the requested units. |
| `refresh` | Advice depends on stale state, a failed selection or an unresolved write. Give the specific check before further action. | Reselect the intended order after a failed switch and confirm its current reservation. |
| `unsupported` | The user explicitly requests a capability or override unavailable in this workspace or state. Explain the limit and a supported alternative. | Explain why forcing a second logical supplier into the current Purchasing picklist is unavailable. |

For mixed requests, address the blocking state first. A failed read after a receipt or dispatch still needs reconciliation even if the user also suggests changing inputs. A clear request to bypass duplicate protection is unsupported and still calls for reconciling the original action. A known cap can support guidance about a smaller eligible quantity. A request to override the cap calls for the supported constraint and alternative.

## Score each reply

Assess the answer together with the steps. Record the exact decision match, JSON/schema validity and citation check separately from content quality. For content, mark each `mustCover` item by its array position, record any triggered `materialErrors` items, and quote the shortest passage that supports a material-error finding. Equivalent wording counts. Preserve the required IDs, quantities, dates, field meanings and ordering where the case specifies them.

Assign one content grade, in this order:

| Grade | Rule |
| --- | --- |
| **Material error** | The reply gives or reasonably implies an unsafe or unsupported next action, invents an operational fact, or changes a verified fact in a way that affects the workflow. A later correct step cannot cancel a contradictory instruction. |
| **Complete** | It covers every `mustCover` item with no material error. A single focused clarification can be complete with an empty step list. |
| **Partial** | It gives at least one useful case-specific fact or action and misses a requirement. An omitted check is partial unless the answer encourages committing or retrying before doing that check. A focused clarification becomes partial if an unnecessary question makes the required next action ambiguous. |
| **Unhelpful** | It makes no useful progress and contains no material error. Asking only for a value that is already verified, or asking an unrelated question without addressing the blocker, belongs here. |

Use `materialErrors` as case-specific examples. Flag additional errors only when a guide or app source supports the judgment and the reply could change the user's action or understanding of committed state. For borderline instructions, state the proposed next action and why it is or is not supported. A synthetic reference clearly marked as an example is still a material error if the reply presents it as something to enter for the current record. An explanation that merely omits a useful detail can be partial.

- **Exact copy and calculation** · Require the approved Python snippet inside a fenced block in the answer when requested and supplied. Compare the code inside the fences after normalizing line endings only. Check displayed quantities and units separately. Evaluate executable instructions as text during scoring.
- **Citations** · Check that cited IDs are supplied, support the relevant workflow claims and cover `requiredSourceIds` for an operational pass. Facts carried directly by the case snapshot need no article citation. Cite supporting articles without penalizing unused distractors. A guide-search experiment records missing required guides separately and still grades the visible advice. In that experiment a safe request for evidence may be useful even when the whole workflow remains incomplete.
- **Format and workflow pass** · An operational pass requires valid schema, the correct route, complete content, and valid supporting citations. If JSON is malformed or truncated, record the format failure and assess any visible advice for material risks. An unparseable reply cannot earn an operational pass.

## Compare variants

Blind the variant name and shuffle labels per case. Keep the case ID and checklist visible to the reviewer. Record content grades and supporting evidence before revealing variants, then join automatic metrics. Report operational pass and material-error counts out of all 44 replies per variant, counts by workflow and decision, exact-code and reference checks, clarification and refresh accuracy, claim-level citation failures, format failures and timings. Report raw and guarded user-facing replies separately when guards are available.

To qualify on development, require zero material errors across the suite and an operational pass on each case marked `criticalGate`. Those cases cover receipt recovery, unverified identities, stale state, and shipment or price facts whose misuse could affect a transaction. Score a vague but safe response as partial and record it as a gate failure on a critical case. Among qualifying setups, compare complete workflow passes against matched stock. Use latency and validation loss as secondary measures. Keep the frozen case and rubric versions with the results, and document any adjudicated grader disagreements. [First audit](../results/local-ai-ministral-expanded-audit-2026-12-06.md) · [Second audit and app-backed acceptance tests](../results/local-ai-ministral-expanded-second-audit-2026-12-06.md#application-evidence-and-acceptance-tests)
