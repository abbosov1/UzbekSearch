"""Native Uzbek upper-budget wording; real rank logic, authored fictional offers."""
import json
from pathlib import Path
import unittest
from price_language import normalize_budget_ceilings
from test_rank_memory import build

ROOT = Path(__file__).resolve().parent
FIXTURE = json.loads((ROOT / "price_language_cases.json").read_text())
MODES = ("keyword", "semantic", "hybrid", "rerank")


class BudgetLanguageTests(unittest.TestCase):
    def setUp(self):
        self.engine = build((ROOT / "search.py").read_text())

    def test_shared_language_cases(self):
        budget = self.engine.rank.__globals__["budget"]
        for q, normalized, clean, cap, usd in FIXTURE["cases"]:
            with self.subTest(q=q):
                self.assertEqual(normalize_budget_ceilings(q), normalized)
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
