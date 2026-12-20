"""CPU-only retrieval with pinned multilingual E5 and explicit asymmetric prefixes."""

import hashlib
import os
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


class E5:
    model_name = "multilingual-e5-small-761b726-q8"
    dimension = 384

    def __init__(self, folder):
        folder = Path(folder)
        for name, expected in {
            "e5.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
            "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
        }.items():
            with (folder / name).open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                    raise ValueError(f"Unexpected {name} revision")
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding(pad_token="<pad>", pad_id=1)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = min(4, os.cpu_count() or 1)
        self.session = ort.InferenceSession(
            str(folder / "e5.onnx"), opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts, query=False):
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        prefix = "query: " if query else "passage: "
        out = []
        for start in range(0, len(texts), 12):
            batch = self.tokenizer.encode_batch([prefix + t for t in texts[start : start + 12]])
            ids = np.asarray([b.ids for b in batch], dtype=np.int64)
            mask = np.asarray([b.attention_mask for b in batch], dtype=np.int64)
            states = self.session.run(
                None,
                {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)},
            )[0]
            summed = (states * mask[:, :, None].astype(np.float32)).sum(1)
            out.append(summed / np.maximum(np.linalg.norm(summed, axis=1, keepdims=True), 1e-9))
        return np.vstack(out)

    def embed(self, texts):
        return self.encode(texts).tolist()

    def query(self, question):
        return self.encode([question], query=True)[0].tolist()
