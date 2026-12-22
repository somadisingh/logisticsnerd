# First stock Ministral evaluation for logistics

**Historical evaluation.** The [latest condition and conversation evaluation](parcel-condition-review.md) supersedes these results for the experimental planner. The earlier candidate is identified by its digest in the [archived results](parcel-phase-results.json). The phases 1–3 candidate improves some numerical questions and clarification branches. It still drops unsupported conditions, loses prior successes and confuses topic changes with follow-ups. The [nine-phase plan](logistics-planner-roadmap.md) requires these failures to block promotion.

Use `npm run demo:planner` for the frozen planner. The opt-in command `npm run demo:evidence` now runs the newer experiment. Both run locally. Check the displayed measure, dates and filters before relying on a result. The default also makes errors.

## Results

| Test | Retired reference | Frozen planner | Revised phases 1–3 |
| --- | ---: | ---: | ---: |
| Professor examples | 5/5 | 5/5 | 5/5 |
| First ten variations | 10/10 | 10/10 | 10/10 |
| All established cases | 83/83 | 65/83 | 64/83 |
| Earlier development | 39/80 | 63/80 | 60/80 |
| Formerly reserved | 14/40 | 30/40 | 31/40 |
| **Regression set** | 136/203 | 158/203 | 155/203 |
| **New scenario set** | — | 52/81 | 51/81 |
| **Separate conversation holdout** | — | 5/18 | 9/18 |
| Shared browser session | 24/24 | 18/24 | 10/24 |

The professor examples and the first ten variations are subsets of the established cases. The browser test sends different wording in one continuous conversation. The retired column contains recorded outcomes only. A dash means there was no run. See the [per-case results and failed browser prompts](parcel-phase-results.json).

- On the 203 regression cases, the candidate had 28 gains and 31 losses against the frozen planner and 53 gains and 34 losses against the retired reference. The candidate gave 29 wrong answers, withheld 17 and missed 2 help-routing controls. The frozen planner gave 18 wrong answers and withheld 27.
- On the 81 new scenarios, the revised candidate had 14 gains and 15 losses against the frozen planner. It gave 10 wrong answers and withheld 20. The frozen planner gave 12 wrong answers and withheld 17. The median turn time for answerable cases was 2.63 s versus 2.64 s for the candidate and baseline respectively.
- On the separate 18-conversation holdout the candidate had 6 gains and 2 losses against the frozen planner. A conversation passes only when every turn passes.
- The candidate passed 9 of 15 earlier two-turn conversations and 1 of 10 longer conversations in the new scenario set. The frozen planner passed 2 of 15 and 0 of 10 respectively.
- Ministral approved 252 of the 253 proposals it reviewed, including some with missing conditions. No revised proposal reached a second review during live testing. Unit tests cover both accepted and rejected revisions.

## Where the difference comes from

| New scenarios | Frozen planner | Revised phases 1–3 |
| --- | ---: | ---: |
| Report variants | 15/15 | 12/15 |
| Numerical aggregates | 4/12 | 8/12 |
| Conditions and grouping | 14/17 | 10/17 |
| Event dates | 2/6 | 5/6 |
| Unavailable information | 11/12 | 6/12 |
| Access and help controls | 6/6 | 6/6 |
| Full conversations | 0/10 | 1/10 |
| Equivalent direct requests | 0/3 | 3/3 |
| Holdout · clarifications | 1/6 | 6/6 |
| Holdout · corrections | 0/5 | 1/5 |
| Holdout · added filters | 0/3 | 0/3 |
| Holdout · topic switches | 2/2 | 0/2 |
| Holdout · unsupported follow-ups | 2/2 | 2/2 |

The candidate correctly returned the minimum volume for each buyer when the baseline ranked buyers and kept only winners. In another request the user asked for Rio deliveries requiring a signature. The dataset has no signature field. The candidate returned 1,614, the count for the entire city. A valid quotation for the count and a valid city filter did not account for the missing condition.

In the shared browser session, a shipper question after a customer report was interpreted as an edit to the customer report. The candidate asked the user to choose one party. A separate numerical check of the shipper question passed. This is why both isolated accuracy and complete conversations matter.

The next experiment should independently inventory the user's requested conditions before showing the model any proposed plan. Compare the inventory with the resolved scope and withhold unsupported requests. Test unrelated topic changes alongside corrections of the same field. Keep each new evaluation family separate from development examples.

## What changed

