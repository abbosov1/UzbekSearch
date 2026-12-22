"""Snapshots, comparable variants, natural-language constraints and a local price watchlist."""

import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from decimal import Decimal
from functools import lru_cache

import search
from merge_catalog import merge
from search import DATA, RETAIL, budget, clean, expand, matches, products

DB = DATA / "watch.sqlite3"


def database():
    db = sqlite3.connect(DB, timeout=8)
    db.execute(
        "CREATE TABLE IF NOT EXISTS watch(id TEXT PRIMARY KEY, cap INTEGER NOT NULL, last INTEGER)"
    )
    return db


def specs(name):
    s = name.lower().replace("гб", "gb").replace("тб", "tb")
    combo = re.search(
        r"\b(3|4|6|8|12|16|18|24|32|36|48|64|96|128)\s*(?:gb|g)?\s*[/+]\s*(\d{1,4})\s*(tb|gb)?\b",
        s,
    )
    ram = re.search(
        r"(?<![/\d])\b(3|4|6|8|12|16|18|24|32|36|48|64|96)\s*(?:gb|g)\b(?!\s*(?:ssd|hdd|vram|gddr))",
        s,
    )
    disk = re.search(r"\b(128|256|512|1024|2048|1|2|4)\s*(gb|tb)\b", s)
    if combo:
        cap = int(combo[2]) * (1024 if combo[3] == "tb" else 1)
        if cap >= 32:
            return int(combo[1]), cap
    return (
        int(ram[1])
        if ram and ("gb" in s and not re.search(r"iphone|ipad", s))
        else None,
        int(disk[1]) * (1024 if disk[2] == "tb" else 1) if disk else None,
    )


def family(title):
    m = re.search(
        r"\b(iphone\s*\d{2}\s*(?:pro max|pro|max|plus|air|e\b)?|galaxy\s*[as]\s*\d{2}\s*(?:ultra|fe|plus)?|macbook (?:neo|air|pro))\b",
        title,
    )
    if not m:
        return ""
    return re.sub(" ", "", m[1])


def group(t, ram, cap):
    f = family(t)
    if not f or not cap:
        return ""
    if f.startswith("macbook"):
        chip = re.search(r"\b(m[1-5]|a18)\s*(pro|max|ultra)?\b", t)
        size = re.search(r"\b(13|14|15|16)\b", t)
        if not ram or not chip or not size:
            return ""
        f += " " + chip[0].strip() + " " + size[0] + " " + str(ram)
    if f.startswith("galaxy") and not ram:
        return ""
    if f.startswith("galaxy"):
        f += " " + str(ram) + " " + ("5g" if "5g" in t else "other")
    return f + " " + str(cap)


def snapshots():
    for p in sorted((DATA / "retail").glob("20??-??-??")):
        if p.name <= RETAIL["date"] or not (p / "rate.json").is_file():
            continue
        if list(p.glob("*.uz-*.json")):
            yield merge(p, json.loads((p / "rate.json").read_text()))


def words(t):
    title = (
        re.sub(r"\bnoutbuk\w*", "noutbuk", clean(t))
        .replace("narxi uchun top", "")
        .replace("mac book", "macbook")
    )
    title = re.sub(r"\bsmartfon\w*", "smartfon", title)
    title = re.sub(r"\b(iphone|galaxy|redmi|macbook)(?=\d)", r"\1 ", title)
    return title, set(title.split())


