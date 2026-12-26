# LogisticsNerd · Nine-phase plan for model-driven analytics

The starting point is the [frozen stock Ministral planner](parcel-condition-review.md). Logistics comes first. The [Ministral research plan](standalone/results/ministral-improvement-plan-2026-12-13.md) retains the detailed training grids, experiment designs, examples and release thresholds. The numbering below governs implementation. The source numbers in the table show where each experiment belongs.

| Phase | Deliverable | Source in the Ministral plan | Decision to move forward |
| --- | --- | --- | --- |
| 1 | Structured interpretation and evidence | 0, 1, 3, 4, 4.1, 4.2 | Each requested decision is traceable. Incomplete or incompatible scope is withheld. |
| 2 | Structured conversation updates | 2, 2.1, 6.1, state processing from 9 | Corrections preserve unrelated constraints. Test both branches and the entire conversation. |
| 3 | Bounded verification and revision | 1.2, 1.3, iterative inference from 9 | Every executed request passes a separate check. Track fixes, new failures and cost per turn. |
| 3.0 | Combined planning, state and verification baseline | Steps 1 through 3 | Preserve the evaluated version for paired comparisons. |
| 3.1 | Check disputed conditions and recover the last approved report | Follow-up to phase 3.0 | Compare against both stock versions. Any lost success blocks promotion. |
| 3.2 | Verify all conditions, numerical boundaries and follow-up scope | Follow-up to 3.1 | Run all four stock versions on fresh scenarios. Preserve every previous success. |
| 3.3 | Combine phase 3.0 planning with phase 3.1 safeguards and explicit report edits | One pre-training experiment | Compare all three on the same unseen questions. Keep the existing default if the gate fails. |
| 4 | Compare model foundations (skipped) | 3.1, 10 | No new models in the current work. |
| 5 | Curate data and run supervised experiments | 5, 6, 6.1 | Require repeatable transfer to unseen families before preferences. |
| 6 | Preference optimization | 7 | Show gains over the best supervised checkpoint without new critical errors. |
| 7 | Additional domains and production controls | 0–4 and readiness criteria | Require approved definitions, access policies and independent domain tests. |
| 8 | Causal investigation of model failures | 8 | Reproduce a causal effect before editing a separate copy. |
| 9 | Specialized looped reasoning research | Remaining neural architecture work in 9 | Justify added complexity against the inference and state experiments in 2–3. |

## Current decision

Phase 3.0 is the name for the combined implementation of steps 1 through 3. It remains experimental. The [first comparison](logistics-model-planner.md) exposed silent omissions and incorrect topic changes. The [second comparison](parcel-condition-review.md) tests independent condition detection, new requests, edits and recovery after a refused edit. At least one previously correct result was lost. Keep the frozen planner as the default. [Phase 3.1](parcel-phase31-review.md) passed 48/64 fresh scenarios and 285/382 replay cases. The previous candidate passed 46/64 and 287/382. Phase 3.1 lost 30 previous replay successes and remains opt-in. Phase 4 is skipped. Phase 5 starts with data curation once the test families and failure categories are reviewed. Training requires a separate decision.

## The frozen starting point

Use the 6,718-delivery Olist replay anchored on December 19, 2026. Check [source and fixture digests](parcel-base.sha256) before each comparison. Stock Ministral 3 8B Instruct 2512 runs locally through MLX at 4-bit precision, temperature zero and seed 41. No adapter, training, second model or raw model SQL in phase 3.0. Keep the default separate from the opt-in candidate. Both use the same approved catalog and read-only database.

[Phase 6.1](standalone/results/ministral-phase-6-1-targeted-2026-12-20.md) passed 7/12 openings, 15/24 continuations and 3/12 complete branching scenarios. Broad adapter replacement lost ten previous successes. Carry forward the evaluation design. Do not change model weights or the parcel data on the strength of that trial.

## 1. Structured interpretation and evidence

