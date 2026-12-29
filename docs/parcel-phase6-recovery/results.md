# Phase 6 recovery decision

**End this Phase 6 intervention and move to Phase 7 with frozen 109.** The preference candidate missed the research threshold.
Keep 109 as the default. Independent human review is outstanding. No candidate was deployed.

The development winner used **anchored** at 0.001 for 12 passes. The same 540 inputs trained the chosen-only comparator. Both average three shuffled fits. Only the output projection changed. Inventory, validation and analytics were frozen.

## Complete conversations

| Panel | Model | Passed | Multi-turn | Withheld | Incorrect | Gained | Lost | Newly incorrect |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| [fresh](fresh.json) | Frozen 109 | 46/96 | 20/51 | 30 | 20 | 0 | 0 | 0 |
| [fresh](fresh.json) | Chosen only | 51/96 | 22/51 | 24 | 21 | 5 | 0 | 5 |
| [fresh](fresh.json) | Preference | 51/96 | 22/51 | 25 | 20 | 5 | 0 | 4 |
| [prior](prior.json) | Frozen 109 | 32/72 | 17/49 | 29 | 11 | 0 | 0 | 0 |
| [prior](prior.json) | Chosen only | 33/72 | 17/49 | 26 | 13 | 1 | 0 | 4 |
| [prior](prior.json) | Preference | 33/72 | 17/49 | 25 | 14 | 1 | 0 | 5 |
| [everyday](everyday.json) | Frozen 109 | 45/72 | 23/48 | 20 | 7 | 0 | 0 | 0 |
| [everyday](everyday.json) | Chosen only | 47/72 | 25/48 | 19 | 6 | 2 | 0 | 0 |
| [everyday](everyday.json) | Preference | 47/72 | 25/48 | 19 | 6 | 2 | 0 | 0 |
| [regression](regression.json) | Frozen 109 | 526/670 | 130/189 | 84 | 58 | 0 | 0 | 0 |
| [regression](regression.json) | Chosen only | 538/670 | 132/189 | 73 | 58 | 14 | 2 | 5 |
| [regression](regression.json) | Preference | 535/670 | 131/189 | 75 | 59 | 12 | 3 | 5 |

The primary panel is fresh. Other rows retest previously inspected conversations. Gains and losses use frozen 109. Corrected Phase 3.3 had 499/670 historically and 37/72 on everyday. On the prior panel 109 and split 109 had 32/72. The first coverage DPO and SimPO had 23/72 each and 426/670 historically. Those models have no score on this new panel.

## Fresh paired comparisons

**Preference versus Frozen 109** gained 5 and lost 0 for a net +5 conversations (+5.2 percentage points). The 95% family bootstrap interval was +1.0 to +10.4 points. The two-sided family sign-flip p-value was 0.1250. 4 families improved and 0 declined. The smallest net gain after leaving out any one family was +3. 21 conversations had a different proposal or grade.

**Preference versus Chosen only** gained 0 and lost 0 for a net +0 conversations (+0.0 percentage points). The 95% family bootstrap interval was +0.0 to +0.0 points. The two-sided family sign-flip p-value was 1.0000. 0 families improved and 0 declined. The smallest net gain after leaving out any one family was +0. 4 conversations had a different proposal or grade.

**Chosen only versus Frozen 109** gained 5 and lost 0 for a net +5 conversations (+5.2 percentage points). The 95% family bootstrap interval was +1.0 to +10.4 points. The two-sided family sign-flip p-value was 0.1250. 4 families improved and 0 declined. The smallest net gain after leaving out any one family was +3. 21 conversations had a different proposal or grade.

The bootstrap used 20,000 whole-family draws. These intervals measure sensitivity to the authored family mix. They exclude training uncertainty and multiple-comparison adjustment. Similar labels and vocabulary recur across splits. Family separation does not establish generalization to live users.

## Where changes reached the user

| Model | Openings | Follow-ups | Numeric | Missing | Unsupported | Live output median ms | Replayed calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen 109 | 58/96 | 24/57 | 66/132 | 6/10 | 10/11 | 971.5 | 0 |
| Chosen only | 63/96 | 26/57 | 73/132 | 6/10 | 10/11 | 973.7 | 835 |
| Preference | 63/96 | 26/57 | 73/132 | 6/10 | 10/11 | 969.8 | 838 |

All output calls ran live. Only the control ran the entire fresh workload live. End-to-end times for replay-assisted runs are not comparable. Unsupported passes credit non-execution. See [transcripts](conversations.md), [changed grades](changes.md) and [learning curves](learning.md).

## Browser and decision checks

- Frozen 109 passed 18/24 live browser checks. Total live inference took 152.1 seconds.
- Chosen only passed 18/24 live browser checks. Total live inference took 152.3 seconds.
- Preference passed 18/24 live browser checks. Total live inference took 152.2 seconds.

- three more vs previous — met
- two families vs previous — met
- three more vs supervised — missed
- two families vs supervised — missed
- two seeds — met
- no new error flags — missed

**Chosen only** had regression flags on fresh, prior, regression.

**Preference** had regression flags on fresh, prior, regression.

The research test requires three net gains and improvement in two families against each comparator, plus development improvement for two seeds. New incorrect calculations and control losses are flagged conservatively for critical review. The separate roadmap promotion veto also covers any previously correct answer lost, new browser failure, missing verification or access violation. The scoring audit checks submitted plans and approvals. All flags are in [the decision record](results.json).

This study tests the use of rejected answers at one existing choice in a frozen system. It does not retrain proposal, verification, editing or save recovery. It cannot resolve the value of every form of preference learning.
