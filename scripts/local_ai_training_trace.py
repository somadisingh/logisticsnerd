"""Record the training rows and loss-mask tokens seen by the pinned MLX trainer."""

import json
from pathlib import Path
import sys


def main(config, row_ids, trace):
    from mlx_lm import lora
    from mlx_lm.tuner.datasets import CacheDataset
    from mlx_lm.tuner.trainer import iterate_batches

    options = json.loads(config.read_bytes())
    ids = [json.loads(line)["id"] for line in row_ids.read_text(encoding="utf-8").splitlines()]
    if options["batch_size"] != 1 or not options["mask_prompt"] or options["iters"] != len(ids):
        raise ValueError("This comparison uses one prompt-masked pass with batch size one")

    class IndexedBatchDataset(CacheDataset):
        def __init__(self, dataset):
            self.dataset = dataset
            self.current = []

        def __len__(self):
            return len(self.dataset)

        def itemlen(self, index):
            # With batch size one, sorting by position preserves the same
            # sampled row schedule in both arms without changing padding.
            return index

        def __getitem__(self, index):
            tokens, offset = self.dataset[index]
            self.current.append((index, len(tokens), offset))
            return tokens, offset

    fitted = lora.train
    with trace.open("x", encoding="utf-8") as ledger:
        def trace_batches(dataset, **kwargs):
            if not kwargs.get("loop"):
                yield from iterate_batches(dataset, **kwargs)
                return
            if len(dataset) != len(ids):
                raise ValueError("Training row IDs do not match the actual dataset")
            indexed = IndexedBatchDataset(dataset)
            epoch = iterate_batches(indexed, **kwargs)
            for iteration, (batch, lengths) in enumerate(epoch, start=1):
                (index, sequence_length, offset), = indexed.current
                indexed.current.clear()
                if not 0 < offset < sequence_length < kwargs["max_seq_length"]:
                    raise ValueError(f"A traced sequence was truncated or lacked a prompt mask at row {index}")
                # The installed loss predicts positions 1..width-1 with an
                # inclusive upper bound at the unpadded sequence length.
                last = min(sequence_length, batch.shape[1] - 1)
                row = {"iteration": iteration, "optimizerUpdate": iteration // options["grad_accumulation_steps"],
                       "rowIndex": index, "id": ids[index], "targetTokens": sequence_length - offset,
                       "lossTokens": last - offset + 1}
                ledger.write(json.dumps(row) + "\n")
                ledger.flush()
                yield batch, lengths

        def train_with_trace(*args, **kwargs):
            return fitted(*args, **kwargs, iterate_batches=trace_batches)

        lora.train = train_with_trace
        sys.argv = [sys.argv[0], "--config", str(config)]
        lora.main()


if __name__ == "__main__":
    main(*(Path(value) for value in sys.argv[1:]))
