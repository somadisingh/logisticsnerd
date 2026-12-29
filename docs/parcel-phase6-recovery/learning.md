# Loss and development performance

The 24 fits share the same 540 training items and 135 development items. Each run takes 240 Adam updates. Comparing absolute losses across objectives would conflate different quantities. Within each row, full training loss includes the regularizer. Batch increases count adjacent updates on different examples. Full increases count consecutive ends of passes on the same examples. Pearson correlations use 12 pass means across shuffles. The observations are dependent. The correlations describe trajectories and cannot establish a causal link with whole conversations.

| Objective | Rate | Initial loss | Final loss | Batch increases / 717 | Full increases / 11 | Clipped / 720 | Best dev correct | Last dev correct | Loss vs correct | Loss vs utility |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| supervised | 0.001 | 0.6062 | 0.0911 | 365 | 3 | 1 | 129.0 | 127.7 | -0.871 | -0.878 |
| supervised | 0.004 | 0.6062 | 0.7498 | 354 | 5 | 15 | 123.0 | 120.0 | -0.474 | -0.360 |
| dpo | 0.001 | 0.6931 | 0.0612 | 358 | 3 | 0 | 123.0 | 121.0 | -0.774 | -0.808 |
| dpo | 0.004 | 0.6931 | 0.2298 | 343 | 5 | 0 | 116.0 | 116.0 | -0.365 | -0.569 |
| pair | 0.001 | 0.3258 | 0.0262 | 363 | 2 | 0 | 117.7 | 117.7 | -0.825 | -0.859 |
| pair | 0.004 | 0.3258 | 0.3704 | 335 | 4 | 3 | 107.3 | 102.7 | -0.458 | -0.636 |
| anchored | 0.001 | 1.2993 | 0.1501 | 356 | 1 | 13 | 129.3 | 128.3 | -0.925 | -0.969 |
| anchored | 0.004 | 1.2993 | 0.8808 | 362 | 3 | 31 | 124.3 | 114.7 | -0.766 | -0.844 |

## Fixed submissions

| Model | Objective | Rate | Pass | Better seeds | Correct / 135 | Wrong report | False block | NLL | Utility | Greedy correct / 27 | Proxy agrees / 27 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Frozen 109 | base | – | – | – | 110 | 0 | 8 | 0.681 | 0.815 | 21 | 27 |
| Chosen only | supervised | 0.001 | 8 | 3 | 130 | 0 | 0 | 0.227 | 0.963 | 26 | 27 |
| Preference | anchored | 0.001 | 12 | 3 | 129 | 0 | 0 | 0.336 | 0.956 | 26 | 27 |

Wrong report means routing a help or unsupported request into analytics. False block means routing a report into either of those categories. The same 27 development prompts were decoded with frozen weights and a zero update. They matched exactly. This is a local decision probe. A correct output label can still lead to an incorrect or withheld answer.

The [grid](selection.json) contains all 40 selectable settings across three seeds. The [per-pass metrics](learning.json) include margin, gradient and update diagnostics. Model selection only used development families. [The earlier coverage study](../parcel-phase6/README.md) used 522 pairs in one pass of 87 batches. It measured a different decision.
