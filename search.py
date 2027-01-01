"""Offline product retrieval. Prices are snapshot data, denominated in UZS."""

import csv
import hashlib
import io
import json
import os
import re
import time
import unicodedata
import zipfile
from bisect import bisect_left
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz, process
from sklearn.feature_extraction.text import TfidfVectorizer

from e5 import E5
from memory_limits import memory_limits, title_memory
from price_language import normalize_budget_ceilings, require_supported_price_bounds

ROOT = Path(__file__).resolve().parent
SHARED = ROOT.parent / "PortfolioLab/assets"
ASSETS = Path(
    os.getenv("PORTFOLIO_ASSETS", SHARED if SHARED.exists() else ROOT / "data/assets")
)
DATA = ROOT / "data"
SNAPSHOT = "584e4200f02f8c927d4a69aff1f4519a0c8ea368440cb502c4546b410b17c870"
ALIASES = {
    "mackbook": "macbook",
    "mac book": "macbook",
    "makbook": "macbook",
    "mack book": "macbook",
    "macbuk": "macbook",
    "makbuk": "macbook",
    "macbok": "macbook",
    "макбук": "macbook",
    "мак бук": "macbook",
    "макбоок": "macbook",
    "макбок": "macbook",
    "эйр": "air",
    "айфон": "iphone",
    "ayfon": "iphone",
    "iphone": "iphone",
    "айпад": "ipad",
    "айподс": "airpods",
    "самсунг": "samsung",
    "редми": "redmi",
    "сяоми": "xiaomi",
    "планшет": "planshet",
    "про": "pro",
    "макс": "max",
    "ноутбуки": "noutbuk",
    "смартфон": "smartfon",
    "эр": "air",
    "ноут": "noutbuk",
    "телефон": "telefon",
    "play station": "playstation",
    "эйрподс": "airpods",
    "чехол": "chexol",
    "асус": "asus",
    "леново": "lenovo",
    "наушники": "quloqchin",
    "беспроводные": "simsiz",
    "утюг": "dazmol",
    "пылесос": "changyutgich",
    "холодильник": "sovutgich",
    "кондиционер": "konditsioner",
    "зонт": "soyabon",
    "кроссовки": "krossovka",
    "ноутбук": "noutbuk",
    "сумка": "sumka",
    "телевизор": "televizor",
    "стиральная машина": "kir yuvish mashinasi",
    "футболка": "futbolka",
    "джинсы": "jinsi",
    "болалар": "bolalar",
    "женские": "ayollar",
    "мужские": "erkaklar",
    "детские": "bolalar",
    "чангютгич": "changyutgich",
    "музлатгич": "sovutgich",
    "muzlatgich": "sovutgich",
    "airpods": "airpods simsiz quloqchin",
    "naushnik": "quloqchin",
    "холодилник": "sovutgich",
    "krasovka": "krossovka",
    "televizorlar": "televizor",
    "tv": "televizor",
    "pilesos": "changyutgich",
    "utyug": "dazmol",
    "laptop": "noutbuk",
}
ABC = str.maketrans(
    dict(
        zip(
            "абвгғдеёжзийкқлмнопрстуўфхҳцчшщъыьэюя",
            [
                "a",
                "b",
                "v",
                "g",
                "g",
                "d",
                "e",
                "yo",
                "j",
                "z",
                "i",
                "y",
                "k",
                "q",
                "l",
                "m",
                "n",
                "o",
                "p",
                "r",
                "s",
                "t",
                "u",
                "o",
                "f",
                "x",
                "h",
                "ts",
                "ch",
                "sh",
                "sh",
                "'",
                "i",
                "'",
                "e",
                "yu",
                "ya",
            ],
        )
    )
)
MARKS = str.maketrans("", "", "'‘’ʻʼ`")


# Exact revised forms of existing product/accessory vocabulary. NFC is only
# used for internal matching; unknown brand diacritics and raw titles remain.
REVISED_PRODUCT_TERMS = {
    "quloqçin": "quloqchin",
    "çangyutgiç": "changyutgich",
    "çexol": "chexol",
    "planşet": "planshet",
    "ğilof": "gilof",
    "yuviş": "yuvish",
    "maşinasi": "mashinasi",
    "sovutgiç": "sovutgich",
    "muzlatgiç": "muzlatgich",
    "quvvatlagiç": "quvvatlagich",
    "zaryadlovçi": "zaryadlovchi",
    "zaryadlaş": "zaryadlash",
}


