"""Native Uzbek upper-budget wording; real rank logic, authored fictional offers."""
import json
from pathlib import Path
import unittest
from price_language import normalize_budget_ceilings, UNSUPPORTED_PRICE_BOUNDS
from test_rank_memory import build

ROOT = Path(__file__).resolve().parent
FIXTURE = json.loads((ROOT / "price_language_cases.json").read_text())
BOUNDS = json.loads((ROOT / "price_bounds_cases.json").read_text())
MODES = ("keyword", "semantic", "hybrid", "rerank")


class BudgetLanguageTests(unittest.TestCase):
    def setUp(self):
        self.engine = build((ROOT / "search.py").read_text())

    def test_shared_language_cases(self):
        budget = self.engine.rank.__globals__["budget"]
        for q, normalized, clean, cap, usd in FIXTURE["cases"]:
            with self.subTest(q=q):
                self.assertEqual(normalize_budget_ceilings(q), normalized)
                if q in BOUNDS["unsupported"]:
                    with self.assertRaisesRegex(ValueError, "Minimal narx"):
                        budget(q)
                else:
                    self.assertEqual(budget(q), (clean, cap, usd))

    def test_brand_budget_and_memory_filters(self):
        for q, ram, disk, ids in [
            ("MacBook Air 1000 dollardan oshmasin", None, None, {"fit","smallram","smalldisk","unknown"}),
            ("MacBook Air 8 mln so‘mdan qimmat bo‘lmasin", None, None, {"fit","smallram","smalldisk","unknown"}),
            ("макбук air 1000 доллардан ошмасин", None, None, {"fit","smallram","smalldisk","unknown"}),
            ("MacBook Air 16/512 1000 dollardan oshmasin", 16, 512, {"fit"}),
            ("MacBook Air 16GB RAM 1TB SSD 1000 dollardan oshmasin", 16, 1024, set()),
        ]:
            for mode in MODES:
                with self.subTest(q=q,mode=mode):
                    result=self.engine.rank(q,mode)
                    self.assertEqual(set(p["id"] for p in result["results"]),ids)
                    self.assertEqual((result["ram_min_gb"],result["storage_min_gb"]),(ram,disk))
                    self.assertTrue(all(p["price"]<=result["cap"] for p in result["results"]))

    def test_unbranded_no_price_violation(self):
        rows=[("a","noutbuk 8GB/256GB",700000),("b","noutbuk 8GB/512GB",800000),
              ("c","noutbuk 16GB/512GB",900000),("d","noutbuk 32GB/1TB",1500000)]
        engine=build((ROOT / "search.py").read_text(),rows)
        for mode in MODES:
            result=engine.rank("noutbuk 800 mingdan ortiq bo'lmasin",mode)
            self.assertEqual(result["cap"],800000)
            self.assertEqual({p["id"] for p in result["results"]}, {"a","b"})


    def test_revised_latin_hard_boundary_and_exact_product_aliases(self):
        rows=[("low","simsiz quloqchin",150000),("boundary","simsiz quloqchin",200000),
              ("high","simsiz quloqchin",250000)]
        engine=build((ROOT / "search.py").read_text(),rows)
        clean=engine.rank.__globals__["clean"]
        self.assertEqual(clean("QUloqçin Planşet Ğilof Çangyutgiç"), "quloqchin planshet gilof changyutgich")
        self.assertEqual(clean("quloqc\u0327in plans\u0327et g\u0306ilof"), "quloqchin planshet gilof")
        self.assertEqual(clean("Şahin Çelik Bösch Güler"), "şahin çelik bösch güler")
        control=engine.rank("simsiz quloqchin 200 ming so‘mgacha", "keyword")
        for q, _, raw, cap, _ in FIXTURE["cases"]:
            if not (raw.startswith(("simsiz", "симсиз")) and cap == 200000):
                continue
            for mode in MODES:
                with self.subTest(q=q, mode=mode):
                    result=engine.rank(q,mode)
                    self.assertEqual(result["cap"], 200000)
                    self.assertEqual(result["query"], raw)
                    self.assertEqual({p["id"] for p in result["results"]}, {"low","boundary"})
                    self.assertTrue(all(p["price"]<=200000 for p in result["results"]))
                    if mode == "keyword":
                        self.assertEqual(result["normalized"], "simsiz quloqchin")
                        self.assertEqual(result["results"], control["results"])
        empty=engine.rank("simsiz quloqçin 1 sömgaça","keyword")
        self.assertEqual(empty["cap"],1)
        self.assertEqual(empty["results"],[])

    def test_explicit_minimum_or_range_rejected_before_rank(self):
        engine = build((ROOT / "search.py").read_text(), [
            ("low", "noutbuk", 5_999_999),
            ("equal", "noutbuk", 6_000_000),
            ("high", "noutbuk", 6_000_001),
        ])
        # All modes must fail before inference, not just filter the wrong end.
        engine.encoder.encode = lambda *a, **k: self.fail("unsupported bound invoked encoder")
        budget = engine.rank.__globals__["budget"]
        for q in BOUNDS["unsupported"]:
            with self.subTest(query=q):
                with self.assertRaises(ValueError) as error:
                    budget(q)
                self.assertEqual(str(error.exception), UNSUPPORTED_PRICE_BOUNDS)
                for mode in MODES:
                    with self.assertRaisesRegex(ValueError, "Minimal narx"):
                        engine.rank(q, mode)
        for q in ["noutbuk 500 USD", "ноутбук до 500 USD", "noutbuk 500 dollargacha",
                  "noutbuk 500 dollardan qimmat bo‘lmasin"]:
            with self.subTest(query=q):
                result = engine.rank(q, "keyword")
                self.assertEqual(result["cap"], 6_000_000)
                self.assertEqual({p["id"] for p in result["results"]}, {"low","equal"})


    def test_monthly_payment_before_any_rank_mode(self):
        from price_language import UNSUPPORTED_MONTHLY_PAYMENT
        engine = build((ROOT / "search.py").read_text(), [
            ("low", "noutbuk", 450000),
            ("middle", "noutbuk", 8000000),
            ("high", "noutbuk", 11000000),
        ])
        engine.encoder.encode = lambda *a, **k: self.fail("monthly query invoked encoder")
        for query in ["noutbuk oyiga 500 ming so‘mgacha","noutbuk 500 ming so‘m/oy","ноутбук до 500 000 сум в месяц","noutbuk 10 mln so‘mgacha, oyiga 500 ming so‘m","ноутбук ойига 500 минг сўм","noutbuk 500 ming so‘m oyiga","noutbuk oyiga 100 dollardan oshmasin","ноутбук в месяц до 500 000 сум","noutbuk $100/oy","noutbuk 500 minggacha / oy","noutbuk 500 ming so‘m / ой","noutbuk 16 GB RAM oyiga 500 ming so‘m","noutbuk oyiga 500 ming"]:
            for mode in MODES:
                with self.assertRaisesRegex(ValueError, UNSUPPORTED_MONTHLY_PAYMENT):
                    engine.rank(query, mode)
        result = engine.rank("noutbuk 10 mln so‘mgacha", "keyword")
        self.assertEqual({p["id"] for p in result["results"]}, {"low", "middle"})
        result = engine.rank("noutbuk 500 ming so‘mgacha", "keyword")
        self.assertEqual({p["id"] for p in result["results"]}, {"low"})