Ministral selects the requested quantity, operation, event, population, comparisons, calendar window, grouping, ordering and output. Separately check each choice. Each non-default decision needs supporting words in the current question or a verified prior decision. Preserve the difference between a literal, its role and its comparison. A quotation proves that text exists. The verification pass must also judge its meaning and look for omitted conditions.

The application identifies authorized names, units and numeric literals. It checks complete bindings, compatible roles, boundaries, dates, denominators, permissions and required inputs. Unknown attributes, impossible ranges, multiple incompatible measures, ambiguous names and unsupported breakdowns must never silently broaden a query. Ask for missing inputs. Prohibit question-specific routing, phrase lists for intent and test examples in prompts.

## 2. Structured conversation updates

Let the model choose a new request, an amendment, a clarification or a return to general help. Apply explicit changes to one structured request. Retain evidence for inherited conditions and revalidate the whole state with current access and dates. Keep the operation, event, population, window, grouping, rank and missing inputs together. A new request resets the previous scope. A rejected revision must never become an accepted state.

Bind short-lived snapshots to the actor, workspace and page. Do not persist transcripts or replay transactions. Test corrections to corrections, two possible replies to each clarification, partial inputs, topic changes, pronouns, stale state, hypotheticals, tampering and erasure. Compare the final answer with an equivalent direct request. Cross-session memory and multiple simultaneous operational tasks remain separate work under the original memory policy.

## 3. Bounded verification and revision

Use another prompt with the same stock model. Check the user's full request against the selected fields, evidence, prior state and resolved plan. Check exclusions, reversed roles, unsupported requests, omitted conditions and the difference between travel time and reporting time. Reject unknown scope. Allow one specific repair of a correctable mismatch, then repeat all checks. Stop on disagreement, missing inference, unsafe actions, malformed replies or exhausted budget. Same-model checks can share mistakes.

Only the application authenticates, enforces access, compiles SQL and checks totals. Use parameterized read-only queries, timeouts and audit records. The database filters, joins and calculates. Display the applied dates, population, units and limitations. Measure gains and losses against the frozen baseline. Compare one pass and bounded repair before increasing the budget. Keep duplicate-action protections and recovery for interrupted saves.

## 3.1. Resolve disputed conditions and recover report state

Correct defects in the application before training. The earlier guard stopped some read-only report edits before inference. The inventory step also forced optional conditions into the proposal, making it impossible for the planner to disagree. Training cannot change either control path. The new experiment uses an independent reading of population, count event and ranking, one bounded resolution step with each conflict judged separately, and the same read-only catalog. Rejected proposals can be retried using the last approved snapshot without extending its life.

Keep semantic mistakes such as misunderstood paraphrases, implicit references and ambiguous time roles as candidate families for phases 5–6. Evaluate interventions against withheld families and retain both stock references. Phase 7 owns domain permissions and scaling. Phases 8 and 9 remain research.

## 3.2. Check full coverage, quantitative constraints and follow-ups

The [phase 3.2 evaluation](parcel-phase32-review.md) extends phase 3.1 with a check of each section in the context of the entire question, independent checks of time roles and numerical limits, and a model decision about how a reply relates to the current report. Keep the interrupted comparison as development material. Score 48 new scenarios separately from the 96 repeated scenarios. Use the same stock Ministral weights and authorized catalog. Keep the candidate opt-in and score both complete conversations and individual turns.

## 3.3. Preserve scope during edits and reset it for new topics

[Phase 3.3](parcel-phase33-review.md) uses the phase 3.0 planning and review steps, phase 3.1 action checks and one stock Ministral model. The model identifies a new calculation or an edit. A new calculation starts with no inherited filters. For changes, use a typed patch to replace values, carry forward unrelated conditions and require evidence before removing a restriction. Reject unsupported changes without advancing the snapshot.

