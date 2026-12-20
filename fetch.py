"""Fetch public research inputs. Never execute downloaded code."""

import subprocess, hashlib, concurrent.futures, sys, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from search import ASSETS

sources = json.loads((ROOT / "sources.json").read_text())


def fetch(key):
    p = ASSETS / key
    p.parent.mkdir(exist_ok=True, parents=True)
    url = sources[key]["url"]
    if not p.exists():
        tmp = p.with_suffix(p.suffix + ".part")
        subprocess.run(
            [
                "curl",
                "--retry",
                "3",
                "--connect-timeout",
                "20",
                "--max-time",
                "420",
                "-fsSL",
                url,
                "-o",
                str(tmp),
            ],
            check=True,
        )
        with tmp.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != sources[key]["sha256"]:
                raise ValueError(
                    f"{key} has changed upstream. Kept the new file as .part for review."
                )
        tmp.replace(p)
    with p.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sources[key]["sha256"]:
            raise ValueError(f"{key} does not match the experiment manifest")
    print(key, p.stat().st_size, flush=True)


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        list(ex.map(fetch, sys.argv[1:] or sources))
