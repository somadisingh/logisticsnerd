# Phase pre7 · disputed dialogue review

Workstream C trains one existing task. When the frozen application sends an exchange for disputed-context review, it supplies the previous accepted request or requests, the latest question and a quoted focus span. Only the three-way relation between the requests is supervised. The separate amendment check that protects possible writes, topic routing, focus selection, approval and execution remain unchanged.

## Corpus

| Source | Families | Requests | Continuation | Independent | Ambiguous |
|---|---:|---:|---:|---:|---:|
| New training scenarios | 34 | 1,530 | 510 | 510 | 510 |
| Earlier relation training | 42 | 112 | 56 | 42 | 14 |
| Development | 6 | 270 | 90 | 90 | 90 |

The [builder](../../scripts/pre7_dialog.py) specifies scenarios and labels offline. Each of 40 authored scenarios has five substitutions of familiar business names and measurements. Nine questions branch from the same one- or two-message history, three per relation. History alone therefore gives no class advantage in these new scenarios. Some literal questions deliberately recur across related histories. Development is held out by complete scenario, including all substitutions and branches. None of this material is an additional application benchmark.

A continuation revises an input, supplies a missing detail or requests another view of the same population. An independent question establishes its own request, possibly on the same customer, route or quantity. Ambiguous examples leave the applicable report, referent or intended inheritance unresolved, including contradictory instructions. These labels describe reference dependence only. A related request may still be impossible under the frozen patch grammar. In particular, a patch cannot switch the base measure. No reference classifier can resolve that limitation by itself.

The [earlier 112 rows](../parcel-sft16-split/training.json) come from the training partition only, verified against its original digest. The original 56 histories share 42 opening requests. All variants of each opening stay in one family. These rows include original model-selected spans. For new synthetic examples a deterministic label-independent draw selects two to four consecutive words from the question. This avoids another model pass but is a distribution difference from actual model-selected spans. The [frozen serializer](../../scripts/parcel5-context-relations.mjs) validates each quotation against the application's phrase choices and uses its exact system prompt, relation grammar and ordered user JSON. Only the three input fields enter the user message. There are no IDs, label hints or previous answers.

## Checks and limitations

The 1,912 decision payloads are distinct. There are 226 distinct training histories and 1,043 training question strings. Development contains 30 histories and 149 question strings. The combined checks reject normalized exact turns shared between training and development or with the existing application and browser panels. The largest masked word-set Jaccard similarity between development and training turns in this task was 0.571. Variants share family wording and are correlated. The synthetic class mix, prevalence of disputed requests and wording do not estimate user traffic. Examples were authored by an AI agent without independent human labeling.

Measure accidental carryover on independent requests and incorrect resets on continuations. Ambiguity is deliberately common and often overt in the training material. A lookup that picks the most frequent class at each question length would get 781 of 1,642 training labels correct when both fitting and measuring on training. Using only span length gives 623. Wording and length can still act as cues. Development performance does not establish that a disputed-context adapter improves completed conversations. The existing application comparison determines that separately.

Run `.venv/bin/python scripts/pre7_dialog.py` for counts. The compact ordered row digest under the shared training utility is `b6e2a775e18665d2b7860fb94922cc1d8a71eaac8dd0438bd0bc171ad6c0f012`.