def clean(text):
    internal = unicodedata.normalize("NFC", text.casefold().translate(MARKS))
    return " ".join(REVISED_PRODUCT_TERMS.get(word, word) for word in re.findall(r"\w+", internal))


def expand(text):
    text = clean(text)
    for k, v in ALIASES.items():
        text = re.sub(r"\b" + k + r"\b", v, text)
    return clean(text.translate(ABC))


# Never interpret an isolated model number as money. Dollar amounts use
# the same dated CBU rate as the web catalog, including for explicit "$".
USD = r"(?:\$|usd|dol{1,2}ar(?:s|i)?|доллар(?:ов|а)?)"
MONEY = re.compile(
    rf"""(?<![\w.,])(?:(?P<prefix>до|max|under|up\s+to)\s+)?
    (?:(?P<before>{USD})\s*)?
    (?P<value>(?:\d{{1,3}}(?:[ .,\u00a0\u202f]\d{{3}})+|\d+)(?:[.,]\d{{1,2}})?)
    (?:\s*(?P<scale>ming|минг|тыс(?:яч)?|mln|million|миллион(?:ов|а)?|млн|k))?
    (?:\s*(?P<currency>{USD}|so['‘’ʻʼ\x60]?m|uzs|с[ўу]м))?
    (?:\s*(?P<end>gacha|dan\s+arzon|гача))?(?!\w)""",
    re.IGNORECASE | re.VERBOSE,
)
DOLLAR = re.compile(USD, re.IGNORECASE)
FOCUS = {
    "macbook",
    "iphone",
    "ipad",
    "airpods",
    "playstation",
    "imac",
    "galaxy",
    "thinkpad",
    "redmi",
    "pixel",
    "samsung",
    "lenovo",
    "xiaomi",
    "huawei",
    "asus",
    "acer",
    "poco",
    "honor",
}
ACCESSORIES = {
    "g'ilof",
    "gilof",
    "sumka",
    "chexol",
    "chehol",
    "чехол",
    "case",
    "kabel",
    "кабель",
    "adapter",
    "zaryadlovchi",
    "himoya",
    "подставка",
    "uchun",
    "для",
    "cover",
    "aksessuar",
    "nakladka",
    "oynasi",
    "pleonka",
    "charger",
    "battery",
    "batareya",
    "klaviatura",
    "стекло",
    "quvvatlagich",
    "zaryadlash",
}
MODELS = {
    "air",
    "pro",
    "neo",
    "max",
    "mini",
    "plus",
    "ultra",
    "lite",
    "m1",
    "m2",
    "m3",
    "m4",
    "m5",
    "m6",
}
STOP = {
    "va",
    "uchun",
    "dlya",
    "kerak",
    "menga",
    "arzon",
    "yaxshi",
    "ber",
    "topib",
    "bilan",
}


def browser_rules():
    # Send exactly the same pattern and eligibility lists to the browser.
    pattern = "".join(line.strip() for line in MONEY.pattern.splitlines())
    return {
        "pattern": pattern.replace("(?P<", "(?<")
        .replace(r"\w", r"\p{L}\p{N}_")
        .replace(r"(?!\p{L}\p{N}_)", r"(?![\p{L}\p{N}_])"),
        "usd": USD,
        "focus": sorted(FOCUS),
        "models": sorted(MODELS),
        "accessories": sorted(ACCESSORIES),
        "stop": sorted(STOP),
    }


def retail():
    manifest = json.loads((ROOT / "sources.json").read_text())
    key = "retail.json"
    path = ASSETS / key
    if not path.is_file():
        raise FileNotFoundError(
            "Missing store snapshot. Run python fetch.py retail.json first."
        )
    if hashlib.sha256(path.read_bytes()).hexdigest() != manifest[key]["sha256"]:
        raise ValueError("Unexpected retail snapshot")
    return json.loads(path.read_text())


RETAIL = retail()
RATE = Decimal(str(RETAIL["usd_uzs"]))


