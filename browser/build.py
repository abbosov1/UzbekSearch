"""Export the browser version without committing downloaded inputs."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

BROWSER = Path(__file__).resolve().parent
sys.path.insert(0, str(BROWSER.parent))
from search import ABC, ALIASES, ASSETS, DATA, Search


def build():
    out = DATA / "site"
    out.mkdir(parents=True, exist_ok=True)
    npm = BROWSER / "node_modules"
    subprocess.run(
        [npm / ".bin/esbuild", BROWSER / "e5.js", "--bundle", "--format=esm",
         "--minify", f"--outfile={out / 'e5.bundle.js'}"], check=True
    )
    for name in ("index.html", "design.css", "ort-license.txt"):
        shutil.copy(BROWSER / name, out)
    shutil.copy(BROWSER / "apache.txt", out / "catalog-license.txt")
    shutil.copy(npm / "@huggingface/tokenizers/LICENSE", out / "tokenizers-license.txt")
    for suffix in ("wasm", "mjs"):
        shutil.copy(npm / "onnxruntime-web/dist" / f"ort-wasm-simd-threaded.{suffix}", out)
    index = Search()
    for name in ("e5.onnx", "tokenizer.json"):
        shutil.copy(ASSETS / name, out)
    catalog = dict(products=index.items, aliases=ALIASES, alphabet={chr(k): v for k, v in ABC.items()})
    (out / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf8")
    index.vectors.astype("<f4").tofile(out / "vectors.bin")


if __name__ == "__main__":
    build()
