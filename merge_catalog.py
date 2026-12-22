"""Merge dated retail cards after collect_catalog.py. Keep only facts for retrieval."""

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path


def merge(folder, rate):
    products = []
    seen = set()
    for file in sorted(folder.glob("*.uz-*.json")):
        page = json.loads(file.read_text())
        if page["date"] != folder.name:
            raise ValueError("Inconsistent date")
        for item in page["products"]:
            item["title"] = re.sub(
                r"\.?\s*BESTSELLER[.!]*$", "", item["title"], flags=re.IGNORECASE
            ).strip()
            name = unicodedata.normalize("NFKC", item["title"]).casefold()
            if re.search(r"(\+?998[0-9]{9}|https?://|\b18\+|[<>])", name):
                continue
            signature = (item["source"], re.sub(r"\W+", "", name))
            if signature in seen or item["id"] in seen:
                continue
            products.append(item)
            seen.update((signature, item["id"]))
    if not products:
        raise ValueError("No valid public offers collected")
    if rate["Ccy"] != "USD" or int(rate["Nominal"]) != 1 or float(rate["Rate"]) <= 0:
        raise ValueError("Expected official UZS price per USD")
    return {
        "date": folder.name,
        "usd_uzs": float(rate["Rate"]),
        "rate_date": datetime.strptime(rate["Date"], "%d.%m.%Y").date().isoformat(),
        "rate_source": "https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/",
        "products": products,
    }


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent / "data"
    folder = max(p for p in (directory / "retail").iterdir() if p.is_dir())
    snapshot = merge(folder, json.loads((folder / "rate.json").read_text()))
    (directory / "retail.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    )
    macs = [r for r in snapshot["products"] if "macbook" in r["title"].lower()]
    print(
        len(snapshot["products"]),
        "added rows,",
        len(macs),
        "MacBooks,",
        sum(p["price"] <= 1000 * snapshot["usd_uzs"] for p in macs),
        "under $1000",
    )
