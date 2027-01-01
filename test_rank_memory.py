"""Asset-free regression for the real rank method; not a retrieval benchmark."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from memory_limits import title_memory

def build(source, fixtures=None):
    tree=ast.parse(source)
    # Avoid catalog/model I/O; exercise Search.rank itself with frozen fixtures.
    tree.body=[n for n in tree.body if not (
        isinstance(n,ast.ImportFrom) and n.module in ("e5","rapidfuzz")
        or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="RETAIL" for t in n.targets))]
    ns={"__name__":"rank_fixture", "__file__":str(Path("search.py").resolve()),
        "RETAIL":{"usd_uzs":12000,"rate_date":"fixture"},
        "process":SimpleNamespace(extractOne=lambda *a,**k: None),
        "fuzz":SimpleNamespace(ratio=None)}
    exec(compile(tree,"search.py","exec"),ns)
    engine=ns["Search"].__new__(ns["Search"])
    if fixtures is None:
        fixtures = [
        ("fit","MacBook Air 16GB/512GB",8000000),
        ("smallram","MacBook Air 8GB/512GB",6000000),
        ("smalldisk","MacBook Air 16GB/256GB",6000000),
        ("overbudget","MacBook Air 32GB/1TB",13000000),
        ("unknown","MacBook Air 512GB",4000000),
        ("case","MacBook Air case 16GB/512GB",100000),
        ]
    engine.items=[{"id":i,"title":t,"price":p} for i,t,p in fixtures]
    engine.prices=np.array([i["price"] for i in engine.items])
    engine.titles=[ns["clean"](i["title"]) for i in engine.items]
    engine.tokens=[set(t.split()) for t in engine.titles]
    engine.postings={}
    for i,words in enumerate(engine.tokens):
        for token in words: engine.postings.setdefault(token,[]).append(i)
    engine.terms=sorted(engine.postings)
    engine.word=TfidfVectorizer()
    engine.char=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5))
    engine.words=engine.word.fit_transform(engine.titles)
    engine.chars=engine.char.fit_transform(engine.titles)
    engine.vocab=sorted(engine.word.vocabulary_)
    engine.vectors=np.full((len(engine.items),1),.9)
    engine.encoder=SimpleNamespace(encode=lambda *a,**kw:np.ones((1,1)))
    return engine

QUERIES=["MacBook Air 16/512 1000 USD","MacBook Air 16GB RAM 512GB SSD 1000 USD",
         "макбук air ОЗУ 16 ГБ SSD 512 ГБ до 1000 долларов",
         "mackbook air 16GB/512GB 1000 dollargacha"]

class ConstraintTests(unittest.TestCase):
    def test_evidence(self):
        self.assertEqual(title_memory("MacBook Air 16GB/1TB"),(16,1024))
        self.assertEqual(title_memory("RAM 16GB SSD 512GB"),(16,512))
        self.assertEqual(title_memory("MacBook Air 512GB"),(None,512))
        self.assertEqual(title_memory("GPU VRAM 16GB"),(None,None))
    def test_real_rank(self):
        eng=build(Path("search.py").read_text())
        for q in QUERIES:
            for mode in ("keyword","semantic","hybrid","rerank"):
                with self.subTest(query=q,mode=mode):
                    result=eng.rank(q,mode)
                    self.assertEqual([x["id"] for x in result["results"]],["fit"])
                    self.assertEqual((result["ram_min_gb"],result["storage_min_gb"],result["cap"]),(16,512,12000000))

class CyrillicKeywordFallbackTests(unittest.TestCase):
    def setUp(self):
        self.engine = build(Path("search.py").read_text())
        # Keyword fallback must not need the neural encoder.
        self.engine.encoder.encode = lambda *args, **kwargs: self.fail("keyword invoked E5")

    def test_cyrillic_brand_budget_and_memory_match_latin(self):
        for cyrillic, latin, cap, ram, disk, ids in [
            ("макбук 1000 доллардан ошмасин", "macbook 1000 dollardan oshmasin",
             12000000, None, None, {"fit", "smallram", "smalldisk", "unknown"}),
            ("макбук 7 миллион сўмдан қиммат бўлмасин", "macbook 7 mln so‘mdan qimmat bo‘lmasin",
             7000000, None, None, {"smallram", "smalldisk", "unknown"}),
            ("макбук 16/512 1000 доллардан ошмасин", "macbook 16/512 1000 dollardan oshmasin",
             12000000, 16, 512, {"fit"}),
            ("макбук 16/512 1 доллардан ошмасин", "macbook 16/512 1 dollardan oshmasin",
             12000, 16, 512, set()),
        ]:
            with self.subTest(cyrillic=cyrillic):
                result = self.engine.rank(cyrillic, "keyword", 50)
                control = self.engine.rank(latin, "keyword", 50)
                self.assertEqual(result["results"], control["results"])
                self.assertEqual({x["id"] for x in result["results"]}, ids)
                self.assertEqual((result["cap"], result["ram_min_gb"], result["storage_min_gb"]),
                                 (cap, ram, disk))
                self.assertTrue(all(x["price"] <= cap for x in result["results"]))

    def test_preserve_native_literal_matches_and_only_fallback_within_budget(self):
        engine = build(Path("search.py").read_text(), [
            ("native", "Беспроводные наушники", 300000),
            ("latin", "simsiz quloqchin", 100000),
            ("unrelated", "USB kabel", 10000),
        ])
        engine.encoder.encode = lambda *args, **kwargs: self.fail("keyword invoked E5")
        literal = engine.rank("беспроводные наушники", "keyword")
        self.assertEqual(literal["normalized"], "беспроводные наушники")
        self.assertEqual([x["id"] for x in literal["results"]], ["native"])
        fallback = engine.rank("беспроводные наушники 200 minggacha", "keyword")
        self.assertEqual(fallback["normalized"], "simsiz quloqchin")
        self.assertEqual(fallback["cap"], 200000)
        self.assertEqual([x["id"] for x in fallback["results"]], ["latin"])
        self.assertEqual(engine.rank("беспроводные наушники 1 gacha", "keyword")["results"], [])
        self.assertEqual(engine.rank("жжжжфффф", "keyword")["results"], [])


class ExplicitIntentTests(unittest.TestCase):
    def setUp(self):
        self.engine = build(Path("search.py").read_text(), [
            ("a34", "Samsung Galaxy A34 Smartfon", 4_000_000),
            ("a33", "Samsung Galaxy A33 Smartfon", 3_000_000),
            ("a34s", "Samsung Galaxy A34s Smartfon", 3_200_000),
            ("a34_case", "Samsung Galaxy A34 Chexol", 100_000),
            ("a33_case", "Samsung Galaxy A33 Chexol", 100_000),
            ("a34_mixed", "Samsung Galaxy А34 Smartfon", 4_200_000),
            ("a34_over", "Samsung Galaxy A34 Smartfon", 7_000_000),
            ("iphone12", "iPhone 12 Smartfon", 4_000_000),
            ("iphone_case", "iPhone 12 g'ilof", 100_000),
            ("iphone_cable", "iPhone 12 kabel", 120_000),
            ("iphone13", "iPhone 13 Smartfon", 3_800_000),
            ("tv", "Samsung televizor A34", 3_000_000),
        ])
        self.engine.encoder.encode = lambda *a, **kw: self.fail("keyword invoked E5")

    def ids(self, q):
        r = self.engine.rank(q, "keyword", 50)
        self.assertTrue(all(x["price"] <= r["cap"] for x in r["results"]))
        return {x["id"] for x in r["results"]}

    def test_explicit_galaxy_model_is_exact_and_cap_applies(self):
        for q in ("Galaxy A34 telefon 6 mln so‘mgacha",
                  "Samsung Galaxy А34 telefon 6 млн сўмгача"):
            with self.subTest(q=q):
                self.assertEqual(self.ids(q), {"a34", "a34_mixed"})

    def test_explicit_negative_cover_does_not_return_accessories(self):
        for q in ("iPhone 12 telefon g‘ilof emas 5 mln so‘mgacha",
                  "айфон 12 чехол эмас 5 млн сўмгача",
                  "iPhone 12 telefon ğilof emas 5 mln so‘mgacha"):
            with self.subTest(q=q):
                self.assertEqual(self.ids(q), {"iphone12"})

    def test_affirmative_and_ambiguous_accessories_preserved(self):
        self.assertIn("iphone_case", self.ids("iPhone 12 g‘ilof 300 ming so‘mgacha"))
        self.assertIn("a34_case", self.ids("Samsung Galaxy A34 g‘ilof 300 ming so‘mgacha"))
        self.assertNotIn("a33_case", self.ids("Samsung Galaxy A34 g‘ilof 300 ming so‘mgacha"))
        self.assertIn("iphone_cable", self.ids("iPhone 12 g‘ilof emas kabel 300 ming so‘mgacha"))

    def test_non_galaxy_model_and_cap_unchanged(self):
        self.assertIn("tv", self.ids("Samsung televizor A34 6 mln so‘mgacha"))
        self.assertEqual(self.ids("Galaxy A34 1 so‘mgacha"), set())

class WirelessHeadphoneIntentTests(unittest.TestCase):
    def test_explicit_title_evidence_all_modes(self):
        rows = [("wireless","Simsiz quloqchinlar",90000),("dual","Remax simsiz quloqchini simli va simsiz ulanish",150000),("family","REDMI Buds 8 Active quloqchinlari",190000),("headset","YESIDO simsiz Bluetooth garniturasi",100000),("bundle","Pods simsiz minigarnitura gilof bilan",110000),("wired","Simli quloqchin",16000),("unknown","Quloqchin USB 3.5 mm",20000),("mouse","Simsiz sichqoncha",30000),("case","Silikonli gilof quloqchinlar uchun AirPods Pro",40000),("family_case","AirPods Pro uchun gilof",40000),("adapter","Anker adapter for Bluetooth headphones",40000),("expensive","simsiz quloqchin",500000)]
        engine = build(Path("search.py").read_text(), rows)
        allowed = {"wireless","dual","family","headset","bundle"}
        for q in ("simsiz quloqchin 300 minggacha","simsiz quloqchinlar 300 minggacha","симсиз қулоқчин 300 минггача","до 300000 беспроводные наушники","simsiz quloqçin 300 ming sömgacha"):
            for mode in ("keyword","semantic","hybrid","rerank"):
                result = engine.rank(q, mode, 50)
                ids = {p["id"] for p in result["results"]}
                self.assertTrue(ids)
                self.assertLessEqual(ids, allowed)
                self.assertTrue(all(p["price"] <= result["cap"] == 300000 for p in result["results"]))
                if mode != "keyword": self.assertEqual(ids, allowed)
        for q in ("quloqchin 300 minggacha","simli quloqchin 300 minggacha","simli va simsiz quloqchin 300 minggacha","simsiz quloqchin gilof 300 minggacha"):
            self.assertIn("wired", {p["id"] for p in engine.rank(q,"semantic",50)["results"]})
        self.assertEqual(engine.rank("simsiz quloqchin 1 so‘mgacha","keyword",50)["results"], [])


if __name__=="__main__": unittest.main()
