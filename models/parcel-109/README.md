# Parcel 109 control

This directory contains the previous 109 coverage LoRA trained by LogisticsNerd on the [4-bit MLX conversion](https://huggingface.co/mlx-community/Ministral-3-8B-Instruct-2512-4bit/tree/182f003f01daa75f9de0f2c4d379722fd0bc1c61) of Mistral AI’s Ministral 3 8B Instruct 2512. The [Apache 2.0 license](LICENSE-2.0.txt) accompanies the model. The adapter changes the last 16 layers’ query, value and output projections only during coverage decisions. It uses rank 8 and seed 109. Keep the original base model separate.

Use the [branch setup](../../README.md#shipment-analytics-demo) and a full Git checkout with tags. The [semantic_pipeline release](https://github.com/somadisingh/logisticsnerd/releases/tag/semantic_pipeline) supplies the matching base weights. A provisioned installation can reuse them. For a new installation the setup command fetches the pinned revision directly.

The five checkpoint files include the training record and validation results for reproducibility. From this directory run `shasum -a 256 -c SHA256SUMS`. The application also checks the files against the frozen research manifest before loading the adapter.
