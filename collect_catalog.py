"""Collect a dated snapshot of public product cards. Only direct full prices in UZS."""

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

TODAY = datetime.now(ZoneInfo("Asia/Tashkent")).date().isoformat()
OUT = Path(__file__).parent / "data" / "retail" / TODAY
SHOPS = {
    "asaxiy.uz": (
        "product",
        {
            "kompyutery-i-orgtehnika/noutbuki/noutbuki-2": 18,
            "telefony-i-gadzhety/telefony/smartfony": 18,
            "televizory-video-i-audio/televizory": 8,
            "bytovaya-tehnika": 11,
            "klimaticheskaya-tehnika": 7,
            "kompyutery-i-orgtehnika": 8,
            "detskiye-tovari": 5,
            "sport-i-otdyh": 5,
            "dlya-doma": 6,
            "posuda": 5,
            "instrumenty-i-avtotovary": 7,
            "knigi/asaxiybooks-kitoblari": 5,
            "mebel": 4,
        },
    ),
    "olcha.uz": (
        "oz/category",
        {
            "noutbuki-planshety-kompyutery/noutbuki": 9,
            "telefony-gadzhety-aksessuary/telefony": 16,
            "telefony-gadzhety-aksessuary/planshety": 6,
            "telefony-gadzhety-aksessuary/smart-watches": 6,
            "telefony-gadzhety-aksessuary/aksessuary/garnitury": 6,
            "televizory-audio-i-videotekhnika/televizory": 7,
            "noutbuki-planshety-kompyutery/monitory": 6,
            "noutbuki-planshety-kompyutery/printery": 5,
            "bytovaya-tekhnika-dlya-doma/stiralnye-mashiny": 7,
            "bytovaya-tekhnika-dlya-doma/klimaticheskaya-tekhnika/konditsionery": 7,
            "bytovaya-tekhnika-dlya-doma/tovary-dlya-ukhoda-za-odezhdoy/utyugi": 4,
            "bytovaya-tekhnika-dlya-doma/pylesosy-i-aksessuary": 7,
            "tekhnika-dlya-kukhni/krupnaya-kukhonnaya-tekhnika/kholodilniki-i-morozilnye-kamery-1": 9,
            "telefony-gadzhety-aksessuary/aksessuary/power-bank": 4,
            "dlya-geymerov": 5,
            "avtomobilnye-aksessuary": 6,
        },
    ),
}


def cards(html, host):
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for card in soup.select(".product-card"):
        a = card.select_one("a.product-card__link[href]")
        if a is None:
            continue
        path = urlsplit(a["href"]).path
        if not re.fullmatch(r"/(?:oz/product/view|product)/[A-Za-z0-9_-]+", path):
            continue
        if host == "olcha.uz":
            name = card.select_one(".product-card__brand-name")
            full = card.select_one(".price__main")
            if full is None:
                continue
            amount = re.sub(r"\D", "", full.get_text(strip=True))
        else:
            name = card.select_one(".product__item__info-title")
            amount = card.get("data-actual-price", "")
        if not name or not amount.isdigit() or not 1000 <= int(amount) <= 2_000_000_000:
            continue
        title = " ".join(name.get_text(" ", strip=True).split())
        if not 3 <= len(title) <= 240:
            continue
        uid = hashlib.sha256(path.encode()).hexdigest()[:12]
        rows.append(
            {
                "id": host[0] + uid,
                "title": title,
                "price": int(amount),
                "source": host,
                "url": f"https://{host}{path}",
            }
        )
    return rows


def collect(host):
    prefix, categories = SHOPS[host]
    base = "https://" + host
    session = requests.Session()
    resp = session.get(base + "/robots.txt", timeout=30)
    resp.raise_for_status()
    rules = RobotFileParser()
    rules.parse(resp.text.splitlines())
    delay = max(1.5, rules.crawl_delay("*") or 0)
    done = set()
    for n in range(1, max(categories.values()) + 1):
        for slug, max_pages in categories.items():
            if slug in done or n > max_pages:
                continue
            url = f"{base}/{prefix}/{slug}"
            if n > 1:
                url += f"/page={n}" if host == "asaxiy.uz" else f"?page={n}"
            if not rules.can_fetch("*", url):
                done.add(slug)
                continue
            dest = OUT / (host + "-" + slug.replace("/", "_") + f"-{n:02d}.json")
            if dest.exists():
                continue
            time.sleep(delay)
            try:
                response = session.get(url, timeout=30, allow_redirects=False)
                if response.status_code in [401, 403, 429]:
                    print("Stopped", host, response.status_code, flush=True)
                    return
                if response.status_code != 200:
                    print(response.status_code, slug, flush=True)
                    done.add(slug)
                    continue
                rows = cards(response.content.decode(), host)
                if rows:
                    dest.write_text(
                        json.dumps(
                            {"url": url, "date": TODAY, "products": rows},
                            ensure_ascii=False,
                        )
                    )
                print(host, n, slug.split("/")[-1], len(rows), flush=True)
                if len(rows) < 12:
                    done.add(slug)
            except requests.RequestException as e:
                print(url, str(e)[:100], flush=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    # Freeze the rate inside this snapshot so resuming on the same day is stable.
    rate_path = OUT / "rate.json"
    if not rate_path.exists():
        response = requests.get(
            "https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/", timeout=30
        )
        response.raise_for_status()
        quote = response.json()[0]
        if (
            quote["Ccy"] != "USD"
            or int(quote["Nominal"]) != 1
            or float(quote["Rate"]) <= 0
        ):
            raise ValueError("Invalid USD quote")
        rate_path.write_text(json.dumps(quote))
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(collect, SHOPS))
