# Phase 6 recovery

The [plan and preimplementation audit](plan.md) explain why this trial trains the earlier output decision and preserves 109 on coverage. The [protocol](protocol.md) fixes the objectives, selection rule and decision criteria. See [data](data.md), [independent AI review](review.md) and [holdout design](panel.md). The [earlier trial](../parcel-phase6/README.md) remains intact.

## Monitor

From the repository root, run the following command. Add `--once` for a single snapshot. Closing the monitor leaves the local worker running.

```sh
.venv/bin/python scripts/p6r_monitor.py
```

The monitor checks the worker's file lock, follows completed conversations and turns, and distinguishes idle from stopped. Application scores appear when all three models on that panel have verified logs. The old panels have verified frozen 109 records, so only the two candidates need new runs there. A browser run reports a count after its last check.

The worker log is `.local-planning/local-ai/parcel-phase6-recovery/queue.log`. On a stopped queue inspect its tail and the active folder's model and application logs in `evaluation/` under the same directory. After resolving the failure, the following command resumes the detached queue. It starts a single local worker and inhibits idle system sleep on macOS while it runs. Closing the lid can still suspend work.

```sh
.venv/bin/python scripts/p6r_queue.py
```

The queue rechecks the reviewed input digest, skips completed training stages, validates the submitted adapters and verifies finished application traces. Incomplete application folders are moved to the work directory with an `incomplete-` prefix before the affected arm restarts. A completed trial that fails verification is preserved and requires inspection. Do not delete locks or edit sealed sources to bypass a failure. An interrupted file write may require manual inspection.

## Evidence

- After fitting, `selection.json` records all 40 selection candidates and the two fixed averaged projections. `decoder.json` compares zero update, reference and candidates using live constrained decoding. `learning.md` and `learning.json` summarize loss trajectories and per-seed development results. All 120 intermediate weights and the full batch trace stay in the local work directory.
- The evaluation uses the original Node middleware, a fresh local database per arm, a verified replay of 6,718 deliveries and the original scorer. The model server receives the same requests as the application. It loads a projection only for the frozen output grammar. It does not receive cases, evaluation IDs, keys or grades. Exact replay is confined to unchanged structured requests from the corresponding verified control. The fresh reference and the three browser arms are fully live.
- Each completed suite produces its own JSON file with outcomes, paired changes and traces. `results.md`, `changes.md`, `conversations.md` and `results.json` appear after all twelve runs pass their provenance checks. Reproduce the final grades with `.venv/bin/python scripts/p6r_score.py`.
- Run `.venv/bin/python -m unittest discover -s tests_python` and `npm test` for the test suites. Check analytic derivatives and stratification with `bash scripts/parcel-sft.sh scripts/p6r_fit.py check`.

Only the existing provisioned local checkout contains the original weights, historical logs and MLX environment. The run does not publish weights, change the application or begin Phase 7.
