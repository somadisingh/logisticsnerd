# Phase 6 recovery pair review

## Scope

A second AI agent checked this synthetic material against the [existing output prompt](../../server/parcel-decisions.mjs) and [planner](../../logistics_persistence/semantics/planner.py) before fitting. The reviewer saw the family labels and alternatives. This process can catch ambiguities and contradictions but gives no blinded human agreement estimate. The reviewer did not read the recovery evaluation questions or model predictions and did not run inference.

The question alone determines which of nine output types applies on a standalone request. The selected quantity follows the value being compared, summed or ranked. For example, spending on trips over a duration limit still asks for freight charges. A count of late parcels still asks for a count. Estimates with missing measurements still ask for freight charges. A later stage handles missing details, name recognition, unsupported filters and plan verification. This review covers output intent only.

I read all 675 questions with their chosen and rejected output types. Training has 108 families and 540 comparisons. Development has 27 families and 135 comparisons. Each of the nine labels appears exactly 60 times on each side in training and 15 times on each side in development. All 32 distinct pairs of labels used in training have equal counts in both directions. The rejected labels are authored alternatives. Their distribution cannot estimate the model's actual errors.

Both alternatives are valid standalone output choices in every pair. For each of the 525 preferred analytics outputs at least one compatible measure occurs among the planner's legal variants. That check does not establish that all names, filters, units and dates resolve correctly. The other 150 preferred outputs cover guidance and unsupported quantities. I checked that definitions, examples and general conversation were separated from requests for figures. For carrier comparisons the relevant output depends on whether the user wants timeliness against a target, a count, cost, mass or duration.

## Changes during review

I asked the author to clarify journey length in hours, separate warehouse receipts from delivered parcel weights, remove conversational corrections from standalone mass examples, and specify labor hours, packaging shares and truck utilization as unsupported quantities. A question about the weight of a product alone could otherwise still ask for mass even when the necessary data is missing. I also flagged date and unit spellings that prevented the planner from offering the intended measure and one near paraphrase of an earlier request. All edits preceded fitting.

## Independence

The same author supplied both training and development material, a departure from the plan for separate authors. The five questions in each family share a scenario and direction of comparison. Treat them as correlated. Development uses separate families but shares terminology, entities, report types and the author's writing style. Some development tasks deliberately reverse the direction of training tasks, such as long versus short journeys when asking for charges and highest versus lowest freight cost on a route. These comparisons probe transfer within the domain. The separately authored application evaluation supplies the stronger test.

The [checker](../../scripts/p6r_review.py) tests each question against every other question and the earlier archive. It rejects word-set Jaccard similarity of 0.80 or higher after masking numbers under the existing split convention. A second test rejects identical token sequences after folding accents and case and replacing catalog names and numbers. Neither can exclude all semantic paraphrases or incidental resemblance. The checker reads only earlier panels. Verification against the recovery panel belongs to the separate evaluation process.

The prior archive contains 10,261 entries and 9,475 distinct strings. It includes previous training and evaluation material, the first Phase 6 pairs, and 24 previous browser requests. The checker explicitly confirms inclusion of every turn from the 670 historical conversations and both previously inspected 72-conversation panels. The archive digest covers its sorted distinct strings.

The largest Jaccard similarities were 0.600 against the archive, 0.591 within training, 0.400 within development and 0.458 between training and development. No identical masked templates were found. As a second check I compared contiguous sequences of masked tokens across the two partitions. The three shared six-token phrases were two route fragments and a date fragment. No seven-token phrase crossed the split.

## Shortcut checks

I asked for more unnamed parties in training and added route context in examples that ask for counts. I then checked three binary cues on every training contrast in both directions. None of catalog-name presence, any digit or question-mark presence perfectly separated either direction of any label pair. The catalog check folds accents and looks for complete names in the replay fixture. Digits also appear in warehouse codes and unit symbols.

These cues still correlate with preferred labels. For example, 52 of 60 training delay questions name a catalog entity, compared with 5 of 15 in development. Digits appear in 50 of 60 training and all 15 development carrier-performance requests. Grouping questions by the eight possible combinations of the three flags yields at least eight distinct labels per group in training and at least four in development. Summing the largest label count in each group gives 142/540 and 40/135 respectively. These are optimistic within-partition ceilings for those three flags alone. More elaborate linguistic shortcuts remain possible. No cue or family ID is used to select a model answer.

## Reproduction

Run `.venv/bin/python -B scripts/p6r_review.py` at the repository root. The review digest covers all six fields, both labels, and row and field order as compact JSON encoded in UTF-8 with Unicode preserved. The check binds the qualitative review to those exact questions and choices. Changing any field requires another review.

Archive SHA-256 `5521d9bee57d5d7fc4b5581c744c8ec077bd463237d2c487d97b22aff57f4c57`

Reviewed SHA-256 `a72cb0f430731754eace662eade65c80f546cc4c5b33de40b43491ccf4225573`