def budget(text, exchange_rate=RATE):
    text = normalize_budget_ceilings(text)
    require_supported_price_bounds(text)
    # In "iPhone 15 500 USD", 15 is the model. Separate it before parsing grouped amounts.
    text = re.sub(
        rf"\b((?:iphone|айфон|ayfon|macbook|mackbook|макбук|pixel|redmi)\s+\d{{2}})\s+(?=\d{{3}}\s*{USD})",
        r"\1 · ",
        text,
        flags=re.IGNORECASE,
    )
    limits = []

    def replace(m):
        if not (m["prefix"] or m["end"] or m["before"] or m["currency"]):
            return m[0]
        scale = (m["scale"] or "").casefold()
        multiplier = (
            1_000_000
            if scale in ("mln", "million", "млн") or scale.startswith("миллион")
            else 1000
            if scale
            else 1
        )
        raw = re.sub(r"[\s.,](?=\d{3}(?:\D|$))", "", m["value"])
        number = Decimal(raw.replace(",", "."))
        usd = bool(m["before"] or DOLLAR.fullmatch(m["currency"] or ""))
        limits.append(
            (min(2**53 - 1, int(number * multiplier * (exchange_rate if usd else 1))), usd)
        )
        return " "

    query = MONEY.sub(replace, text)
    cap, dollars = min(limits, default=(None, False))
    return " ".join(query.replace("·", " ").split()), cap, dollars


def parse(text):
    return budget(text)[:2]


# Restrict exact model matching to explicit Galaxy phone-family codes.
GALAXY_MODEL = re.compile(r"(?:^|\s)galaxy\s+([ams]\d{2}(?:s|e|fe)?)(?=\s|$)", re.IGNORECASE)
NEGATED_COVER = re.compile(
    r"(?<!\w)(?:g['‘’ʻʼ`]?ilof|ğilof|ғилоф|чехол|chexol|chehol|case)\s+(?:emas|эмас)(?!\w)",
    re.IGNORECASE,
)
PHONE_FOCUS = {"iphone", "galaxy", "redmi", "pixel", "samsung", "poco", "honor", "xiaomi", "huawei"}


def without_negated_cover(text):
    """Only strip unambiguous cover+emas phrases for a recognized phone query."""
    candidate = NEGATED_COVER.sub(" ", text)
    if candidate == text:
        return text
    terms = set(expand(candidate).split()) - STOP
    # A second explicit accessory request may express a different intent.
    phone = bool(terms & {"iphone", "galaxy", "redmi", "pixel"}) or (
        bool(terms & PHONE_FOCUS) and bool(terms & {"telefon", "smartfon"})
    )
    if phone and not terms & ACCESSORIES:
        return " ".join(candidate.split())
    return text



# Explicit generic wireless-headphone title evidence, not verified specifications.
def explicit_wireless_headphones(terms):
    return len(terms) == 2 and "simsiz" in terms and bool(terms & {"quloqchin", "quloqchinlar"})


_HEADPHONE_WORD = re.compile(r"^(?:quloqchin|қулоқчин|naushnik|наушник|minigarnitur|earbuds|headphones)")
_HEADSET_WORD = re.compile(r"^(?:garnitur|гарнитур)")
_HEADSET_CONTEXT = re.compile(r"^(?:oyin|geym|gam|mikrofon|микрофон|ўйин|уйин|bluetooth|headset)")
_WIRELESS_WORD = re.compile(r"^(?:simsiz|симсиз|bluetooth|tws|wireless)$|^беспроводн")
_ACCESSORY_WORD = re.compile(r"^(?:gilof|ғилоф|chexol|chehol|чехол|case|adapter|kabel|кабель|zaryadlovchi|quvvatlagich)")


def wireless_headphone_title(title):
    words = title.split()
    family = "airpods" in words or bool(re.search(r"(?:^| )(?:redmi|galaxy|pixel) buds(?: |$)", title))
    headset = any(_HEADPHONE_WORD.match(w) for w in words) or (
        any(_HEADSET_WORD.match(w) for w in words) and any(_HEADSET_CONTEXT.match(w) for w in words)
    )
    wireless = any(_WIRELESS_WORD.match(w) for w in words)
    if not (family or headset) or not (family or wireless) or (not wireless and any(w in {"simli", "симли", "wired"} or w.startswith("проводн") for w in words)):
        return False
    lead = words[1] if len(words) > 1 and words[0].startswith("silikon") else (words[0] if words else "")
    if _ACCESSORY_WORD.match(lead):
        return False
    for i in range(len(words) - 1):
        if _HEADPHONE_WORD.match(words[i]) or words[i] in {"airpods", "buds"}:
            if words[i + 1] == "uchun":
                return False
            if _ACCESSORY_WORD.match(words[i + 1]) and (i + 2 >= len(words) or words[i + 2] != "bilan"):
                return False
    if any(_ACCESSORY_WORD.match(w) for w in words) and re.search(r"(?:^| )(?:for|для) (?:bluetooth |wireless |беспроводн\w* )?(?:headphones|наушник\w*|earbuds|airpods)(?: |$)", title):
        return False
    if family and re.search(r"(?:^| )(?:airpods|(?:redmi|galaxy|pixel) buds)(?: (?:pro|max|plus|lite|active|[0-9]+)){0,3} (?:uchun|для|for)(?: |$)", title) and any(_ACCESSORY_WORD.match(w) for w in words):
        return False
    if family and not wireless and re.search(r"(?:^| )(?:airpods|(?:redmi|galaxy|pixel) buds)(?: (?:pro|max|plus|lite|active|[0-9]+)){0,3} (?:gilof|chexol|chehol|case|adapter|kabel)(?: |$)", title) and " bilan" not in title:
        return False
    return True