The [completed comparison](parcel-phase33-review.md#results) scored 54/80 fresh scenarios, 433/590 historical scenarios and 18/24 browser checks for phase 3.3. It improved filter removal but lost 16 previous successes against 3.0 and 39 against 3.1 across the 670 scenarios. It failed the release criteria and remains opt-in. Keep phase 3.0 as the accuracy reference and phase 3.1 as the safeguards reference for phase 5. Reserve new scenario families for future evaluation. The default and the model weights remain unchanged.

## 4. Compare model foundations (skipped)

This comparison is outside the current plan. If reopened separately, compare the original shortlist of local models from source Phase 10 under comparable inference budgets. Hold the catalog, questions, data, tools, evaluation and permissions fixed. Report factual and arithmetic accuracy, memory, refusals, recovery, fluency, beginner help, hallucinations, offline operation, latency, peak memory and training feasibility. Changing the primary model requires a separate decision.

## 5. Improve the data and supervised training

Start with 200 reviewed conversations and scale toward the original 2,500 across nine categories. Include realistic incomplete language, conflicting units, typos, new names, corrections, unseen combinations and work interruptions. Split by scenario family before paraphrasing. Keep preference and final tests sealed. Test SFT-1 through SFT-5 separately for beginner help, ambiguity, memory, arithmetic and safety. Combine successful objectives in SFT-6. Follow the original staged QLoRA grid across rank, layers, learning rate, dropout, attention and MLP projections. Compare intermediate checkpoints and at least three seeds. Repeat the Phase 6.1 transfer and interference tests.

## 6. Preference optimization

Create 500–1,000 independently reviewed pairs after supervised transfer succeeds. Favor correctness, clarification, verified facts, honest uncertainty, corrections, brevity, safe recovery and approachable language. Include near-identical plans differing by a boundary, role, denominator, unit or retained filter. Include interrupted saves where the user must verify the result before retrying. Compare DPO, simpler preference methods and the best supervised checkpoint on untouched families.

## 7. Extend coverage and permissions

Expand logistics first. Each domain owns metrics, accepted dimensions, filter operators, units, event dates, relationships, formulas, invariants and a reference calculator. Accounting requires approved recognition, credit, currency and fiscal-period rules. HR requires effective dates, field and row access and protection from small-group disclosure. Enforce permissions outside the model. Use indexed reporting views, query budgets, permission-aware caching and measured scale tests. Keep user claims separate from saved facts.

## 8. Investigate causal mechanisms

WSP-1 locates repeatable activity associated with arithmetic errors, accepted contradictions, role reversals, forgotten corrections, excessive agreement, repetition and invented capabilities. WSP-2 tests temporary interventions against stock, matched random changes, prompting and adapters. WSP-3 permits a small reversible edit to a separately versioned copy only after causal replication. Retest reasoning, fluency, instructions, domain knowledge, retained cases and quantization. WSP-4 compares stock, supervised, preference, targeted edits and edits combined with a successful adapter. A correlation alone is insufficient.

## 9. Specialized looped reasoning

Compare bounded inference and structured state from phases 2–3 on conflicting quantities, multiple partial deliveries, corrected histories, inventory consistency and impossible stock movements. Measure accuracy, latency, memory and convergence at matched budgets. Consider a custom looped transformer for bounded algorithmic work only if those simpler approaches leave a reproducible gap. Keep it isolated from operational data.

## Evaluation and release

Freeze each version before looking at new results. Run every version on identical new questions. For phase 3.2 compare all four versions live, then replay the candidate on the 446 previous cases against the recorded outcomes for all three predecessors. Keep 83 established, 80 development and 40 formerly reserved cases separate. Report gains, lost answers, wrong scope or numbers, withheld answers, unsafe responses, guide routing, latency and full trajectories. Test partitions, subset monotonicity, unit equivalence and rate bounds. Include browser checks and independent human review. Once inspected, a set is regression material.

Any previously correct answer lost, new wrong calculation, access breach, missing verification or critical error blocks promotion. Keep the candidate opt-in until the losses are resolved on independent evidence. Preserve the wider 850-conversation goal and original production thresholds. Require at least 95% for knowledge, beginner help, ambiguity and end-to-end beginner workflows, 98% for corrections and memory, 100% for verified arithmetic and critical inventory calculations, and zero fabricated controls or actions, unsafe retries or critical mistakes.
