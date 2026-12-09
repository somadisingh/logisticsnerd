# Standalone LogisticsNerd knowledge and evaluation data

This bundle supports the [offline retrieval exploration](../local-ai-pilot.md#offline-product-knowledge-exploration). It contains product guidance verified against the standalone checkout and fictional cases for comparing retrieval and model responses.

| File | Use |
| --- | --- |
| [manifest.json](manifest.json) | Identifies the app version, source revision, exact source-file hashes and data-file hashes. |
| [knowledge.json](knowledge.json) | The frozen first release used by the offline benchmark and its pinned development cases. |
| [knowledge.2.json](knowledge.2.json) | The current product guide release for Ask LogisticsNerd and its Shipping split panel. |
| [questions-development.json](questions-development.json) | Questions for testing the harness and tuning retrieval. Includes the ten questions from the previous benchmark. |
| [questions-holdout.json](questions-holdout.json) | Questions for scoring frozen configurations. Includes a synthetic retired guide for the release-isolation case. |

## Build the index

Verify the release ID and hashes in the manifest. Index each article as one record so its prerequisites, instructions and constraints stay together. Use the title, summary, aliases, prerequisites, steps and constraints as searchable text. Keep the article ID, area, routes, scope, related IDs and source references as metadata. The article ID is stable across compatible revisions of the same topic.

The guides document the shared product. Current orders, stock, reservations and shipments come from a separate, permission-checked read path. For this benchmark, supply only the case's fictional snapshot in place of live data. Use the application to compute exact quantities or limits when integrating the assistant.

## December 9 product guide revision

| Audit finding | Changes in the current release |
| --- | --- |
| Order and demand-line identity | Added a guide that connects the Business order's **Record** number to the internal Purchasing order reference and explains when to stop before selecting a demand line. The demand and allocation guides now carry the identity checks and show where to find **Required by**. |
| Approval | Added the usable-free-stock, remaining-shortage, approval permission and quote checks. The guide identifies facts missing from the browser tables and distinguishes authorization from an employee record. |
| Receipt entry and recovery | Added the source of the three receipt IDs, the outstanding limits, **Add received portion**, and the difference between acknowledged saves and failed refreshes. Aggregate progress alone cannot verify a particular receipt. |
| Related browser controls | Updated Business setup, master records and order forms. Added Shipping's failed-selection recovery and clarified usable stock versus ledger stock. |

The remaining coverage matrix includes hosted access, additional demo controls and provider-specific recovery. The current release addresses the audit's high-impact Purchasing and receiving gaps. It requires a verified record match before the guide can safely proceed with record-specific instructions. The first release and corresponding benchmark results remain reproducible. [Independent audit and coverage matrix](../results/local-guide-corpus-audit-2026-12-08.md#user-visible-coverage)

## Verify current records in the local guide

Choose the records in the app first. In **Record context** in the chat, select the matching task:

- **Selected allocation lines** reads the purchase line, demand line, customer order, remaining shortage and usable stock.
- **Selected purchase for approval** reads the draft and verifies current status, allocations, shortage, usable stock and the configured approver. Quote and other approval prerequisites still apply.
- **Selected receipt line** reads the approved line and its outstanding quantities by purchase and customer allocation. A physical delivery still needs its own document reference and verification.
- **Selected order and shipment** reads the order, live reservation caps and matching shipment status. The existing **Plan a split shipment** review is also available.

Only explicit selections go through the record verifier. The app reads a local PostgreSQL snapshot under the existing workspace credentials and sends the necessary facts to the local model. The guide rereads the selected records before displaying guidance. Verified record details are omitted from saved chat history.

For submission steps, fill in the matching workspace form and open **Review a form action** in chat. Choose **Save allocation**, **Create shipment draft**, or **Dispatch shipment**. Check the action and verified identifiers, then confirm to see the instructions. The app checks the records again and requires a new review if the selection or checked state changes. The review itself is read-only.

General chat provides explanations and preparation. Approval guidance is a partial check until an authorized approver verifies the remaining terms. For an uncertain receipt, reconcile the original delivery reference before any new submission.

## Run the offline harness

From the repository root, use Python 3.11 or newer with SQLite FTS5. The macOS wrapper starts an isolated Ollama process, restricts network access to loopback, and stops the process when the command ends. It uses the cached benchmark runtime and model directory by default. Set `LOGISTICS_BENCH_OLLAMA` or `LOGISTICS_BENCH_MODELS` if those paths differ. Semantic and hybrid search use the pinned EmbeddingGemma 300M Q8 package. Keyword search uses SQLite BM25. [EmbeddingGemma package](https://ollama.com/library/embeddinggemma/tags) · [SQLite FTS5](https://www.sqlite.org/fts5.html)

```sh
python3 scripts/benchmark-local-ai.py matrix
bash scripts/run-local-ai-benchmark.sh prepare --split development \
  --config conditional-branching.hybrid.retry --case d13-receive-free-stock \
  --output .local-planning/local-ai/smoke-plan.json
bash scripts/run-local-ai-benchmark.sh run \
  --plan .local-planning/local-ai/smoke-plan.json \
  --results .local-planning/local-ai/smoke-results
python3 scripts/benchmark-local-ai.py report \
  --plan .local-planning/local-ai/smoke-plan.json \
  --results .local-planning/local-ai/smoke-results \
  --output .local-planning/local-ai/smoke-scorecard.json \
  --review-output .local-planning/local-ai/smoke-review.json
```

Skipping the `--case` and `--config` filters prepares the full chosen split. The held-out plan has 925 retrieval jobs reused across the four models for 3,700 model replies. Keep the plan file and results directory together. Run one model at a time, or use `--model` to run and resume models separately. A repeated run skips completed replies and preserves invalid output for scoring. Use `--retry-errors` for recorded runtime failures. Use new plan and output paths when changing the corpus, cases or harness.

The scorecard records source coverage, schema validity, decision accuracy, citations, latency and sampled GPU memory. The review file adds each raw reply and its expected checks for human review. Set each `covered` entry to true when the reply meets that requirement. Set each `violations` entry to true when the reply makes the corresponding mistake. Leave incomplete rows null. Pass the edited file with `report --reviews` to score completed reviews.

For another platform, the Python CLI can connect to a dedicated local-only Ollama instance with `--url http://127.0.0.1:11437` before the subcommand. Model weights and the embedding package must already be cached. The macOS wrapper is the verified launch path for this checkout. [Local Ollama setup](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)

## Screen one new model on the Mac

From the repository root, pick one command and wait for it to finish before starting another. Each command uses the existing Ollama 0.40.21 runtime, downloads the selected model if needed, then switches to a loopback-only server for the 20 saved prompts. The screen reuses the original four models' 80 saved replies so each new model can be compared on the same cases. [Candidates and priority cases](../local-ai-pilot.md#screen-more-open-weight-models)

```sh
caffeinate -i python3 scripts/screen-local-ai.py --model ministral-3:8b-instruct-2512-q4_K_M
caffeinate -i python3 scripts/screen-local-ai.py --model granite4.2:8b-q4_K_M
caffeinate -i python3 scripts/screen-local-ai.py --model nemotron-3-nano:4b-q4_K_M
caffeinate -i python3 scripts/screen-local-ai.py --model olmo-3:7b-instruct-q4_K_M
caffeinate -i python3 scripts/screen-local-ai.py --model phi4-mini:3.8b-q4_K_M
caffeinate -i python3 scripts/screen-local-ai.py --model lfm3:1.7b-q4_K_M
```

Press Ctrl+C to pause. Run the same command to resume. Each completed reply is saved as it arrives. Replies that fail format validation are kept for comparison. Use `python3 scripts/screen-local-ai.py --check` to validate the saved inputs without starting a model or downloading weights.

The shared output directory is `.local-planning/local-ai/model-screen/`. `scorecard.json` and `review.json` include the saved controls and each candidate as it finishes. `results/answers/` also contains each reply's full latency, token counts and times, sampled loaded memory, and CPU time when the Ollama process tree stayed stable. Process RSS is a sum for that process tree and is separate from system-wide peak memory. `artifacts/` records full model digests, package sizes and runtime settings. `logs/` holds the download and runtime logs for each model.

## Run the full comparison for Ministral

```sh
caffeinate -i python3 scripts/screen-local-ai.py --full --model ministral-3:8b-instruct-2512-q4_K_M
```

This mode checks the exact model digest recorded in the screen and runs all 37 cases across the 25 original retrieval configurations. It uses the frozen prompt order and generation settings, with one request at a time. All 925 Ministral replies come from this run. The 3,700 original control replies are reused in the combined scorecard. Repeat the command after Ctrl+C to resume. Output is in `.local-planning/local-ai/model-full/ministral-3-8b-instruct-2512-q4_K_M/`. Add `--check` to verify the inputs from disk.

## Run the Gemma QLoRA trial

For the corrected trial, use the cached Gemma checkpoint and Python environment from the completed first run. On Apple Silicon, run one command at a time from the repository root.

```sh
python3 scripts/gemma-qlora.py preflight
caffeinate -i python3 scripts/gemma-qlora.py baseline
caffeinate -i python3 scripts/gemma-qlora.py smoke
caffeinate -i python3 scripts/gemma-qlora.py train
caffeinate -i python3 scripts/gemma-qlora.py adapted
```

- `preflight` checks every training and validation row through the actual MLX training loader. It verifies that the no-thinking inference prefix exactly matches the masked prefix and that the entire target JSON is supervised. It also checks the response grammar against valid and invalid samples and tests the MLX logit mask with synthetic values. It loads the cached tokenizer only. If needed, it downloads the checksum-pinned 3.1 MB LLGuidance wheel into the new run's folder. [MLX LM 0.32.2](https://github.com/ml-explore/mlx-lm/releases/tag/v0.32.2) · [LLGuidance wheel](https://pypi.org/project/llguidance/1.9.1/#llguidance-1.9.1-cp39-abi3-macosx_11_0_arm64.whl)
- `baseline` runs preflight again, then generates the stock Gemma replies. `smoke` runs two training iterations on the longest examples. Review elapsed time, peak process memory and system swap before `train`, which starts a fresh 80-iteration run at `1e-5`. The 4-bit base weights stay frozen. The adapter updates the query and output projections of the final four layers.
- `adapted` reruns the same 16 fresh cases with the trained adapter. Both evaluations use the same verified facts, guide excerpts, checkpoint, prompt and response grammar. The grammar constrains the decision enum, field names and allowed guide IDs. Judge workflow correctness separately using the blind review. Evaluation and training run with network access blocked. [Pinned Gemma checkpoint](https://huggingface.co/mlx-community/gemma-4-12B-it-4bit/commit/73bcf09092aa277861d5a191b989b666f7f32e8f)

The 52 training and 8 validation rows are byte-identical to the first trial. The earlier MLX training defaults enabled thinking while evaluation disabled it. The corrected template matches the evaluation prefix for every row. The 16 fresh fictional test cases cover four examples each of `guide`, `clarify`, `refresh` and `unsupported`. They live outside the training directory. The original trial used prompted JSON and a separate test set. Compare the corrected stock and adapter runs to measure what the adapter adds under constrained decoding. A later retrieval benchmark can check performance with guides selected by search.

Output is in `.local-planning/local-ai/gemma-qlora-aligned/`. The first run and shared assets are in `.local-planning/local-ai/gemma-qlora/`. Each evaluation saves raw replies, schema checks, latency, tokens and MLX peak memory. Training stores each attempt's config, log and checkpoints. The paired evaluation produces `blind-review.json` and `blind-review-key.json`. Repeating an interrupted evaluation continues from its saved replies. Repeating an interrupted training phase starts a fresh attempt. Use `--assets` for a completed original run in a different location or `--output` for a new trial directory.

## Run the Ministral QLoRA trial

From the repository root, run each command separately. This trial reuses the pinned MLX Python environment from Gemma.

```sh
python3 scripts/ministral-qlora.py preflight
caffeinate -i python3 scripts/ministral-qlora.py baseline
caffeinate -i python3 scripts/ministral-qlora.py smoke
caffeinate -i python3 scripts/ministral-qlora.py train
caffeinate -i python3 scripts/ministral-qlora.py adapted
```

Preflight uses the tokenizer, checks Ministral's native chat template through the real MLX training loader, and tests the JSON decoder with synthetic logits. The first baseline fetches about 5.6 GB of public MLX weights when the two pinned shards are absent and verifies both SHA-256 checksums. The checkpoint is separate from the Ollama version. Setup downloads precede network-blocked generation and training. [Pinned 4-bit Ministral checkpoint](https://huggingface.co/mlx-community/Ministral-3-8B-Instruct-2512-4bit/tree/182f003f01daa75f9de0f2c4d379722fd0bc1c61) · [MLX LM text model support](https://github.com/ml-explore/mlx-lm/blob/v0.32.2/mlx_lm/models/mistral3.py)

The trial uses the same 52 training rows, eight validation rows and 16 paired evaluation prompts as corrected Gemma. It keeps the same output schema constraints, reply limit, LoRA rank and layer selection, and runs 80 iterations at `1e-5` after a two-iteration smoke test. Each model uses its own tokenizer and chat template. Review workflow accuracy and material mistakes separately from JSON validity. The evidence is preselected, so results measure how the model uses supplied guides. Artifacts are in `.local-planning/local-ai/ministral-qlora/`.

After `adapted` completes, evaluate the earlier Ministral checkpoints with one command:

```sh
caffeinate -i python3 scripts/ministral-qlora.py checkpoints
```

This runs the saved 20-, 40- and 60-iteration adapters sequentially under the same offline decoder. It reuses stock and 80-iteration replies. The `checkpoints` directory contains `scorecard.json`, the five-way blind review, and the raw replies from each earlier checkpoint. Repeat the command after Ctrl+C to continue from saved replies. Use these 16 cases to diagnose the checkpoints and use fresh cases to confirm a checkpoint selected from the comparison.

## Run the expanded Ministral trial

The independent repository audit found 34 distinct questions in the original 52 training rows. All four clarification rows asked about an ambiguous shipment item, and validation had no `refresh` or `unsupported` cases. The original adapter lost correct decisions for both reservation choice and receipt identity, and stock also gave incorrect advice about making up a delivery reference. Those are workflow failures even when the model's JSON and decision label are valid.

The expanded corpus has 96 training examples in 24 families, 24 validation examples and 24 fresh final cases. Each split is evenly balanced across `guide`, `clarify`, `refresh` and `unsupported`. Training uses all 31 guides. Each training family gives similar guide context for all four decisions and varies the facts that should change the response. The cases include source-file references and use fictional records. The controlled changes cover real delivery references, closed receipt forms and lost keys, successful writes followed by failed reads, failed order selection, eligible quantities, quote ambiguity, and exact copyable code. Both stock and adapted runs use the same expanded instruction and schema. [Fictional case records](adapter-expanded-cases.jsonl) · [Receipt workflow](../../../src/purchasing.ts) · [Shipping workflow](../../../src/shipments.ts)

Run these one at a time. The expanded trial reuses the pinned weights and environment and writes to `.local-planning/local-ai/ministral-qlora-expanded/`.

```sh
python3 scripts/ministral-qlora.py preflight --expanded
caffeinate -i python3 scripts/ministral-qlora.py baseline --expanded
caffeinate -i python3 scripts/ministral-qlora.py smoke --expanded
caffeinate -i python3 scripts/ministral-qlora.py train --expanded
caffeinate -i python3 scripts/ministral-qlora.py checkpoints --expanded
```

The full run starts from stock, uses rank 8 at `1e-5`, and saves every 100 iterations through 500. It compares the checkpoints on 16 familiar diagnostic cases. This trial reruns stock with the revised instructions to give the adapters a matched control. The diagnostic rubric distinguishes a known browser filter explanation from a request to bypass that filter, and distinguishes a failed order switch from a confirmed selection with stale data.

Use `checkpoints/blind-review.json` to choose at most one adapter based on critical workflow errors, checklist coverage, per-decision accuracy and latency, in that order. `checkpoints/scorecard.json` shows the automated metrics. If an adapter earns a final comparison, pass its selected iteration to `final`. The command records the selection before generating either reply on the 24 fresh cases and prevents switching checkpoints on that run. For example, if the diagnostic review selects iteration 200:

```sh
caffeinate -i python3 scripts/ministral-qlora.py final --expanded --select-iteration 200
```

Keep stock if the trained reply introduces critical errors or loses workflow accuracy at comparable latency. These controlled cases preselect the guide evidence. Evaluate the chosen setup with actual offline retrieval before a pilot. Compute exact caps and conversions in application code, preserve verified identifiers, gate stale or missing state and insert approved snippets verbatim when you connect the chat to product data.

## Check the development workflow harness

These commands use the audited 44-case development suite and the matching guide release. The harness verifies their digests and loads only that development material. It runs on Python's standard library. [Development cases](ministral-development-v2.json) · [Scoring rubric](ministral-development-rubric.md)

```sh
python3 scripts/local-ai-development.py check
python3 -m unittest discover -s tests_python -p 'test_local_ai_*.py'
```

The fact adapter maps fixture aliases to a versioned snake-case schema. It preserves exact identifiers, separates unknown values from zero, and suppresses shipment calculations and code when the active order state is stale. Available-to-plan math uses the existing reservation read model's remaining quantity and draft commitments. Free stock uses on-hand minus reserved. Only confirmed USD per-unit amounts are converted in this fixture adapter. It rejects contradictory totals or aliases, non-integer quantities, invalid dates, and fractional USD minor units. The approved Python is copied only if it exactly matches the trusted dry-run template for the current cap and request. [Reservation and stock read model](../../../logistics_persistence/fulfillment.py#L22) · [Purchase form](../../../src/purchasing.ts#L92)

The renderer uses checked facts, current guide IDs and fixed templates for the covered workflows. It yields a focused question or a recovery message when required evidence is missing. The 44-case `check` verifies the rendered decision and guide IDs against the audited rubric. Full workflow completeness and the behavior of model-generated text are separate evaluations. The displayed guidance comes from the deterministic renderer, with the model's raw wording preserved separately for review. This harness has no live workspace adapter or write tools.

`prepare` exports the prompt inputs for later comparisons. Both old prompts are available through `--prompt original` and `--prompt expanded`. `--facts original` and `--facts normalized` allow a fact-format comparison with the prompt and guide order held fixed. Case IDs and run metadata remain outside `messages`, and rubric and source pointers stay out of the model input.

```sh
python3 scripts/local-ai-development.py prepare --prompt original --facts normalized --output /tmp/ministral-normalized-inputs.jsonl
```

`render` accepts one JSONL row per development case with `caseId`, `inputSha256` from `prepare`, and the saved reply as `raw`. Use the same `--prompt` and `--facts` settings for both commands. The digest checks which input the reply is associated with. The record keeps the original reply, its schema and citation checks, and the deterministic result in separate fields. Use a new output path each time. `prepare` and `render` perform local file processing.

```sh
python3 scripts/local-ai-development.py render --prompt original --facts normalized --raw-file /tmp/ministral-raw-replies.jsonl --output /tmp/ministral-checked-replies.jsonl
```

## Compare the original and expanded stock Ministral prompts

From the repository root, run each command after the one before it exits. The check verifies the local tokenizer, grammar and both input batches without inference. The two runs use the existing stock model, Python environment and decoder on Apple Silicon macOS. Both use the same 44 original fact objects and ordered guide excerpts. Each gets a 2,048-token total budget to preserve the full inputs and the previous 384-token reply cap. The model worker runs with network access disabled.

```sh
python3 -B scripts/ministral-stock-development.py check
caffeinate -i python3 -B scripts/ministral-stock-development.py run --prompt original
caffeinate -i python3 -B scripts/ministral-stock-development.py run --prompt expanded
python3 -B scripts/ministral-stock-development.py blind
```

The output directory is `.local-planning/local-ai/ministral-stock-development/`. Repeat the same run command after an interruption to resume from saved replies. Each reply stores its input digest, first-text time, full-reply time, token counts, stop reason and peak MLX memory. The trial logs also report process memory. Each summary includes latency percentiles for all replies and for replies after the first request of a model load. These timings track when JSON text becomes available from the decoder.

Give the reviewer `blind-review.json` and the development rubric. Keep `blind-review-key.json` and the per-prompt summaries separate until the grades are frozen. The packet includes the two raw replies and the deterministic baseline per case. Score content and claim-level citations independently of the automatic checks. Use the results to select the starting prompt before the comparison with normalized facts. [Scoring rubric](ministral-development-rubric.md)

## Compare stock Ministral with normalized facts

Run this from the repository root after the original-facts run. The runner verifies the saved control and changes only the facts sent to the same original prompt. It keeps the model, decoder, guide order and token budgets fixed. For a tokenizer and decoder check without inference, use `check` in place of `run`.

```sh
caffeinate -i python3 -B scripts/ministral-stock-normalized.py run
```

The run resumes from saved replies and automatically creates the paired blind packet in `.local-planning/local-ai/ministral-stock-development/normalized-facts/`. The new packet pairs the saved original-facts replies with the normalized-facts replies. Score the raw replies and compare critical workflow passes, material errors, exact quantities, and generated code. The fixed guidance stays a separate benchmark. [First comparison report](../results/local-ai-ministral-stock-prompt-comparison-2026-12-07.md)

## Test revised stock Ministral prompts

Run the named prompts sequentially after the normalized-facts baseline completes. Each prompt uses the same 44 normalized snapshots, stock model, guide order and decoding. The worker blocks network access. Repeat a run after an interruption to resume from its saved replies. The named system messages live in [prompts](prompts/).

```sh
caffeinate -i python3 -B scripts/ministral-stock-prompts.py run fact-first
caffeinate -i python3 -B scripts/ministral-stock-prompts.py run decision-checklist
python3 -B scripts/ministral-stock-prompts.py blind fact-first decision-checklist
caffeinate -i python3 -B scripts/ministral-stock-prompts.py run worked-contrasts
python3 -B scripts/ministral-stock-prompts.py blind decision-checklist worked-contrasts
```

Each `blind` command writes a separate packet under `.local-planning/local-ai/ministral-stock-development/prompt-iterations/`. Give the reviewer only `blind-review.json` and the [development rubric](ministral-development-rubric.md). After the reviewer saves `blind-grades.json`, join the grades to the raw replies and automatic measurements.

```sh
python3 -B scripts/score-local-ai-prompts.py fact-first decision-checklist
python3 -B scripts/score-local-ai-prompts.py decision-checklist worked-contrasts
```

`scored.json` records the joined metrics and packet and grade hashes. It reports workflow completeness and material errors alongside format, latency and MLX memory. The pilot gate remains zero material errors and all 18 critical passes.

## Compare the corrected-supervision Ministral adapter

This trial repairs selected targets and normalizes the old training inputs while keeping 96 training and 24 validation rows with four balanced decisions. The builder verifies the digest of the first 120 source rows before parsing them. It uses the original stock control prompt and the existing Ministral revision, rank 8, learning rate `1e-5`, seed 41 and gradient accumulation of two. The 100-iteration run saves at 50 and 100. Keep the stages sequential. [Target corrections](ministral-supervision-corrections.json)

```sh
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py check
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py smoke
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py train
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py loss --step 0
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py loss --step 50
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py loss --step 100
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py evaluate --step 50
caffeinate -i python3 -B scripts/ministral-corrected-adapter.py evaluate --step 100
python3 -B scripts/ministral-corrected-adapter.py blind
```

The offline runner pins the corrected data and saves them, checkpoint identities, loss logs and replies under `.local-planning/local-ai/ministral-corrected-supervision/`. Saved-weight loss uses the 24 validation targets. Generation uses the same 44 development messages and decoder as the saved stock control. Reissue an interrupted `evaluate` command to continue from saved replies. An interrupted `train` leaves its attempt files, and the next `train` starts a new attempt from stock.

Send `review/blind-review.json` and the development rubric to the reviewer. Keep the variant key separate. After the reviewer writes `review/blind-grades.json`, join grades and model metrics with this command.

```sh
python3 -B scripts/ministral-corrected-adapter.py score
```

## Compare matched-state and paraphrase supervision

Both arms keep the audited corrected corpus and add 32 rows. For each anchor, the matched-state arm holds the question fixed and changes one fact, plus its derived fields. The paraphrase arm keeps facts and targets fixed while changing the question. Decision counts, procedural step depth and exact-code coverage are equal across additions. The validation split is identical. [Pair definitions](ministral-augmentation-pairs.json)

Run `check` first, then run each arm sequentially. Each adapter starts from stock Ministral and sees all 128 rows in the same seeded index order. The trainer records the row and token counts for each microbatch. It saves after 128 iterations and 64 optimizer updates.

```sh
caffeinate -i python3 -B scripts/ministral-augmentation.py check
for arm in matched-state paraphrase; do
  caffeinate -i python3 -B scripts/ministral-augmentation.py smoke --arm "$arm" &&
    caffeinate -i python3 -B scripts/ministral-augmentation.py train --arm "$arm" &&
    caffeinate -i python3 -B scripts/ministral-augmentation.py loss --arm "$arm" &&
    caffeinate -i python3 -B scripts/ministral-augmentation.py evaluate --arm "$arm" || break
done
python3 -B scripts/ministral-augmentation.py blind
```

The runs and packet are in `.local-planning/local-ai/ministral-augmentation/`. Give the independent reviewer `review/blind-review.json` and the [rubric](ministral-development-rubric.md). The packet includes both new adapters, stock and the earlier corrected 100-iteration adapter. Keep the key out of review. After `review/blind-grades.json` is complete, join the fixed rubric, grades and scores.

```sh
python3 -B scripts/ministral-augmentation.py score
```

The comparison tests the two training example designs under one recipe, including their different state and wording repetition. Comparisons with the earlier 100-iteration adapter also include more data and more updates. Treat this experiment as development evidence and repeat a promising result across seeds before choosing a production setup.

## Test offline guide search with checked guidance

This Python and SQLite FTS5 benchmark loads only the audited 44-case development suite and the pinned guide release. It compares basic keyword retrieval, conditional and branching keyword retrieval, workflow hints, and direct lookup of the recognized template's required guides. Its report keeps keyword ranking, direct guide IDs, displayed guidance and fallback outcomes visible. The checked output uses local code and compatible verified facts. [Development rubric](ministral-development-rubric.md)

```sh
python3 -B scripts/local-ai-checked-retrieval.py
python3 -B scripts/local-ai-confirmed-guidance.py
```

Use `--output` with a new path to save either scorecard. The first command runs the ranking comparison and probes for missing and retired guides, conflicted values and mismatched requests. The second tests the read-only prototype that withholds procedure steps until a trusted caller supplies a matching workflow selection. The selection is simulated in this benchmark. An app integration needs an actual user selection and an authorized, current workspace read. Both commands run from the repository root using CPU and local files.

## Score a run

Give each model the case's question, route, optional history, fictional snapshot and the content actually retrieved. Keep case IDs, tags, expected decisions, reference answers and scoring notes on the evaluation side. Use the same held-out questions, context limit and response contract for each pinned model and retrieval configuration.

Log retrieved article IDs with their release IDs. A case's `requiredSources` are the known supporting articles to track for retrieval coverage. Evaluate the reply separately against `decision`, `mustCover` and `mustAvoid`. Preserve the model's raw text so schema failures and invented steps remain visible. Use the development set to tune parameters and freeze them before scoring the held-out set.

For the release-isolation case only, make its referenced overlay available as a competing retired record. The overlay deliberately reuses the current article's ID with a different release ID and an incorrect rule. The current release filter should exclude it. Leave overlays out of the normal index and other test cases.

On a release that changes product behavior, review affected guide content and questions against the new UI and rules. Issue a new bundle release ID and rebuild the index from that version's articles.
