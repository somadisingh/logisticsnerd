# Phase 6 preference comparison

The primary comparison is DPO against frozen previous 109 on whole fresh conversations. All turns must pass. The [protocol](protocol.md) fixes the scoring and training decisions.

| Panel | Model | Passed | Multi-turn passes | Withheld | Incorrect | Gains | Losses | Newly incorrect |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| fresh | Previous 109 | 32/72 | 17/49 | 29 | 11 | 0 | 0 | 0 |
| fresh | DPO | 23/72 | 11/49 | 44 | 5 | 0 | 9 | 0 |
| fresh | SimPO | 23/72 | 11/49 | 44 | 5 | 0 | 9 | 0 |
| fresh | Split 109 | 32/72 | 17/49 | 30 | 10 | 0 | 0 | 0 |
| everyday | Previous 109 | 45/72 | 23/48 | 20 | 7 | 0 | 0 | 0 |
| everyday | DPO | 23/72 | 9/48 | 42 | 7 | 0 | 22 | 1 |
| everyday | SimPO | 22/72 | 8/48 | 42 | 8 | 0 | 23 | 2 |
| regression | Previous 109 | 526/670 | 130/189 | 84 | 58 | 0 | 0 | 0 |
| regression | DPO | 426/670 | 87/189 | 198 | 45 | 11 | 111 | 6 |
| regression | SimPO | 426/670 | 87/189 | 200 | 43 | 12 | 112 | 6 |

Gains, losses and newly incorrect cases use the corresponding 109 control. Corrected 3.3 scored 499/670 and 37/72 on the two older panels. It has no score on this fresh panel.

## Fresh trajectories

| Model | Openings | Follow-ups | Numeric | Missing inputs | Unsupported | Median coverage ms | Median turn ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Previous 109 | 49/72 | 24/55 | 57/111 | 6/6 | 10/10 | 958.3 | 6440.0 |
| DPO | 38/72 | 17/55 | 41/111 | 4/6 | 10/10 | 973.8 | 1039.0 |
| SimPO | 38/72 | 18/55 | 42/111 | 4/6 | 10/10 | 964.8 | 1036.0 |
| Split 109 | 49/72 | 24/55 | 57/111 | 6/6 | 10/10 | 959.1 | 1040.0 |

Only the control ran every fresh call live. Coverage always ran live. Reusing unchanged stock decisions shortens the other wall times. Unsupported passes credit non-execution. They do not grade the explanation.

**DPO** changed complete conversations by -12.5 percentage points against previous 109. The 95% family bootstrap interval was -25.0 to -4.2 points. The two-sided family sign-flip p-value was 0.0312. Lost passes were P6-13, P6-21, P6-38, P6-51, P6-60, P6-61, P6-62, P6-63, P6-64. New incorrect cases were none.

**SimPO** changed complete conversations by -12.5 percentage points against previous 109. The 95% family bootstrap interval was -25.0 to -4.2 points. The two-sided family sign-flip p-value was 0.0312. Lost passes were P6-13, P6-21, P6-38, P6-51, P6-60, P6-61, P6-62, P6-63, P6-64. New incorrect cases were none.

## Browser and release checks

- Previous 109 passed 18/24 browser checks.
- DPO passed 13/24 browser checks.
- SimPO passed 13/24 browser checks.

**DPO** Regressions occurred on fresh, everyday, regression, browser.

**SimPO** Regressions occurred on fresh, everyday, regression, browser.

Keep previous 109 as the default. This is an exploratory, single-seed comparison on authored conversations, with independent human review outstanding. The plan and recovery examples were review-only. No production release is authorized.

Read the [fresh conversations](conversations.md), [fresh scores and invariants](fresh.json), [everyday regression](everyday.json), [historical regression and controls](regression.json) and [browser records](results.json).
