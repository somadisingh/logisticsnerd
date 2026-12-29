# Frozen Pre7 · Phase 7 research baseline

The Git tag `parcel-pre7-baseline` pins the exact supervised variant evaluated in [Pre7](../../docs/parcel-pre7/decision.md). Use it as the starting point for Phase 7 and keep new experiments separate. The [evaluation lock](../../docs/parcel-pre7/evaluation-lock.json) identifies all three weights and the task signatures.

| Decision | Weights |
|---|---|
| Parcel coverage | Existing [109 adapter](../parcel-109/) |
| Output selection | `output.npz` from the Phase 6 supervised recovery |
| Disputed conversation context | `relation.npz` from Pre7 |
| All remaining decisions | Stock 4-bit MLX Ministral |

The existing [109 release](https://github.com/somadisingh/logisticsnerd/releases/tag/parcel-109-control-v1) and [base setup](../parcel-109/README.md) remain unchanged. Both new projections are tracked directly in Git. Use a full checkout with tags. The [Apache 2.0 license](../parcel-109/LICENSE-2.0.txt) accompanies the model.

From a provisioned repository root on Apple silicon, verify and start the live research endpoint on loopback. It requires no training cache, replay files or benchmark answers.

```sh
.venv/bin/python scripts/parcel_pre7_frozen.py
LOGISTICS_GUIDE_BACKEND=mlx LOGISTICS_PARCEL_VARIANT=pre7 LOGISTICS_GUIDE_OLLAMA_PORT=11448 bash scripts/run-local-guide.sh
```

Use `http://127.0.0.1:11448/api/chat` for Phase 7 experiments. The regular demo keeps the 109 control. Run the command above directly for Pre7. The existing demo service launcher filters environment variables. The verifier checks the original application, base model and adapters. Keep the tagged checkout intact when experimenting with changes to locked files. Changes to task signatures need separate validation.

The live smoke check reproduced the saved context, output and context decisions in sequence. Earlier conversation scores used replay for unchanged calls. Independent generalization and production readiness remain open.
