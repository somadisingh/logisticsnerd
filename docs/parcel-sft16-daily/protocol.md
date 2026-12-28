# Phase 5 final everyday evaluation

Compare frozen corrected Phase 3.3, the previous seed 109 coverage adapter (both109), and split 109 on the same new scenarios. Split adds the separate reference adapter only when the existing application requests a disputed reference decision. No training, model selection, prompt edits, question-specific routing or changes to the application. Do not use test results to change the panel.

## Design

Use 72 authored conversations in 18 families of four. Give equal space to warehouse and parcel operations, cost and parcel measurements, and delivery service. Each area has eight single requests, fourteen two-turn and two three-turn conversations. Include ordinary missing inputs, corrections, time changes, breakdowns, new requests and one unavailable detail per area. Each chat starts clean. Follow-ups use the actual state returned to that arm. Questions are fixed in advance even if a preceding answer fails. The panel describes familiar operations on the existing [Olist replay](../parcel-demo.md). These are synthetic requests. The mix does not estimate customer traffic.

Check new wording against the available earlier parcel training, development and evaluation questions. Reject word-set Jaccard similarity of 0.80 or more after masking numbers, both against that archive and within the panel. Similar tasks and business entities can recur. Verify every numeric expectation using PostgreSQL on the fixed replay. Seal the prompts, keys, code and model hashes before any inference. Only unlabelled requests go to the application.

Use the existing offline split runner with an isolated database per arm. Run all baseline decisions live. Reuse only unchanged structured stock decisions from this panel with an identical request digest in the verified baseline trace. Always run coverage and disputed reference decisions live in all three arms. Verify loaded tensors, per-call weights, prompts, decisions and application traces. No timing comparison.

## Scoring

The primary comparison is split 109 versus corrected 3.3 on complete conversations. Also compare previous 109 versus 3.3 and split versus previous 109. Use the existing frozen trajectory scorer. Every turn must pass. Numeric answers need the requested values and scope. Missing inputs require the expected field. Unsupported turns require the frozen non-execution and parcel response checks. Keep all scenarios including failures. Separate incorrect answers from withholding and poor clarification.

Report single and multi-turn performance separately, openings and follow-ups, numeric turns, and paired gains, losses and new errors. Summarize changes by work area. Report descriptive uncertainty on full-conversation differences using the existing family bootstrap and two-sided family sign-flip test. These use 18 deliberately authored families and one previously selected seed. They cannot establish performance across seeds or real traffic. This is the last Phase 5 evaluation for the paper.
