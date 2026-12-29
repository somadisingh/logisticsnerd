# Pre7 supervised results

The combined candidate improved completion over supervision on the recent subset and at least one earlier subset.
Preserve the previous checkpoints. This is an offline regression study. No model was promoted.

## Independent fits

Base and trained scores count exact decisions on grouped development data under gold prefixes. The live check uses complete constrained decoding on a fixed subset. Correctness can differ between these two measurements.

| Task | Train | Dev | Base | Trained | Rate | Pass | Improved seeds | Live base | Live trained | Included |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| [duration](duration-fit.json) | 1428 | 294 | 294 | 294 | 0.001 | 2 | 0/3 | 24/24 | 24/24 | no |
| [plan](plan-fit.json) | 1770 | 354 | 229 | 288 | 0.001 | 8 | 3/3 | 13/24 | 17/24 | no |
| [relation](relation-fit.json) | 1642 | 270 | 144 | 240 | 0.001 | 8 | 3/3 | 9/24 | 20/24 | yes |
| [verify](verify-fit.json) | 1176 | 196 | 98 | 170 | 0.001 | 8 | 3/3 | 12/24 | 19/24 | no |

## Admission checks

- **duration** family accuracy 100.0% → 100.0%. Development guard errors 0 → 0 over 0 checks. Live guard errors 0 → 0 over 0 checks. [Decoder records](duration-decoder.json).
- **plan** family accuracy 64.7% → 81.4%. Development guard errors 36 → 39 over 59 checks. Live guard errors 5 → 5 over 7 checks. [Decoder records](plan-decoder.json).
- **relation** family accuracy 53.3% → 88.9%. Development guard errors 1 → 0 over 90 checks. Live guard errors 0 → 0 over 6 checks. [Decoder records](relation-decoder.json).
- **verify** family accuracy 50.0% → 86.7%. Development guard errors 0 → 17 over 98 checks. Live guard errors 0 → 3 over 12 checks. [Decoder records](verify-decoder.json).

## Relevant application conversations

Each panel label gives its original size. The denominator is the subset reaching at least one admitted task in the archived supervised trace. All three arms use exactly those IDs. Prior results were rescored on that subset. A chat passes only if all its turns pass.

| Source panel | Model | Completed | Multi-turn | Incorrect | Withheld | Wrong checked turns |
|---|---|---:|---:|---:|---:|---:|
| [Recent 96](fresh.json) | Frozen 109 | 4/14 | 4/14 | 5 | 5 | 5 |
| [Recent 96](fresh.json) | Supervised | 4/14 | 4/14 | 6 | 4 | 6 |
| [Recent 96](fresh.json) | Pre7 | 5/14 | 5/14 | 6 | 3 | 6 |
| [Prior 72](prior.json) | Frozen 109 | 5/17 | 5/17 | 4 | 8 | 4 |
| [Prior 72](prior.json) | Supervised | 5/17 | 5/17 | 6 | 6 | 6 |
| [Prior 72](prior.json) | Pre7 | 5/17 | 5/17 | 5 | 7 | 5 |
| [Everyday 72](everyday.json) | Frozen 109 | 10/16 | 10/16 | 2 | 4 | 2 |
| [Everyday 72](everyday.json) | Supervised | 10/16 | 10/16 | 2 | 4 | 2 |
| [Everyday 72](everyday.json) | Pre7 | 11/16 | 11/16 | 0 | 5 | 0 |

### Recent 96

Against Frozen 109, pre7 gained 1, lost 0, net +1 chats. 1 newly incorrect chats and 1 newly incorrect turns. Paired change +7.1 percentage points. Whole-family bootstrap interval +0.0 to +23.1 points. Sign-flip p = 1.0000.

Against Supervised, pre7 gained 1, lost 0, net +1 chats. 0 newly incorrect chats and 0 newly incorrect turns. Paired change +7.1 percentage points. Whole-family bootstrap interval +0.0 to +23.1 points. Sign-flip p = 1.0000.

With explicit deadline operators required, Frozen 109 passed 4, Supervised passed 4, Pre7 passed 5.

Reused 218 invariant structured calls. Live pre7 calls and median times in milliseconds were relation 14 at 603.2.

- relation reached in 14 chats. Frozen 109 passed 4, Supervised passed 4, Pre7 passed 5.

### Prior 72

Against Frozen 109, pre7 gained 0, lost 0, net +0 chats. 2 newly incorrect chats and 2 newly incorrect turns. Paired change +0.0 percentage points. Whole-family bootstrap interval +0.0 to +0.0 points. Sign-flip p = 1.0000.

Against Supervised, pre7 gained 0, lost 0, net +0 chats. 0 newly incorrect chats and 0 newly incorrect turns. Paired change +0.0 percentage points. Whole-family bootstrap interval +0.0 to +0.0 points. Sign-flip p = 1.0000.

Reused 253 invariant structured calls. Live pre7 calls and median times in milliseconds were relation 17 at 520.8.

- relation reached in 17 chats. Frozen 109 passed 5, Supervised passed 5, Pre7 passed 5.

### Everyday 72

Against Frozen 109, pre7 gained 1, lost 0, net +1 chats. 0 newly incorrect chats and 0 newly incorrect turns. Paired change +6.2 percentage points. Whole-family bootstrap interval +0.0 to +21.4 points. Sign-flip p = 1.0000.

Against Supervised, pre7 gained 1, lost 0, net +1 chats. 0 newly incorrect chats and 0 newly incorrect turns. Paired change +6.2 percentage points. Whole-family bootstrap interval +0.0 to +21.4 points. Sign-flip p = 1.0000.

Reused 259 invariant structured calls. Live pre7 calls and median times in milliseconds were relation 17 at 525.6.

- relation reached in 16 chats. Frozen 109 passed 10, Supervised passed 10, Pre7 passed 11.

Task groups overlap. A group score does not isolate the causal effect of one component. See [paired changes](changes.md) and [regression flags](results.json).

The source panels were previously examined. Family sensitivity intervals are descriptive and do not cover selection or training uncertainty. Live output selection and context spans can differ from the authored training inputs. Timing excludes any speed claims for replay-assisted runs. Human validation remains outstanding.
