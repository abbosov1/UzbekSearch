"""Bounded Chromium confirmation of pre-frozen hosted query-intent regressions.

Only the immutable existing public catalog and baseline HTML are read. No
seller scraping, E5/CLIP invocation, publication or new catalog/model data.
The source app module and local pinned budget/memory helpers run in Chromium;
visual CSS/assist assets are intentionally out of scope.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
HF = "https://huggingface.co/spaces/abbosov/uzbeksearch/resolve/e9d78193347b61b061101193c24bcc00bc4fe965/"
CATALOG_SHA = "37ef15e34101dd68a291697fa770895d230b5b44babaa56e3f6f839d779235ba"
BASE_HTML_SHA = "1fe966791f929fddadf49d389db0ac6ac09baafe85ede86dbfba74892d8cb3e8"
# Pre-frozen independent query intents; expected counts confirmed from the
# unchanged 8,671-offer catalog before PR, not generic relevance labels.
CASES = json.loads("[[\"H1\",\"Samsung Galaxy A36 telefon 6 mln so‘mgacha\",6000000,\"Galaxy A36 direct title model token; no different model/cover\"],[\"H2\",\"Galaxy S24 10 mln so‘mgacha\",10000000,\"Galaxy S24 family direct phone, visible S24 token\"],[\"H3\",\"Samsung Galaxy M35 5 mln so‘mgacha\",5000000,\"Galaxy M35 direct phone\"],[\"H4\",\"Самсунг Galaxy А26 телефон 5 млн сўмгача\",5000000,\"Galaxy A26 direct phone, mixed script\"],[\"H5\",\"iPhone 14 telefon чехол эмас 7 mln so‘mgacha\",7000000,\"iPhone 14 family direct phone no covers\"],[\"H6\",\"айфон 15 g‘ilof emas 9 mln so‘mgacha\",9000000,\"iPhone 15 family direct phone no covers\"],[\"H7\",\"Samsung Galaxy A36 g‘ilof emas 6 mln so‘mgacha\",6000000,\"Galaxy A36 direct phone no covers\"],[\"C1\",\"iPhone 14 g‘ilof 150 ming so‘mgacha\",150000,\"affirmative iPhone 14 cover; reasonable prior results unchanged\"],[\"C2\",\"Asus noutbuk 8/256 7 mln so‘mgacha\",7000000,\"unrelated hard memory/cap unchanged\"],[\"C3\",\"Samsung televizor 43 dyuym 5 mln so‘mgacha\",5000000,\"non-Galaxy category unchanged\"],[\"C4\",\"A36 USB kabel 200 ming so‘mgacha\",200000,\"unbranded alphanumeric token unchanged\"],[\"C5\",\"iPhone 14 1 so‘mgacha\",1,\"hard cap unchanged empty\"],[\"C6\",\"iPhone 14 g‘ilof emas kabel 150 ming so‘mgacha\",150000,\"ambiguous positive cable request not rewritten\"]]")
COUNTS = {"H1": (106, 4), "H2": (164, 0), "H3": (94, 0),
          "H4": (86, 4), "H5": (3, 0), "H6": (4, 0), "H7": (114, 4)}
MODELS = {"H1": "a36", "H2": "s24", "H3": "m35", "H4": "a26",
          "H5": "14", "H6": "15", "H7": "a36"}
ACCESSORY = re.compile(r"chexol|g.ilof|gilof|case|kabel|adapter|ushlagich|himoya|oyna|charger|uchun|cover|чехол", re.I)


def immutable(name, expected, ceiling):
    req = Request(HF + name, headers={"User-Agent": "ReadOnlyCatalogAudit/1.0"})
    with urlopen(req, timeout=60) as response:
        if urlsplit(response.url).hostname != "huggingface.co":
            raise ValueError("Unexpected immutable asset redirect")
        blob = response.read(ceiling + 1)
    if len(blob) > ceiling or sha256(blob).hexdigest() != expected:
        raise ValueError(f"Immutable asset mismatch: {name}")
    return blob


def direct(code, title):
    # Strict title-only proxy; no purchase/availability/spec verification.
    text = title.casefold().replace("а", "a").replace("с", "c")
    family = "iphone" if code in ("H5", "H6") else "galaxy"
    return not ACCESSORY.search(text) and family in text and bool(
        re.search(r"(?<!\w)" + MODELS[code] + r"(?!\w)", text))


def run(browser, html, catalog, lookup):
    page = browser.new_page()
    assets = {
        "index.html": (html, "text/html"),
        "catalog.json": (catalog, "application/json"),
        "budget.mjs": ((ROOT / "webapp/budget.mjs").read_bytes(), "text/javascript"),
        "memory.mjs": ((ROOT / "webapp/memory.mjs").read_bytes(), "text/javascript"),
    }
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def serve(route):
        target = urlsplit(route.request.url)
        if target.hostname != "pinned.local":
            route.abort()
            return
        path = target.path.strip("/") or "index.html"
        if path in assets:
            body, mime = assets[path]
            route.fulfill(status=200, body=body, content_type=mime)
        elif path in ("design.css", "finish.css", "assist.js", "favicon.ico"):
            route.fulfill(status=200, body="", content_type="text/css" if path.endswith(".css") else "text/javascript")
        else:
            route.abort()

    page.route("**/*", serve)
    try:
        page.goto("http://pinned.local/", wait_until="domcontentloaded")
        page.wait_for_function("document.querySelector('#status').textContent.startsWith('Tezkor')")
        assert not page.locator("#semantic").is_checked()
        result = {}
        for code, query, cap, _ in CASES:
            page.locator("#q").fill(query)
            page.locator("#go").click()
            page.wait_for_function("!document.getElementById('go').disabled")
            status = page.locator("#status").inner_text()
            assert status.startswith("Tezkor")
            more = page.locator("#out > button")
            for _ in range(600):
                if not more.count():
                    break
                assert more.inner_text().startswith("Yana ")
                more.click()
            else:
                raise RuntimeError("Pagination limit exceeded")
            cards = page.locator("#out article").evaluate_all("""els => els.map(el => ({
              title: el.querySelector("h2").textContent,
              key: JSON.parse(el.querySelector("[data-offer]").dataset.offer)
            }))""")
            keys = []
            for card in cards:
                key = tuple(card["key"])
                item = lookup[key]
                assert item["title"] == card["title"] and item["price"] <= cap
                keys.append(key)
            result[code] = (status, keys)
        assert not errors, errors
        return result
    finally:
        page.close()


def main():
    catalog = immutable("catalog.json", CATALOG_SHA, 3_000_000)
    data = json.loads(catalog)
    assert len(data["products"]) == 8671
    lookup = {(p["source"], p["id"]): p for p in data["products"]}
    old_html = immutable("index.html", BASE_HTML_SHA, 100_000)
    new_html = (ROOT / "webapp/index.html").read_bytes()
    # The CI runner's preinstalled Chrome, no separate model or browser download.
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            old = run(browser, old_html, catalog, lookup)
            new = run(browser, new_html, catalog, lookup)
        finally:
            browser.close()
    total_old, total_new, direct_old, direct_new = 0, 0, 0, 0
    for code, _, _, _ in CASES:
        if code.startswith("C"):
            assert old[code] == new[code], code
            continue
        a, b = old[code][1], new[code][1]
        assert (len(a), len(b)) == COUNTS[code], code
        relevant_a = {key for key in a if direct(code, lookup[key]["title"])}
        relevant_b = {key for key in b if direct(code, lookup[key]["title"])}
        assert relevant_a == relevant_b == set(b), code
        total_old += len(a)
        total_new += len(b)
        direct_old += sum(direct(code, lookup[key]["title"]) for key in a[:5])
        direct_new += sum(direct(code, lookup[key]["title"]) for key in b[:5])
        print(code, len(a), "->", len(b), "exact device IDs retained", len(relevant_b))
    assert (total_old, total_new, direct_old, direct_new) == (571, 12, 11, 12)
    print("PASS Chromium: 7 held-out target intents, 6 whole-list controls, all 12 direct title-confirmed devices retained; 559 wrong titles removed, zero budget violations; no E5 inference.")


if __name__ == "__main__":
    main()
