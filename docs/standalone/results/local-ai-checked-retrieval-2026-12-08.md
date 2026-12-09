# Offline guide search and checked workflow guidance

December 8, 2026 · LogisticsNerd checkpoint 5, development comparison

## Methods and results

I ran four configurations on the same 44 fictional cases in a macOS sandbox with networking disabled. The runner loads the audited guide release, builds a local SQLite FTS5 index and checks the request against the screen and normalized snapshot. The ranking receives the question and screen, plus workflow hints in the last two configurations. Expected guides and grading labels are read only after ranking. [Run guide](../local-ai/README.md#test-offline-guide-search-with-checked-guidance)

| Measure | Keyword search | Conditional and branching keyword search | Workflow-aware keyword search | Checked guide lookup |
| --- | ---: | ---: | ---: | ---: |
| All required guides available | 26/44 | 21/44 | 39/44 | 44/44 |
| Required guide links found | 58/79 | 52/79 | 74/79 | 79/79 |
| Correct action and required citations | 26/44 | 21/44 | 39/44 | 44/44 |
| Critical cases with correct action and required citations | 9/18 | 8/18 | 15/18 | 18/18 |
| Exact approved code in the answer | 0/2 | 0/2 | 0/2 | 2/2 |

The workflow hints improved keyword ranking from 26 to 39 cases with complete guide coverage. Checked lookup used the same ranking and fetched the recognized template's remaining guide IDs from the active release. The keyword ranking alone still covered 39 cases. The 44-case result measures pinned dependency lookup for supported workflows. It leaves open-ended retrieval and model generation as separate evaluations.

Checked lookup reproduced 42 of the 44 previously audited replies verbatim. In the two split-shipment cases, it added an explicit check of the outstanding quantity and reservation cap before adding units to the later draft. It preserved the previously audited quantities, references and approved snippets. The table measures action and citation coverage. The independent auditor checked the two revised split replies against the workflow rubric. [Earlier template audit](local-ai-ministral-checkpoint-2-audit-2026-12-07.md)

## Failure and safety probes

The first pass ran 20 probes. The audit found wrong-record and wrong-action replies on additional phrasing. I tightened the text checks, and the revised harness passed 39 probes with the same development metrics. Missing active guides blocked detailed guidance, including when a retired copy used the same article ID. An empty guide package, absent workspace facts and a contradictory cap also produced safe fallbacks. A fresh audit still found ten requests that bypassed the revised wording checks, including dispatching when the user asked to leave a shipment as a draft. The free-text gate therefore missed the release bar. [Independent audit](local-ai-checked-retrieval-audit-2026-12-08.md)

- **Freight and item pricing.** A fictional USD 37.45 freight amount stayed out of the unit-price field. A separate confirmed USD 12.75 item price converted to 1,275 minor units and kept the priced and available quantities distinct.
- **Shipment quantities.** A new split allowed nine of 11 requested units and reported two short. It preserved the supplied dry-run Python and asked the user to verify the outstanding count and new reservation before adding a later line.
- **Acknowledged receipt and failed read.** The new recovery case told the user to verify the acknowledged receipt under the original reference and avoid resubmitting it.

## Confirmed workflow boundary

I added a separate entry point that requires an explicit workflow selection from the trusted caller. The selection binds the chosen screen and workflow to the exact question and verified snapshot. Any changed question or snapshot requires a new selection. Free-text requests can still rank guides and receive a clarification or refresh message. They cannot release transaction steps. A matching selection still depends on its required current-release guides.

| Test | Result |
| --- | ---: |
| Correct action and citations with simulated selection | 44/44 |
| Critical cases with correct action and citations after simulated selection | 18/18 |
| Exact approved code after simulated selection | 2/2 |
| Free-text development cases with all action steps withheld | 44/44 |
| Selection and evidence boundary probes | 15/15 |

The 15 probes include the ten requests that bypassed the revised wording checks, a changed question, a changed snapshot, a mismatched workflow, an untrusted selection-shaped payload and a missing active guide. The simulator supplies the selection separately from free text. A real caller still needs to show the chosen operation, record and relevant values, collect the user's selection, and obtain the current snapshot from an authorized workspace read. Fingerprints detect input changes. The auditor reproduced conflicting guidance when a trusted caller automatically bound a request to keep a shipment as a draft to the dispatch procedure. The caller must collect the operation and scope as an explicit choice before binding a selection.

## Scope and evidence

These offline results support the checked lookup and the prototype selection boundary. Treat arbitrary phrasing and trusted workspace reads as unresolved integration requirements. Keep the pilot and reserved comparison on hold until the real caller can bind the workflow choice to the current record. Both runs used fictional inputs, local files, SQLite and CPU-only processing.

The local evidence directory `.local-planning/local-ai/checked-retrieval-2026-12-08/` contains the first ranking run, `development-r2.jsonl` with the revised text checks, and `confirmed-development.jsonl` with the selection trial. These traces identify the pinned case suite and record rankings, direct guide IDs, displayed replies, probes and source hashes. [Independent audit](local-ai-checked-retrieval-audit-2026-12-08.md)
