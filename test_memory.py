import json
from pathlib import Path
import unittest

from memory_limits import memory_limits


class QueryTests(unittest.TestCase):
    def test_limits(self):
        for q, text, ram, disk in json.loads(Path(__file__).with_name("memory_cases.json").read_text()):
            with self.subTest(q=q):
                self.assertEqual(memory_limits(q), (text, ram, disk))
