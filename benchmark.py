"""Title-rule proxy, with blind labeling export for a subsequent pooled evaluation."""

import csv
import json
import random
import resource
from math import log2

import numpy as np

from search import DATA, ROOT, SNAPSHOT, Search, clean


def cases(engine):
    for line in (ROOT / "intents.tsv").read_text().strip().splitlines():
        match, uz, cy, ru, typo, alias, cap = line.split("|")
        variants = {
            "latin": uz,
            "cyrillic": cy,
            "russian": ru,
            "typo": typo,
            "alias": alias,
            "budget": f"{cap} gacha {uz}",
        }
        for kind, q in variants.items():
            relevant = {
                r["id"]
                for r, title in zip(engine.items, engine.titles)
                if all(
                    any(word.startswith(term) for word in title.split())
                    for term in clean(match).split()
                )
                and (kind != "budget" or r["price"] <= int(cap))
            }
            yield kind, q, relevant


def evaluate():
    engine = Search()
    dataset = list(cases(engine))
    pool = {}
    report = {
        "catalog": len(engine.items),
        "snapshot": SNAPSHOT,
        "retail_snapshot": json.loads((ROOT / "sources.json").read_text())[
            "retail.json"
        ]["sha256"],
        "queries": len(dataset),
        "no_positive": [q for _, q, y in dataset if not y],
        "protocol": "Title-prefix proxy; not human relevance. Non-empty reference sets only.",
    }
    for mode in ["keyword", "semantic", "hybrid", "rerank"]:
        measurements = []
        for kind, q, labels in dataset:
            result = engine.rank(q, mode, 20)
            if result["cap"] is not None:
                assert all(r["price"] <= result["cap"] for r in result["results"])
            ids = [r["id"] for r in result["results"]]
            for r in result["results"]:
                pool[q, r["id"]] = [q, r["id"], r["title"], r["price"], ""]
            if not labels:
                continue
            gain = sum(1 / log2(i + 2) for i, p in enumerate(ids[:10]) if p in labels)
            ideal = sum(1 / log2(i + 2) for i in range(min(10, len(labels))))
            measurements.append(
                (
                    kind,
                    len(labels.intersection(ids)) / len(labels),
                    gain / ideal,
                    result["ms"],
                )
            )

        def aggregate(key, measurements):
            sub = [r[1:] for r in measurements if key == "all" or r[0] == key]
            a = np.array(sub)
            return {
                "n": len(sub),
                "recall_20": float(a[:, 0].mean()),
                "ndcg_10": float(a[:, 1].mean()),
                "p95_ms": float(np.percentile(a[:, 2], 95)),
            }

        report[mode] = {
            k: aggregate(k, measurements)
            for k in ["all", *sorted({r[0] for r in measurements})]
        }
        print(mode, report[mode]["all"], flush=True)
    report["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (ROOT / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    rows = list(pool.values())
    random.Random(231).shuffle(rows)
    with (DATA / "blind-pool-v2.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["query", "id", "title", "price", "relevance_0_1_2"])
        writer.writerows(rows)


if __name__ == "__main__":
    evaluate()
