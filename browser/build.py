"""Export the browser version without committing downloaded inputs."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

BROWSER = Path(__file__).resolve().parent
sys.path.insert(0, str(BROWSER.parent))
from search import ABC, ALIASES, ASSETS, DATA, RETAIL, Search, browser_rules


def build():
    out = DATA / "site"
    out.mkdir(parents=True, exist_ok=True)
    npm = BROWSER / "node_modules"
    subprocess.run(
        [
            npm / ".bin/esbuild",
            BROWSER / "e5.js",
            "--bundle",
            "--format=esm",
            "--minify",
            f"--outfile={out / 'e5.bundle.js'}",
        ],
        check=True,
    )
    for name in ("index.html", "design.css", "ort-license.txt"):
        shutil.copy(BROWSER / name, out)
    shutil.copy(BROWSER / "apache.txt", out / "catalog-license.txt")
    shutil.copy(BROWSER.parent / "webapp" / "budget.mjs", out)
    shutil.copy(npm / "@huggingface/tokenizers/LICENSE", out / "tokenizers-license.txt")
    for suffix in ("wasm", "mjs"):
        shutil.copy(
            npm / "onnxruntime-web/dist" / f"ort-wasm-simd-threaded.{suffix}", out
        )
    index = Search()
    for name in ("e5.onnx", "tokenizer.json"):
        shutil.copy(ASSETS / name, out)
    catalog = {
        "price_filter": browser_rules(),
        "snapshot": {k: v for k, v in RETAIL.items() if k != "products"},
        "products": index.items,
        "aliases": ALIASES,
        "alphabet": {chr(k): v for k, v in ABC.items()},
    }
    (out / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    # Unit norm embeddings are int8-packed with a per-row scale for the web.
    import numpy as np

    scales = np.abs(index.vectors).max(axis=1) / 127
    compressed = (
        np.rint(index.vectors / np.maximum(scales[:, None], 1e-10))
        .clip(-127, 127)
        .astype("int8")
    )
    with (out / "titles.i8.bin").open("wb") as f:
        scales.astype("<f4").tofile(f)
        compressed.tofile(f)


if __name__ == "__main__":
    build()