@lru_cache
def catalog():
    base = products()
    idx = {
        str(p["id"]): dict(
            p,
            date=RETAIL["date"] if p.get("source") else "2026-10",
            source=p.get("source", "Uzum"),
        )
        for p in base
    }
    hist = defaultdict(list)

    def record(r):
        hist[str(r["id"])].append((r["date"], r["price"]))

    for item in idx.values():
        record(item)
    meta = RETAIL
    for snap in snapshots():
        if len(snap["products"]) < 50:
            continue
        meta = snap
        for p in snap["products"]:
            item = dict(p, date=snap["date"])
            idx[p["id"]] = item
            record(item)
    comparisons = defaultdict(list)
    prepared = []
    for item in idx.values():
        t, w = words(item["title"])
        ram, disk = specs(item["title"])
        kind = group(t, ram, disk)
        if not w.intersection(
            search.ACCESSORIES
            | {
                "sumka",
                "ryukzak",
                "g‘ilof",
                "adapter",
                "zaryadlovchi",
                "chexol",
                "sichqoncha",
                "plenka",
                "uchun",
            }
        ):
            if "macbook" in w:
                w.add("noutbuk")
            if "iphone" in w or ("galaxy" in w and "tab" not in w):
                w.add("smartfon")
            if kind:
                comparisons[kind].append(item)
        else:
            kind = ""
        prepared.append((item, t, w, ram, disk, kind))
    return idx, prepared, hist, comparisons, meta


def product_search(q, limit=24, offset=0):
    idx, prepared, hist, comparisons, meta = catalog()
    query, cap, usd = budget(q, Decimal(str(meta["usd_uzs"])))
    ram_match = re.search(
        r"(?i)\b(\d{1,3})\s*(?:gb|гб)\s*(?:ram|operativ|озу)\b", query
    )
    minram = int(ram_match[1]) if ram_match else None
    if ram_match:
        query = query.replace(ram_match[0], " ")
    disk = re.search(r"(?i)\b(\d{1,4})\s*(gb|tb|гб|тб)\s*(ssd|hdd|xotira)?\b", query)
    mindisk = (
        int(disk[1]) * (1024 if disk[2].lower() in ["tb", "тб"] else 1)
        if disk
        else None
    )
    if disk:
        query = query.replace(disk[0], " ")
    keys = set(expand(query).split()) - set(
        "uchun man manga menga kamida yaxshi eng arzon yangi programming dasturlash batareyasi batareya kuchli top topib ber va kerak yaxshi kerakli olmoqchiman gacha kerak подбери yaxshi qoyil narxi".split()
    )
    if "telefon" in keys:
        keys.remove("telefon")
        keys.add("smartfon")
    if "airpods" in keys:
        keys -= set(["simsiz", "quloqchin"])
    if "dazmol" in keys and "soch" not in keys:
        keys.discard("kiyim")
    if not keys:
        raise ValueError("Mahsulot nomini ham yozing")
    candidates = []
    required = keys.intersection(
        search.FOCUS
        | {
            "noutbuk",
            "smartfon",
            "iphone",
            "macbook",
            "samsung",
            "lenovo",
            "asus",
            "acer",
            "hp",
            "dazmol",
            "televizor",
            "krossovka",
            "quloqchin",
        }
    )
    for item, t, w, ram, size, kind in prepared:
        if minram and (ram or 0) < minram:
            continue
        if mindisk and (size or 0) < mindisk:
            continue
        if "dazmol" in keys and "soch" not in keys and "soch" in t:
            continue
        if (
            "iphone" in keys
            and "pro" not in keys
            and "max" not in keys
            and any(k.isdigit() for k in keys)
            and "pro" in w
        ):
            continue
        if not required <= w or not matches(keys, w, t):
            continue
        if (
            {"noutbuk", "smartfon", "iphone", "macbook"} & keys
            and not keys & search.ACCESSORIES
            and w
            & (
                search.ACCESSORIES
                | {
                    "ryukzak",
                    "chexol",
                    "uchun",
                    "adapter",
                    "sumka",
                    "plenka",
                    "sichqoncha",
                }
            )
        ):
            continue
        if keys & {"iphone", "macbook", "galaxy"} and not family(t):
            continue
        if "iphone" in keys and "pro" in keys and "max" not in keys and "max" in w:
            continue
        overlap = keys & w
        if not overlap:
            continue
        if any(k.isdigit() and k not in w for k in keys):
            continue
        candidates.append(
            (-len(overlap), item["price"], item["id"], (item, ram, size, kind))
        )
    candidates.sort()
    fits = [r for r in candidates if cap is None or r[1] <= cap]
    result = []
    for _, _, _, (item, ram, size, kind) in fits[offset : offset + limit]:
        other = {}
        for p in sorted(comparisons.get(kind, []), key=lambda a: a["price"]):
            if p["source"] != item["source"]:
                other.setdefault(p["source"], p)
        result.append(
            dict(
                **item,
                ram=ram,
                storage=size,
                history=hist[item["id"]],
                similar=list(other.values()),
                dollars=round(item["price"] / meta["usd_uzs"], 2),
            )
        )
    return dict(
        items=result,
        offset=offset,
        count=len(fits),
        cap=cap,
        rate=meta["usd_uzs"],
        rate_date=meta["rate_date"],
        minimum=min((r[1] for r in candidates), default=None),
        ram=minram,
        storage=mindisk,
        notes=["Batareya vaqti nomlardan ishonchli aniqlanmaydi."]
        if "batare" in q.lower()
        else [],
    )


