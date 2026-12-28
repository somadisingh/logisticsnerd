# Phase 6.1 · Clarification and application

[Report](../../../../results/ministral-phase-6-1-targeted-2026-12-20.md) · [Protocol](protocol.md) · [Training cases](train.jsonl) · [New live cases](transfer.jsonl) · [Follow-up design](followup.md)

Each case stores an opening request, an example question, two possible user replies with their expected answers, and the index of the reply used for the independent complete control. The model sees only the applicable messages. The first adapter receives two paths per missing-fact update and a separate complete update. The follow-up uses [draft directions](drafts.json) and one update per path. Operations were inspired by the [research](../../../../results/ministral-phase-6-1-alignment-2026-12-19.md). All scenarios are simulations.

## Auditable evidence

| Trial | Outputs and traces | Review | Scores |
|---|---|---|---|
| Paired training | [Results](results.json) | [New decisions](review.json) | [Comparison](scores.json) |
| Exploratory draft training | [Results](followup-results.json) | [New decisions](followup-review.json) | [Comparison](followup-scores.json) |

The first evaluation includes a full replay on the 92 earlier turns and 48 live responses per model. The selection rules choose between whole trajectories using the first replies only. The complete control is independent. The follow-up stores only the changed path candidates, including any rejected rewrites. Its checker reconstructs the full comparison using the previous refinement's frozen results. Existing grades are keyed by a digest of question ID, stop reason and answer. Missing or overwritten grades fail verification. The recorded legacy keyword field is retained for compatibility. Scoring uses the reviewed decisions.

## Check locally

From the repository root with Python 3.11 or later, run the following without a GPU. No Internet access or external data files are required.

```sh
d=docs/standalone/local-ai/conversations/phase-6-1/targeted
.venv/bin/python scripts/check_ministral_phase61_targeted.py | diff -u "$d/scores.json" -
.venv/bin/python scripts/check_ministral_phase61_followup.py | diff -u "$d/followup-scores.json" -
.venv/bin/python scripts/check_ministral_phase61_targeted.py --show flows
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral_phase61_targeted.py'
```

## Reproduce on the provisioned Mac

Requires the offline model and the verified previous checkpoint in `.local-planning/local-ai/phase61-refine-01/48/pass-1`. Use a fresh run directory. Weights stay in the ignored local cache. Capture commands are for first recording and refuse to overwrite the stored results.

```sh
set -e
root=$(mktemp -d .local-planning/local-ai/phase61-live-XXXXXXXX)
run_clarification_offline() {
  HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
    -p '(version 1) (allow default) (deny network*)' \
    .local-planning/local-ai/gemma-qlora/venv/bin/python -u "$@"
}
run_clarification_offline scripts/ministral_phase61_targeted.py "$root/first" train specialist baseline
run_clarification_offline scripts/ministral_phase61_followup.py "$root/second"
run_clarification_offline scripts/ministral_phase61_followup.py "$root/second" --evaluate "$root/first/baseline-flows.json"
```
