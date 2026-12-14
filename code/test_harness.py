from collections import Counter
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evidence import DATA, EvidenceStore
from harness import CampaignHarness, validate
from main import run_preview


class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)
        cls.agent = CampaignHarness(cls.store)

    def test_routes_and_isolation(self):
        for key, branches in [("case_161", ["completed"]), ("case_68", ["reference"]),
                              ("case_38", []), ("case_01", ["completed"])]:
            events = []
            state = self.agent.run(key, trace=events.append)
            self.assertEqual([e["step"] for e in events],
                             ["retrieve", "inspect", "allocate", *branches, "design", "assemble", "validate"])
            self.assertTrue(all(e["case_id"] == key and e["reason"] for e in events))
            self.assertEqual("benchmark" in state, "reference" in branches)
            self.assertTrue(state["verified"])
        self.assertNotIn("secondary-report_05", json.dumps(events))

    def test_reference_compatibility(self):
        self.assertTrue(self.agent.run("case_46")["benchmark"]["comparable"])
        for key in ["case_68", "case_99", "case_190"]:
            self.assertFalse(self.agent.run(key)["benchmark"]["comparable"])

    def test_conditional_experiment(self):
        self.assertIn("ad_46", self.agent.run("case_55")["proposal"]["arms"][0])
        pending = self.agent.run("case_83")
        self.assertFalse(pending["proposal"])
        self.assertIn("Wait", pending["design_note"])
        for case in ("case_412", "case_457"):
            result = self.agent.run(case)
            self.assertIn("No reassignment", result["design_note"])
            self.assertFalse(result["proposal"])

    def test_reject_corruption(self):
        state = self.agent.run("case_01")
        row = state["row"]
        row["unallocated_budget_usd"] += 1
        with self.assertRaisesRegex(ValueError, "Budget"):
            validate(state)
        row["unallocated_budget_usd"] -= 2
        next(a for a in row["allocations_json"] if a["ad_variant_id"] == "ad_12")["allocation_usd"] += 1
        with self.assertRaisesRegex(ValueError, "Ad limit"):
            validate(state)
        state = self.agent.run("case_636")
        state["row"]["comparisons_json"][-1]["available_for_test_usd"] = 0
        with self.assertRaisesRegex(ValueError, "Test funds"):
            validate(state)

    def test_worked_bookings(self):
        def amounts(items):
            return sorted((a["ad_variant_id"], a["scope"]["scope_id"], a["allocation_usd"]) for a in items)
        with (DATA / "sample_output.csv").open(encoding="utf8", newline="") as f:
            for sample in csv.DictReader(f):
                row = self.agent.run(sample["case_id"])["row"]
                self.assertEqual(amounts(row["allocations_json"]), amounts(json.loads(sample["allocations_json"])))
                self.assertEqual(row["unallocated_budget_usd"], float(sample["unallocated_budget_usd"]))

    def test_preview_and_trace(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            keys = ["case_293", "case_442", "case_638", "case_01"]
            run_preview(self.agent, keys, path)
            with (path / "preview.csv").open(encoding="utf8", newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual([row["case_id"] for row in rows], keys)
            self.assertEqual(json.loads(rows[0]["decision_metrics_json"])[0]["secondary"]["aggregation"], "rollout")
            self.assertEqual(json.loads(rows[1]["decision_metrics_json"])[0]["secondary"]["limit"], 12)
            events = [json.loads(line) for line in (path / "trace.jsonl").read_text("utf8").splitlines()]
            self.assertEqual(Counter(e["case_id"] for e in events if e["step"] == "validate"), Counter(keys))