def watch(uid, cap):
    if uid not in catalog()[0] or not 0 <= cap <= 2_000_000_000:
        raise ValueError("Taklif yoki narx noto‘g‘ri")
    with database() as db:
        if cap:
            db.execute("INSERT OR REPLACE INTO watch VALUES (?,?,NULL)", (uid, cap))
        else:
            db.execute("DELETE FROM watch WHERE id=?", (uid,))
    return alerts()


def alerts(send=False):
    idx, _, hist, _, meta = catalog()
    out = []
    with database() as db:
        for uid, cap, last in db.execute("SELECT id,cap,last FROM watch"):
            if uid not in idx:
                continue
            r = idx[uid]
            price = r["price"]
            active = price <= cap and r["date"] == meta["date"]
            out.append(dict(**r, cap=cap, active=active, history=hist[uid]))
            if send and active and (last is None or price < last):
                token = os.environ["SHOP_TELEGRAM_TOKEN"]
                try:
                    import requests

                    res = requests.post(
                        "https://api.telegram.org/bot" + token + "/sendMessage",
                        json={
                            "chat_id": os.environ["SHOP_CHAT_ID"],
                            "text": f"{r['title']}\n{price:,} UZS · {r['date']}\n{r.get('url', '')}",
                            "link_preview_options": {"is_disabled": True},
                        },
                        timeout=15,
                    )
                    if not res.json().get("ok"):
                        raise ValueError
                except Exception:
                    raise ValueError("Telegram delivery failed") from None
                db.execute("UPDATE watch SET last=? WHERE id=?", (price, uid))
    return out


def recommend(uid):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer

    idx, items, *_ = catalog()
    if uid not in idx:
        raise ValueError("Taklif topilmadi")
    docs = [t for _, t, *_ in items]
    matrix = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 4), dtype=np.float32
    ).fit_transform(docs)
    scores = (matrix @ matrix[list(idx).index(uid)].T).toarray().ravel()
    return [
        dict(**items[i][0], similarity=round(float(scores[i]), 4))
        for i in scores.argsort()[::-1]
        if scores[i] > 0.16 and items[i][0]["id"] != uid
    ][:5]


def train():
    catalog.cache_clear()
    idx, items, hist, groups, meta = catalog()
    shared = [k for k, v in groups.items() if len({r["source"] for r in v}) > 1]
    return dict(
        metrics=dict(
            records=len(idx),
            sources=len(set(r["source"] for r in idx.values())),
            comparable=len(shared),
            reobserved=sum(len(h) > 1 for h in hist.values()),
            changed=sum(len({p for _, p in h}) > 1 for h in hist.values()),
        ),
        stores=dict(Counter(r["source"] for r in idx.values())),
        rate=meta["usd_uzs"],
        date=meta["date"],
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="*")
    parser.add_argument("--watch", nargs=2, metavar=("ID", "UZS"))
    parser.add_argument(
        "--notify",
        action="store_true",
        help="Send eligible configured Telegram watches",
    )
    args = parser.parse_args()
    if args.watch:
        value = watch(args.watch[0], int(args.watch[1]))
    elif args.notify:
        value = alerts(send=True)
    elif args.query:
        value = product_search(" ".join(args.query))
    else:
        value = train()
    print(json.dumps(value, ensure_ascii=False, indent=2))
