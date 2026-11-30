import json
import unittest
from pathlib import Path
from context_lookup import lookup


class ContextTest(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((Path(__file__).resolve().parents[1] / "pilot/context.json").read_text())
        self.graph, self.query = self.case["graph"], self.case["query"]

    def test_alias_to_browser(self):
        result = lookup(self.graph, **self.query)
        self.assertEqual(result["state"], "found")
        self.assertEqual([r["id"] for r in result["facts"]], ["D","BR-17","API-4","DB-2","UI-3","TEST-9"])

    def test_missing_scope(self):
        for override in [{"tenant":"other"},{"revision":"old"},{"allowed_sources":[]}]:
            self.assertEqual(lookup(self.graph, **(self.query | override))["state"], "no evidence")

    def test_unverified_link(self):
        self.graph["links"][0]["status"] = "inferred"
        self.assertEqual(len(lookup(self.graph, **self.query)["facts"]), 1)

    def test_conflict(self):
        self.graph["facts"][1]["aliases"].append("shipment")
        self.assertEqual(lookup(self.graph, **self.query)["state"], "clarify")

    def test_budget(self):
        result = lookup(self.graph, **(self.query | {"byte_limit":10}))
        self.assertEqual(result, {"state":"partial","facts":[]})
