"""Local CLIP zero-shot classification for shopping and interiors. No remote image uploads."""

from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from tokenizers import Tokenizer

D = Path(__file__).parent / "data/clip"
LABELS = {
    "noutbuk": "an open laptop computer",
    "smartfon": "a smartphone mobile phone",
    "quloqchin": "headphones or earbuds",
    "televizor": "a television",
    "dazmol": "a clothes iron",
    "krossovka": "running shoes sneakers",
    "planshet": "a tablet computer",
    "soat": "a wrist watch",
    "konditsioner": "a wall mounted air conditioner",
    "changyutgich": "a vacuum cleaner",
    "sovutgich": "a refrigerator",
    "kir yuvish mashinasi": "a washing machine",
    "ryukzak": "a backpack",
    "printer": "a printer",
    "klaviatura": "a computer keyboard",
    "kamera": "a digital camera",
    "sichqoncha": "a computer mouse",
    "boshqa": "a person, food, animal or a landscape",
}
ROOMS = {
    "Ta’mir talab": "an old damaged apartment room with cracked walls and worn floors",
    "Qora suvoq": "unfinished apartment room bare concrete walls construction site",
    "Oddiy": "a basic furnished apartment room with modest decor",
    "Zamonaviy": "a newly renovated modern apartment interior",
    "Noma’lum": "an outdoor street, a person, a product or a building facade",
}


@lru_cache(maxsize=3)
def session(p):
    op = ort.SessionOptions()
    op.intra_op_num_threads = 2
    return ort.InferenceSession(str(p), op, providers=["CPUExecutionProvider"])


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-9)


@lru_cache
def captions(interior):
    classes = ROOMS if interior else LABELS
    tokenizer = Tokenizer.from_file(str(D / "tokenizer.json"))
    texts = ["a photo of " + v for v in classes.values()]
    ids = [tokenizer.encode(t).ids for t in texts]
    n = max(map(len, ids))
    # CLIP pools at end-of-text. Pad on the right with zeros.
    return unit(
        session(D / "text_model_quantized.onnx").run(
            None,
            {
                "input_ids": np.array(
                    [a + [0] * (n - len(a)) for a in ids], dtype=np.int64
                )
            },
        )[0]
    )


def classify(image, interior=False):
    img = ImageOps.fit(
        image.convert("RGB"), (224, 224), method=Image.Resampling.BICUBIC
    )
    x = (np.asarray(img) / 255.0 - [0.48145466, 0.4578275, 0.40821073]) / [
        0.26862954,
        0.26130258,
        0.27577711,
    ]
    emb = session(D / "vision_model_quantized.onnx").run(
        None, {"pixel_values": x.transpose(2, 0, 1)[None].astype("f")}
    )[0]
    sim = (unit(emb) @ captions(interior).T)[0]
    scores = sorted(zip(ROOMS if interior else LABELS, sim), key=lambda t: -t[1])[:3]
    return [dict(label=k, cosine=round(float(v), 4)) for k, v in scores]