def matches(query, words, title, exact_models=()):
    focus = query & FOCUS
    if focus:
        if not (focus | (query & MODELS)).issubset(words):
            return False
        if any(not any(clean(w.translate(ABC)) == model for w in words) for model in exact_models):
            return False
        # A MacBook Neo with an A18 Pro chip is not a MacBook Pro.
        if "macbook" in query and any(
            f"macbook {line}" not in title for line in query & {"neo", "pro", "air"}
        ):
            return False
        if not query & ACCESSORIES and words & ACCESSORIES:
            return False
        if query & {
            "macbook",
            "iphone",
            "ipad",
            "galaxy",
            "redmi",
            "pixel",
            "playstation",
        } and any(t.isdecimal() and t not in words for t in query):
            return False
    return True


def products():
    path = ASSETS / "uzum.zip"
    if hashlib.sha256(path.read_bytes()).hexdigest() != SNAPSHOT:
        raise ValueError("Check catalog snapshot")
    with zipfile.ZipFile(path) as z:
        rows = csv.DictReader(io.TextIOWrapper(z.open("products.csv"), encoding="utf8"))
        base = [
            {
                "id": r["product_id"],
                "title": r["title"],
                "price": int(r["price_current"]),
            }
            for r in rows
            if r["is_adult"] == "0"
            and r["title"].strip()
            and int(r["price_current"]) > 0
        ]
    return base + RETAIL["products"]


