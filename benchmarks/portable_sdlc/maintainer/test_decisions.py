import json
import unittest
from graphlib import CycleError
from pathlib import Path
from decisions import classify, evaluate, next_wave, select_model


class DecisionsTest(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((Path(__file__).resolve().parents[1] / "pilot/decisions.json").read_text())
        self.tasks = self.case["tickets"]
        self.policy, self.task = self.case["policy"], self.case["task"]

    def test_example(self):
        self.assertEqual(evaluate(self.case), {"intents": ["fix", "verify"], "model": {
            "state": "proposed", "model": "client-build", "reserve_microcredits": 4000},
            "ready": ["service", "screen"]})

    def test_unknown_intent(self):
        self.assertEqual(classify("something about a warehouse"), ["clarify"])

    def test_host_selection(self):
        self.assertEqual(select_model({"mode": "host"}, self.task)["state"], "host-selected")

    def test_budget_and_boundaries(self):
        for key, value in (("region", "elsewhere"), ("classification", "restricted"),
                           ("tier", "unknown"), ("input_tokens", 70000)):
            with self.subTest(key=key):
                self.assertEqual(select_model(self.policy, self.task | {key: value})["state"], "blocked")
        self.policy["remaining_microcredits"] = 3999
        self.assertEqual(select_model(self.policy, self.task)["state"], "blocked")

    def test_shared_resource(self):
        self.assertEqual(next_wave(self.tasks, ["contract"], 4), ["service", "screen"])

    def test_nested_paths(self):
        self.tasks[2]["writes"] = ["src/api/ui"]
        self.assertEqual(next_wave(self.tasks, ["contract"], 4), ["service"])

    def test_stages(self):
        self.assertEqual(next_wave(self.tasks, [], 4), ["contract"])
        self.assertEqual(next_wave(self.tasks, ["contract","service","screen","ledger"], 1), ["e2e"])

    def test_invalid_graph(self):
        self.tasks[0]["needs"] = ["e2e"]
        with self.assertRaises(CycleError):
            next_wave(self.tasks, [], 1)
        self.tasks[0]["needs"] = ["unknown"]
        with self.assertRaises(ValueError):
            next_wave(self.tasks, [], 1)

    def test_invalid_checkpoint(self):
        with self.assertRaises(ValueError):
            next_wave(self.tasks, ["screen"], 1)

    def test_unsafe_path(self):
        self.tasks[0]["writes"] = ["../another-project"]
        with self.assertRaises(ValueError):
            next_wave(self.tasks, [], 1)
