# Phase pre7 · supervised research run

Read the [plan and self-audit](plan.md) and [selection protocol](protocol.md) before interpreting scores. The final scope refinement replaces the initial broad historical and browser sweeps with targeted tests. The frozen 109 model, the previous supervised projection and all application code remain unchanged.

## Follow progress

From the repository root, use the read-only monitor. Add `--once` for a single snapshot. Closing the monitor does not stop the worker.

```sh
.venv/bin/python scripts/pre7_monitor.py
```

- **Features** shows cached training and development records out of the total for each decision. A long prompt can take much longer to process than a short one.
- **Fits** counts combinations of two learning rates and three shuffles. Each fit saves four checkpoints.
- **Dev correct** shows exact choices under the correct earlier tokens. The order is base → trained. These are synthetic decision examples.
- **Decoder** shows full greedy generations on the same 24 development inputs per model. The verifier sample pairs correct and incorrect plans for each request. A zero projection must match the baseline.
- **Admission** records eligibility to enter the combined trial. A tie on development accuracy is insufficient. Exclusion leaves the existing decision unchanged. If no task qualifies, the queue ends with a development report and skips application execution.

Application counts appear only after all four decisions have been screened. Review `results.md`, `results.json`, `changes.md` and individual panel records here after completion. Each application row compares the same conversations across previous 109, the prior supervised baseline and the admitted combination. The supervised controls are rescored from their original verified logs.

## Scope and interpretation

The [planning and time](plans.md), [dialogue](dialog.md) and [verification](verify.md) data cover 6,016 training and 1,114 development decisions. These are task examples, not 7,130 independent conversations. Planning and duration can share a question, and verification deliberately pairs a question with more than one plan. No normalized training or development turn was found among the 1,315 distinct turns in the earlier four application panels and browser checks.

The application runner uses only the recent 96, prior 72 and everyday 72 panels. The file name `fresh` refers to the already examined recent 96. A chat is included only when the supervised trace reached an admitted task. Exposure is determined from the recorded proposal sequence without using grades. Every included chat must also reach a live admitted call. This keeps both regressions and improvements observable. Scores do not estimate accuracy on untouched conversations. Earlier 670 and browser results are outside the targeted evaluation. No additional business domains are enabled.

## Diagnostics and recovery

The local work directory is `.local-planning/local-ai/parcel-pre7`. It contains the detached worker log, feature parts, optimizer traces, weights and application logs. A file lock prevents concurrent workers. On macOS the worker requests prevention of idle sleep while active. Lid closure, shutdown or a loss of power can still interrupt it.

```sh
tail -n 40 .local-planning/local-ai/parcel-pre7/queue.log
```

If the monitor reports a stopped queue, inspect the error before resuming with `.venv/bin/python scripts/pre7_queue.py`. The worker checks sealed inputs. It can reuse completed feature parts and stages, and preserves incomplete application attempts in separate folders. A completed trial must pass the audit. Never discard a completed score to rerun selection.

Run the targeted checks with `.venv/bin/python -m unittest discover -s tests_python -p test_pre7.py`. After completion, reproduce application scoring using `.venv/bin/python scripts/pre7_score.py`. These commands assume the provisioned local environment, archived experiment and model files.