class Search:
    def __init__(self):
        self.items = products()
        self.prices = np.array([r["price"] for r in self.items])
        self.titles = [
            re.sub(r"\bmac book\b", "macbook", clean(r["title"])).removesuffix(
                " narxi uchun top"
            )
            for r in self.items
        ]
        self.tokens = [set(t.split()) for t in self.titles]
        self.postings = defaultdict(list)
        for i, words in enumerate(self.tokens):
            for token in words:
                self.postings[token].append(i)
        self.terms = sorted(self.postings)
        self.word = TfidfVectorizer(dtype=np.float32)
        self.char = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), dtype=np.float32
        )
        self.words = self.word.fit_transform(self.titles)
        self.chars = self.char.fit_transform(self.titles)
        self.vocab = sorted(self.word.vocabulary_)
        self.encoder = E5(ASSETS)
        DATA.mkdir(exist_ok=True, parents=True)
        digest = hashlib.sha256(json.dumps(self.items).encode()).hexdigest()[:16]
        cache = DATA / f"{digest}-{self.encoder.model_name}.npy"
        if not cache.exists():
            vec = self.encoder.encode([p["title"] for p in self.items])
            tmp = cache.with_suffix(f".{os.getpid()}.tmp")
            with tmp.open("wb") as f:
                np.save(f, vec)
            tmp.replace(cache)
        self.vectors = np.load(cache, allow_pickle=False)

    def _memory_ok(self, i, ram, disk):
        if not (ram or disk):
            return True
        known_ram, known_disk = title_memory(self.items[i]["title"])
        return (not ram or (known_ram or 0) >= ram) and (not disk or (known_disk or 0) >= disk)

    def rank(self, text, mode="rerank", limit=10):
        start = time.perf_counter()
        stripped, min_ram, min_disk = memory_limits(text)
        q, cap, dollars = budget(stripped)
        if not clean(q):
            raise ValueError("Mahsulot nomini yozing")
        mask = (
            np.flatnonzero(self.prices <= cap)
            if cap is not None
            else np.arange(len(self.items))
        )
        if min_ram or min_disk:
            mask = np.asarray([i for i in mask if self._memory_ok(i, min_ram, min_disk)], dtype=int)
        rank_q = without_negated_cover(q)
        query = clean(rank_q)
        if mode not in ("keyword", "semantic"):
            query = expand(rank_q)
            tokens = []
            for t in query.split():
                if len(t) > 5 and t not in FOCUS and t not in self.word.vocabulary_:
                    match = process.extractOne(
                        t, self.vocab, scorer=fuzz.ratio, score_cutoff=87
                    )
                    if match:
                        t = match[0]
                tokens.append(t)
            query = " ".join(tokens)
        canonical_terms = expand(rank_q)
        terms = set(canonical_terms.split()) - STOP
        exact_models = GALAXY_MODEL.findall(canonical_terms)
        minimum = None
        if cap is not None and "macbook" in terms:
            minimum = min(
                (
                    item["price"]
                    for i, item in enumerate(self.items)
                    if matches(terms, self.tokens[i], self.titles[i], exact_models)
                    and terms.issubset(self.tokens[i])
                    and self._memory_ok(i, min_ram, min_disk)
                ),
                default=None,
            )
        if terms & FOCUS:
            mask = np.asarray(
                [i for i in mask if matches(terms, self.tokens[i], self.titles[i], exact_models)],
                dtype=int,
            )
        if explicit_wireless_headphones(terms):
            mask = np.asarray([i for i in mask if wireless_headphone_title(self.titles[i])], dtype=int)
        if mode == "keyword":
            score = (self.words @ self.word.transform([query]).T).toarray().ravel()
            # Preserve literal matches, including Cyrillic catalog titles. Only
            # if no eligible literal hit exists, try the existing alias/script
            # normalization used by the other lexical modes. Hard filters above
            # remain unchanged and this does not invoke the semantic encoder.
            if mask.size and re.search(r"[\u0400-\u052f]", query) and not np.any(score[mask] > 0):
                canonical = expand(rank_q)
                if canonical != query:
                    fallback = (self.words @ self.word.transform([canonical]).T).toarray().ravel()
                    if np.any(fallback[mask] > 0):
                        query, score = canonical, fallback
        else:
            dense = self.vectors @ self.encoder.encode([rank_q], query=True)[0]
            if mode == "semantic":
                score = dense
            else:
                char = (self.chars @ self.char.transform([query]).T).toarray().ravel()
                score = 0.55 * np.clip((dense - 0.68) / 0.3, 0, 1) + 0.45 * char
                meaningful = {w for w in terms if not w.isdecimal() and len(w) > 1}
                if meaningful:
                    supported = (char >= 0.23) | (dense >= 0.865)
                    for term in meaningful:
                        offset = bisect_left(self.terms, term)
                        while offset < len(self.terms) and self.terms[
                            offset
                        ].startswith(term):
                            supported[self.postings[self.terms[offset]]] = True
                            offset += 1
                    score[~supported] = 0
                if mode == "rerank":
                    pool = mask[np.argsort(-score[mask], kind="stable")[:70]]
                    rank_terms = [
                        t
                        for t in query.split()
                        if len(t) > 1 and t not in ("uchun", "va")
                    ]
                    for i in pool:
                        if score[i] <= 0:
                            continue
                        coverage = sum(
                            any(w.startswith(t) for w in self.titles[i].split())
                            for t in rank_terms
                        ) / max(1, len(rank_terms))
                        score[i] += 0.46 * coverage + 0.11 * (query in self.titles[i])
        if cap is not None and terms in (
            {"macbook"},
            {"macbook", "neo"},
            {"macbook", "air"},
            {"macbook", "pro"},
        ):
            order = mask[np.argsort(self.prices[mask], kind="stable")]
        else:
            order = mask[np.argsort(-score[mask], kind="stable")]
        return {
            "query": q,
            "normalized": query,
            "cap": cap,
            "currency": "USD" if dollars else "UZS",
            "rate_date": RETAIL["rate_date"],
            "usd_uzs": float(RATE),
            "catalog_size": len(self.items),
            "minimum_price_uzs": minimum if minimum and minimum > cap else None,
            "mode": mode,
            "ram_min_gb": min_ram,
            "storage_min_gb": min_disk,
            "ms": round((time.perf_counter() - start) * 1000, 2),
            "results": [
                dict(**self.items[i], score=round(float(score[i]), 4))
                for i in order[:limit]
                if score[i] > 0
            ],
        }


if __name__ == "__main__":
    engine = Search()
    print(len(engine.items), engine.rank("300 minggacha simsiz quloqchin", limit=3))
