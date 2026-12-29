# Pre7 structured plans and duration roles

The two training tasks share underlying standalone logistics requests. [The offline authoring module](../../scripts/pre7_plans.py) emits language and its intended fields together. It never predicts intent from a user's message. The live planner and model selector do not import the generator. There is no change to application routing, available operations or permissions.

| Decision examples | Training | Development |
|---|---:|---:|
| Plan requests | 1,770 | 354 |
| Plan families | 295 | 59 |
| Usable supported plans | 1,475 | 295 |
| Deliberately unsupported plans | 295 | 59 |
| Duration requests extracted from those plans | 1,428 | 294 |
| Duration families | 238 | 49 |
| Duration requests containing both roles | 498 | 108 |
| Reporting period labels | 1,272 | 240 |
| Journey time labels | 654 | 162 |

## Design

Each family contains five supported requests and one unsupported variation. Supported examples cover all 33 standalone measures. The 20 aggregate measures, five distinct counts and delivery count each contribute 50 training and 10 development examples. Seven specialty, movement or quote measures each contribute 25 and five. Requests include rotated metrics, entities, levels of grouping, overall results, individual winners, time windows, late and punctual subsets, mixed units and input limits.

Across summary families with bounds, each physical or journey dimension cycles through all five comparisons. This provides 104 examples per operator per dimension for training and 26 for development before specialized quote equalities and carrier deadlines. The order is independently varied for simultaneous constraints. Tokens include alternate mass and volume units. Lookbacks and journey limits share 32 distinct day counts in training and nine in development. Hours alone are a strong cue. The role task also includes combined reporting and journey limits where selecting the first duration as a lookback by position would fail.

Unsupported variations introduce missing attributes such as insurance, additional unanswerable quantities or unavailable grouping fields. Their valid siblings use the same measurement request. They deliberately condition on a permissive inventory so that a downstream planner sees examples of failed upstream screening. This is synthetic error exposure. Its incidence does not estimate production frequency. The current negatives do not cover the full range of invalid dates or contradictory bounds.

## Contract validation

For every question the builder obtains the genuine offer from the original application catalog with the December 18, 2026 reporting horizon. The [Node materializer](../../scripts/pre7_plans.mjs) calls the frozen inventory and proposal functions, captures the duration instruction only when the planner actually asks for that decision and serializes the exact question payloads in application field order. Every example uses a legal one-to-four-word inspection span selected by seeded sampling. Training supplies correct output units, rank, status and duration roles to the proposal. A live run must obtain those independently. Errors at those earlier decisions can make a correct plan unreachable.

Every target must pass the original schema validator. Positive plans are decoded with the existing proposal decoder and compiled through the original Python resolver. Any unbound literal, missing required detail or incompatible plan fails the build. The intent behind an unavailable clause is supplied by the author. Schema checks alone cannot certify that every phrase is unambiguous. All examples have an actual choice between rejection and at least one operation, although several subsequent fields are forced by the grammar. Training focuses on the available branching tokens.

## Independence and limitations

Plans hold out complete families, including each group of alternate bounds and its unsupported counterpart. For the aggregate, distinct and delivery-count tasks, development uses reserved metric and grouping combinations and separate outer phrasing. Specialty tasks reserve separate request wording. All tasks still share task vocabulary, catalog names, units, inequalities and many individual clauses. The duration task inherits the same splits as the source plan. Variation inside each family is deliberately correlated. These counts describe individual decisions, not independent conversations.

Across the four tasks the joint validator checked 1,315 normalized pre-existing user turns from the four historical panels and browser harness. No exact overlap or cross-split question was found. This check does not establish semantic independence. The existing evaluations are regression tests, and there is no new conversation benchmark.

Rebuild counts with `.venv/bin/python scripts/pre7_plans.py`. The combined ordered A and B digest from `pre7_common.digest(pre7_plans.build())` is `010f96b9222eb82358d18d9d5f4ec7c7a2841925f8c576e352b82bc95d7f3f7f`. The full joint checks are implemented in [pre7_common.py](../../scripts/pre7_common.py).
