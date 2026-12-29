"""Actual local route error mapping without full catalog initialization."""
import ast
import unittest
from typing import Literal
from fastapi import HTTPException, Query
from price_language import UNSUPPORTED_PRICE_BOUNDS
from test_budget_language import ROOT, BOUNDS
from test_rank_memory import build

class PriceBoundsApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = build((ROOT / "search.py").read_text())

    def test_local_api_maps_price_bound_error_to_422(self):
        # Execute the actual route function without initializing the full
        # global catalog/model. This confirms the existing route error mapping.
        tree = ast.parse((ROOT / "app.py").read_text())
        route = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name=="search")
        route.decorator_list = []
        tree.body = [route]
        ns = {"engine": self.engine, "HTTPException": HTTPException, "Query": Query, "Literal": Literal}
        exec(compile(tree, "app.py", "exec"), ns)
        for q in BOUNDS["unsupported"]:
            with self.assertRaises(HTTPException) as error:
                ns["search"](q, "keyword", 6)
            self.assertEqual(error.exception.status_code, 422)
            self.assertEqual(error.exception.detail, UNSUPPORTED_PRICE_BOUNDS)
