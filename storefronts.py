"""Additional public store cards. Never follow product detail, user or cart links."""

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from collect_catalog import OUT, TODAY

KIND = {
    "idea.uz": ".group\\/product",
    "mediapark.uz": ".product-cart",
    "texnomart.uz": ".product-item-wrapper",
}


def cards(soup, host):
    rows = {}
    for n in soup.select(KIND[host]):
        if host == "mediapark.uz":
            ref = n.get("href", "")
            title = n.select_one("h3")
            numbers = [
                s
                for s in n.stripped_strings
                if re.fullmatch(r"\d{1,3}(?:\s\d{3}){1,3}", s)
            ]
            if not numbers or not re.search(
                r"so['ʻ‘’]m\s*$", n.get_text(" ", strip=True)
            ):
                continue
            full = numbers[-1]
        else:
            title = next(
                (a for a in n.select('a[href*="/product/"]') if a.get_text(strip=True)),
                None,
            )
            if not title:
                continue
            ref = title["href"]
            pr = (
                n.select_one(".product-price__current")
                if host == "texnomart.uz"
                else next(
                    (
                        p
                        for p in n.select(".font-bold")
                        if re.fullmatch(r"[\d\s]+so.m", p.get_text(strip=True))
                    ),
                    None,
                )
            )
            if not pr:
                continue
            full = pr.get_text(strip=True)
        path = urlsplit(ref).path
        if not title or not re.fullmatch(
            r"/(?:uz/products/view|uz/product|product/detail)/[\w-]+/?", path
        ):
            continue
        price = int(re.sub(r"\D", "", full) or 0)
        text = " ".join(title.get_text(" ", strip=True).split())
        if 1000 <= price <= 2_000_000_000 and 4 <= len(text) <= 240:
            rows[path] = dict(
                id=host[0] + hashlib.sha256(path.encode()).hexdigest()[:12],
                title=text,
                price=price,
                source=host,
                url="https://" + host + path,
            )
    return list(rows.values())


def collect(host):
    base = "https://" + host
    s = requests.Session()
    s.headers["User-Agent"] = "PortfolioCatalog/1.0 (+https://abbosovm.uz/)"
    resp = s.get(base + "/robots.txt", timeout=35)
    resp.raise_for_status()
    rules = RobotFileParser()
    rules.parse(resp.text.splitlines())

    def get(path):
        if not rules.can_fetch("PortfolioCatalog", base + path) or (
            host == "texnomart.uz" and ("?" in path or "page" in path)
        ):
            return None
        time.sleep(max(2.5, rules.crawl_delay("*") or 0))
        try:
            r = s.get(base + path, timeout=32, allow_redirects=False)
        except requests.RequestException:
            return None
        if r.status_code in (401, 403, 429):
            raise RuntimeError(f"stop {r.status_code}")
        return (
            BeautifulSoup(r.content.decode(), "html.parser")
            if r.status_code == 200
            else None
        )

    home = get("/" if host == "texnomart.uz" else "/uz")
    if not home:
        return
    regex = {
        "mediapark.uz": r"/uz/products/category/[\w-]+/[\w-]+",
        "idea.uz": r"/uz/category/\d+-[\w-]+",
        "texnomart.uz": r"/katalog/[\w-]+/",
    }[host]
    paths = list(
        dict.fromkeys(
            a["href"] for a in home.select("a[href]") if re.fullmatch(regex, a["href"])
        )
    )
    if host == "texnomart.uz":
        paths += [
            "/katalog/" + key + "/"
            for key in "smartfony noutbuki televizory kondicionery planshety holodilniki stiranlye-mashiny pylesosy naushniki monitory".split()
        ]
    print(host, len(paths), "categories", flush=True)
    for page in range(1, 13 if host != "texnomart.uz" else 2):
        more = []
        for slug in paths:
            path = (
                slug
                if page == 1
                else slug
                + (f"?page={page}" if host == "mediapark.uz" else f"/page_{page}")
            )
            dest = OUT / (
                host
                + "-"
                + slug.split("/")[-1 if slug[-1] != "/" else -2]
                + f"-{page:02}.json"
            )
            if dest.exists():
                if json.loads(dest.read_text()).get("next"):
                    more.append(slug)
                continue
            soup = get(path)
            if not soup:
                continue
            rows = cards(soup, host)
            following = slug + (
                f"?page={page + 1}" if host == "mediapark.uz" else f"/page_{page + 1}"
            )
            has_next = bool(rows and soup.find("a", href=following))
            if has_next:
                more.append(slug)
            if rows:
                tmp = dest.with_suffix(".tmp")
                tmp.write_text(
                    json.dumps(
                        dict(date=TODAY, url=base + path, next=has_next, products=rows),
                        ensure_ascii=False,
                    )
                )
                tmp.replace(dest)
            print(host, path, len(rows), flush=True)
        paths = more


def safe(host):
    try:
        collect(host)
    except Exception as e:
        print(host, str(e)[:90], flush=True)
        return False
    return True


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(3) as pool:
        if not all(list(pool.map(safe, KIND))):
            raise SystemExit(1)