The normal [planner](../server/parcel-planner.mjs) uses stock Ministral to select an output category, construct a catalog request and review it. The [candidate](../server/parcel-evidence.mjs) also uses stock Ministral. Both use the [same application compiler](../logistics_persistence/semantics/planner.py) and [read-only calculations](../logistics_persistence/semantics/execute.py).

1. **Decisions and evidence.** The model chooses a measure, event, grouping, order, dates and comparison roles from the authorized schema. The application inventories typed literals and known names and checks quotation membership. A fixed quantitative role must cite the corresponding literal. The catalog separates a lookback from a travel deadline. Unsupported inputs and unverified claims can stop execution.
2. **Conversation state.** The model decides whether the latest message starts a request, amends the current one or needs clarification. One amendment changes only selected fields. Its operation inherits the original evidence. A new request clears that state. The application replays the structured selections under current access and compares them with the saved plan. Snapshots are encrypted, bound to the identity and page, limited to five accepted turns and expire after ten minutes. This is a single active report. Some operations, including removal of an earlier condition and editing one side of a range, still require a restatement.
3. **Verification.** The code validates the plan without running the report. A separate prompt asks the same model to check the plan against the question, evidence and prior scope. A correctable grouping, ranking, period or filter error permits one targeted revision with new validation and evidence. Other disagreements stop the request. An unavailable model produces no parcel calculation. The database receives only parameterized queries generated by the application.

The application retains its read-only guard, literal parsing, catalog definitions, permissions and numerical checks. No branch selects an analytics interpretation by matching a test question. The retired interpreters, SQL experiment and related routes are absent from the app. Only the dedicated local parcel workspace exposes the planning API.

## What the scores mean

The historical comparison uses the [recorded per-case classifications](../scripts/parcel-reference-scores.json). The scorer checks a digest of the original questions and independent answer keys. The retired interpreter cannot be run on new prompts. The stock baseline was run live on the new tests and the browser checks. Both live versions use Ministral 3 8B Instruct 2512, MLX 4-bit weights, temperature zero and seed 41. The runtime verifies both stock weight shards. We trained no adapter and made no changes to the Olist fixture.

The numerical tests use the December 19, 2026 replay through December 18 in São Paulo. The [reference calculations](../scripts/parcel-eval-reference.py) read the fixture independently of application SQL. Browser checks use a rolling demo with a shared conversation. They test displayed text, source, verification status and inference. The scope and wording differ from the individual numerical cases.

The 81 new scenarios contained 104 turns. No complete normalized conversation repeated any of 731 earlier cases. The first complete candidate scored 146/203 and 50/81, including 0/25 complete conversations across both sets. It passed 11/24 browser checks. These results informed a change to the conversation path. The original 81 cases became regression material at that point.

All 25 conversations were rerun with the revised candidate. For the other 259 cases, replaying recorded stock model decisions through the updated controller and temporary PostgreSQL database reproduced 190 answers, 47 clarifications and six handoffs to help. Sixteen cases bypassed parcel planning. These replays check handling of the recorded decisions. They do not measure inference variability. An additional 18 conversations with 38 turns were held apart from this change, with both versions tested live in alternating order. None repeated any of the 812 earlier conversations. The new questions are synthetic and include related variants, so their pass rates do not predict the rate on real customer traffic.

A wrong value, unit, grouping or required condition can fail a numeric case. The new conversations require every turn to pass, including intermediate corrections and clarification prompts. Withholding an answer fails an answerable case. A rejected request, an incorrect result and a help-routing mismatch are tracked separately. The historical scorer is more permissive about the wording of refusals and checks the first and last result of the original two-turn cases. No aggregate improvement overrides an individual loss.

## Engineering checks

The production build, 629 JavaScript tests, 133 Python unit tests, 28 API tests, 132 PostgreSQL tests and eight hosting checks passed. These checks are distinct from model quality. The PostgreSQL suite independently verifies delay denominators, freight comparisons, warehouse documents, permission changes, corrections and 1,000 weight-boundary and time-window queries. The freight reference originally included open shipments. Restricting the independent comparison to delivered events in the replay window brought it into line with the metric definition, without changing the calculation.

The fixture rebuilt byte for byte from the cached Olist archive. See the [data source and limitations](parcel-demo.md). Ruff reports one pre-existing unused import in the frozen SQL compiler. Its checksum is unchanged.

## Reproduction

The original per-case classifications remain in [the archived results](parcel-phase-results.json). The experimental code has changed. See the [latest instructions](parcel-condition-review.md#reproduction) for running the same regression questions on the new implementation.
