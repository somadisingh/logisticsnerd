# Output selection data

The experiment asks the existing parcel planner to identify the quantity a standalone question requests. A time limit and a currency can both appear in a request for the average shipping price on quick journeys. The preferred response in that case is `freight charge`. The model must infer which quantity is the answer and which restricts the records.

## Source material and record format

The corpus is synthetic. One AI author wrote each question individually in five-question scenario families, using the existing parcel report contracts, catalog and option vocabulary. A second agent checked the material before fitting. The [review](review.md) documents changes, historical overlap checks and limitations. The separate evaluation author reserved conversation scenarios before the training corpus was complete. No example came from a test transcript, prediction or production traffic.

The questions appear literally in three modules covering [counts, charges and travel time](../../scripts/p6r_training_general.py), [size and unsupported quantities](../../scripts/p6r_training_sizes.py), and [service and help](../../scripts/p6r_training_service.py). Each module contains 225 examples. Blank lines separate families. A heading assigns the partition, preferred and rejected option codes, and family name. Each line below the heading is a complete model input question. There is no expansion by substituting names or numbers.

The [reader](../../scripts/p6r_data.py) emits the fields `id`, `split`, `family`, `question`, `chosen` and `rejected`. Only the question joins the application's ordered options and null previous request in the [prompt](../../scripts/p6r_prompt.mjs). IDs, families and labels never enter the user payload. Alternatives are exact option strings assigned during authorship. A rejection is one plausible mistaken interpretation. It need not be the runner-up under the frozen model.

## Sampling

| Partition | Families | Questions | Preferred per label | Rejected per label | Directed label pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training | 108 | 540 | 60 | 60 | 64 |
| Development | 27 | 135 | 15 | 15 | 27 |

In the training table, rows are preferred choices and columns are rejected choices. The codes identify the nine exact options in the reader. Each reverse direction has equal representation. The 20 questions preferring weight over volume cover four distinct scenarios, including a request for the heaviest small box and a request for lifting weight when cargo space is sufficient.

| Preferred | C | F | D | R | M | V | T | G | U |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C · Count | 0 | 10 | 10 | 10 | 5 | 5 | 5 | 5 | 10 |
| F · Freight charge | 10 | 0 | 10 | 5 | 10 | 10 | 5 | 5 | 5 |
| D · Late hours and fraction of transit time | 10 | 10 | 0 | 15 | 0 | 0 | 15 | 5 | 5 |
| R · Carrier performance | 10 | 5 | 15 | 0 | 0 | 0 | 15 | 10 | 5 |
| M · Weight | 5 | 10 | 0 | 0 | 0 | 20 | 5 | 10 | 10 |
| V · Volume | 5 | 10 | 0 | 0 | 20 | 0 | 5 | 10 | 10 |
| T · Transit duration | 5 | 5 | 15 | 15 | 5 | 5 | 0 | 5 | 5 |
| G · Guide | 5 | 5 | 5 | 10 | 10 | 10 | 5 | 0 | 10 |
| U · Unavailable | 10 | 5 | 5 | 5 | 10 | 10 | 5 | 10 | 0 |

Training emphasizes mass versus volume and the distinction between lateness, performance against a commitment and elapsed time. It omits direct comparisons of either physical quantity with each of delay and reliability. The full output vocabulary remains available on every question. All development contrasts also occur in training. Development tests new families and phrasing within these contrasts.

## How to interpret the evidence

- Each family shares a scenario and one label contrast. There are only three development families per preferred label. Treating all 135 questions as independent overstates precision.
- Training and development share an author. They also share the same valid catalog names, operations and English terminology. Some development families invert the ranking or threshold direction of a related training scenario. Use the separate application panel for the principal comparison.
- Names, digits, units and phrasing can still be predictive. Balanced choices prevent a constant label preference from winning more than half of the binary training comparisons on average. They cannot eliminate linguistic shortcuts or recover the frequency of real customer requests.
- An incomplete quote can still ask for a price. An incomplete carrier comparison can still ask for reliability. Coverage, missing inputs and execution remain separate checks. Help, conversation and requests for unsupported quantities are explicit controls.
- This corpus cannot establish that a model can edit earlier reports, resolve a follow-up or return the right answer. Those claims require actual conversation tests. Keeping earlier context out of the standalone task also excludes the continuation option.

Run `.venv/bin/python -B scripts/p6r_data.py` for counts and `.venv/bin/python -B scripts/p6r_review.py` for the locked review and archive checks. Neither command runs a model.
