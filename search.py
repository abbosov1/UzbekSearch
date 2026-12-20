"""Offline product retrieval. Prices are snapshot data, denominated in UZS."""

import csv
import hashlib
import io
import json
import os
import re
import time
import zipfile
from pathlib import Path
import numpy as np
from rapidfuzz import process, fuzz
from sklearn.feature_extraction.text import TfidfVectorizer
from e5 import E5

ROOT = Path(__file__).resolve().parent
SHARED = ROOT.parent / "PortfolioLab/assets"
ASSETS = Path(os.getenv("PORTFOLIO_ASSETS", SHARED if SHARED.exists() else ROOT / "data/assets"))
DATA = ROOT / "data"
SNAPSHOT = "584e4200f02f8c927d4a69aff1f4519a0c8ea368440cb502c4546b410b17c870"
ALIASES = {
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
            "a b v g g d e yo j z i y k q l m n o p r s t u o f x h ts ch sh sh ' i ' e yu ya".split(),
        )
    )
)
MARKS = str.maketrans("", "", "'‘’ʻʼ`")


def clean(text):
    return " ".join(re.findall(r"\w+", text.casefold().translate(MARKS)))


def expand(text):
    text = clean(text)
    for k, v in ALIASES.items():
        text = re.sub(r"\b" + k + r"\b", v, text)
    return clean(text.translate(ABC))


MONEY = r"(\d+(?:[.,]\d+)?)\s*(ming|тыс(?:яч)?|mln|million|млн|k)?\s*(?:so['‘’ʻ]?m|сум)?"
PRICE = re.compile(
    r"(?:\b(?:до|max)\s+" + MONEY + r"\b|(?<![\w.,])" + MONEY + r"\s*(?:gacha|dan arzon|гача)\b)",
    re.I,
)


def parse(text):
    limits = []

    def replace(m):
        a, b, c, d = m.groups()
        unit = (b or d or "").casefold()
        multiplier = 1_000_000 if unit in {"mln", "million", "млн"} else 1000 if unit else 1
        limits.append(int(float((a or c).replace(",", ".")) * multiplier))
        return " "

    query = PRICE.sub(replace, text)
    return " ".join(query.split()), min(limits, default=None)


def products():
    path = ASSETS / "uzum.zip"
    if hashlib.sha256(path.read_bytes()).hexdigest() != SNAPSHOT:
        raise ValueError("Check catalog snapshot")
    with zipfile.ZipFile(path) as z:
        rows = csv.DictReader(io.TextIOWrapper(z.open("products.csv"), encoding="utf8"))
        return [
            dict(id=r["product_id"], title=r["title"], price=int(r["price_current"]))
            for r in rows
            if r["is_adult"] == "0" and r["title"].strip() and int(r["price_current"]) > 0
        ]


class Search:
    def __init__(self):
        self.items = products()
        self.prices = np.array([r["price"] for r in self.items])
        self.titles = [clean(r["title"]) for r in self.items]
        self.word = TfidfVectorizer(dtype=np.float32)
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), dtype=np.float32)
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

    def rank(self, text, mode="rerank", limit=10):
        start = time.perf_counter()
        q, cap = parse(text)
        if not clean(q):
            raise ValueError("Mahsulot nomini yozing")
        mask = np.flatnonzero(self.prices <= cap) if cap is not None else np.arange(len(self.items))
        query = clean(q)
        if mode not in ("keyword", "semantic"):
            query = expand(q)
            tokens = []
            for t in query.split():
                if len(t) > 5 and t not in self.word.vocabulary_:
                    match = process.extractOne(t, self.vocab, scorer=fuzz.ratio, score_cutoff=87)
                    if match:
                        t = match[0]
                tokens.append(t)
            query = " ".join(tokens)
        if mode == "keyword":
            score = (self.words @ self.word.transform([query]).T).toarray().ravel()
        else:
            dense = self.vectors @ self.encoder.encode([q], query=True)[0]
            if mode == "semantic":
                score = dense
            else:
                char = (self.chars @ self.char.transform([query]).T).toarray().ravel()
                score = 0.55 * np.clip((dense - 0.68) / 0.3, 0, 1) + 0.45 * char
                if mode == "rerank":
                    pool = mask[np.argsort(-score[mask], kind="stable")[:70]]
                    terms = [t for t in query.split() if len(t) > 1 and t not in ("uchun", "va")]
                    for i in pool:
                        coverage = sum(
                            any(w.startswith(t) for w in self.titles[i].split()) for t in terms
                        ) / max(1, len(terms))
                        score[i] += 0.46 * coverage + 0.11 * (query in self.titles[i])
        order = mask[np.argsort(-score[mask], kind="stable")]
        return dict(
            query=q,
            normalized=query,
            cap=cap,
            mode=mode,
            ms=round((time.perf_counter() - start) * 1000, 2),
            results=[
                dict(**self.items[i], score=round(float(score[i]), 4))
                for i in order[:limit]
                if score[i] > 0
            ],
        )


if __name__ == "__main__":
    engine = Search()
    print(len(engine.items), engine.rank("300 minggacha simsiz quloqchin", limit=3))
