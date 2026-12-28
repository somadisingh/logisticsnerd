# Phase 5 final evaluation of everyday logistics conversations

**Both 109 models completed 45 of 72 conversations (62.5%). Frozen corrected 3.3 completed 37 (51.4%).** Both passed the same nine additional conversations and lost one, a net gain of eight or 11.1 percentage points. Five of the eight net gains came from warehouse and parcel operations.

For the paper, I recommend closing Phase 5 and proceeding to an exploratory [Phase 6 preference comparison](../logistics-planner-roadmap.md#6-preference-optimization). Use previous 109 as the simpler supervised starting point, keep split 109 as a separate comparator and retain corrected 3.3 in the application. The most useful next question is whether preferences help the model apply follow-ups correctly without increasing wrong answers or unnecessary refusals.

## Results on the same 72 new conversations

Every turn must pass for a conversation to count. The single and multi-turn rows partition the 72 cases. The two-turn and three-turn rows break down the multi-turn result.

| Measure | Corrected 3.3 | Previous 109 | Split 109 |
|---|---:|---:|---:|
| Complete conversations | 37/72 | 45/72 | 45/72 |
| Single requests | 18/24 | 22/24 | 22/24 |
| Multi-turn conversations | 19/48 | 23/48 | 23/48 |
| Two turns | 19/42 | 23/42 | 23/42 |
| Three turns | 0/6 | 0/6 | 0/6 |
| Correct individual turns | 78/126 | 88/126 | 88/126 |
| Opening turns | 57/72 | 61/72 | 61/72 |
| Follow-up turns | 21/54 | 27/54 | 27/54 |
| Numeric answers with correct scope | 70/115 | 80/115 | 80/115 |
| Appropriate requests for missing details | 5/8 | 5/8 | 5/8 |
| Unavailable requests left unexecuted | 3/3 | 3/3 | 3/3 |
| Conversations graded incorrect | 10 | 7 | 6 |
| Conversations graded withheld | 25 | 20 | 21 |

Both adapters passed 91.7% of single requests and 47.9% of multi-turn chats. All three models passed 39 of the 48 multi-turn openings. Follow-ups account for the difference in multi-turn completions. Six longer chats provide limited evidence about performance beyond two turns.

| Complete conversations by area | Corrected 3.3 | Previous 109 | Split 109 |
|---|---:|---:|---:|
| Warehouse and parcel operations | 10/24 | 15/24 | 15/24 |
| Freight and parcel measurements | 15/24 | 17/24 | 17/24 |
| Delivery service | 12/24 | 13/24 | 13/24 |

## What changed

- **Retaining a route.** In [DO-19](conversations.md#do-19--ops-route), the user changed the reporting period from two weeks to 30 days. Both adapters kept the IB01 to São Paulo route and returned 159 deliveries. Corrected 3.3 withheld the answer.
- **Avoiding a wrong count.** Previous and split 109 received 17 identical requests to resolve disputed references. Split changed three decisions to continuations. Only [DS-11](conversations.md#ds-11--service-on-time) changed the displayed response. Previous 109 and 3.3 reported 123 late Pico Express deliveries across all accounts and 182 days. The request concerned Azul Market in November, with five late deliveries. Split asked for clarification. It gained no additional completed chat.
- **One lost pass.** In [DS-12](conversations.md#ds-12--service-on-time), the user switched shippers. Both adapters returned the top warehouse instead of the requested total. The number happened to be 32 either way. The frozen scorer correctly penalized the different scope. Incorrect grades cover both numerical and report-selection errors.

All 230 numeric answers graded as passes across the three runs matched the [PostgreSQL reference](postgres.json) verbatim. Each model responded to the three unavailable requests with a generic clarification. The score credits withholding the calculation and does not establish that users received a useful explanation.

## Interpretation for the paper

Both adapters improved seven of 18 families, tied ten and regressed on one. For split versus 3.3 the paired family sign-flip test gave **p = 0.0625**. The 95% percentile interval from 20,000 whole-family bootstrap draws was +2.8 to +20.8 percentage points. The two procedures treat the small set of families differently. The exact test did not reach the 5% threshold. Previous 109 had the same pass changes. These comparisons share the same cases and coverage weights.

The [earlier 96-case evaluation](../parcel-sft16-context/README.md) found 52, 53 and 54 passes for the previous coverage adapter at seeds 41, 73 and 109, against 50 for 3.3. The [separate 48-chat evaluation](../parcel-sft16-split/README.md) found 14, 16 and 17 passes for 3.3, previous 109 and split 109 respectively. On the archived 670, both 109 models scored 526 versus 499 for corrected 3.3, with four lost passes and six newly incorrect cases. These are separate comparisons. They support investigating preferences while leaving the production release criteria unmet.

The final panel used one previously selected seed. It tests new wording on familiar operations. It cannot establish performance on real user traffic, across seeds for split, or on entirely new logistics domains. Reserve new families for the next evaluation and treat these inspected cases as regression material.

## Verification

The [protocol](protocol.md) and [evaluation lock](evaluation-lock.json) fixed the 18 families, 126 prompts, scoring and model files before inference. All 50 files in the corrected manifest matched `parcel-phase33-corrected-baseline` at `e5d101540e6304613294ff3ad0c62b94b4cab9e4`. The maximum number-masked word-set overlap against 9,420 earlier entries was 0.692, below the predeclared 0.80 cutoff. The chats were authored for this test using the [6,718-delivery Olist replay](../parcel-demo.md), which includes simulated warehouse activity and remapped accounts.

The application ran in independent local databases. Coverage and disputed-reference decisions ran live. The two adapter runs reused only byte-identical requests to unchanged structured stock stages from this panel. All 109 shared coverage requests between the two adapters produced identical decisions. The trace checks and a second scoring pass reproduced the [saved results](results.json). No training, prompt changes, question-specific rules or application changes were made.

[Read all 72 conversations and compare replies](conversations.md)
