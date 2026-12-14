import csv
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluation.main import Evaluator, check_quote, check_decision
from evidence import EvidenceStore, DATA
from execution import PlannedAgent
from planning import parse, groups, requests, MODEL
from scored import replay_plans, token_report, verify_csv


class ScoredTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)
        cls.agent = PlannedAgent(cls.store)
        cls.evaluator = Evaluator(cls.store)

    def execute(self, key="case_161", letters=""):
        events = []
        result = self.agent.run(key, letters=letters, batch=0, trace=events.append)
        return result["row"], events

    def test_recovery_is_visible(self):
        row, events = self.execute()
        recovered = [e["step"] for e in events if e["reason"].startswith("Recovery")]
        self.assertEqual(recovered, ["recorded_comparison", "experiment"])
        self.assertEqual(self.evaluator.evaluate("case_161", row, events)["verdict"], "PASS")
        other, events = self.execute(letters="AD")
        self.assertEqual(row, other)
        self.assertFalse(any(e["reason"].startswith("Recovery") for e in events))

    def test_reject_tampering(self):
        for field, change in [
                ("unallocated_budget_usd", lambda v: v+1),
                ("rationale", lambda v: "The treatment is cheaper overall."),
                ("evidence_refs_json", lambda v: []),
                ("comparisons_json", lambda v: v[1:]),
                ("decision_metrics_json", lambda v: [])]:
            with self.subTest(field=field):
                row, trace = self.execute()
                row = deepcopy(row)
                row[field] = change(row[field])
                self.assertEqual(self.evaluator.evaluate("case_161", row, trace)["verdict"], "FAIL")

    def test_trace_is_checked(self):
        row, trace = self.execute()
        next(e for e in trace if e["step"] == "performance")["output"][0]["spend_usd"] += 1
        self.assertEqual(self.evaluator.evaluate("case_161", row, trace)["verdict"], "FAIL")
        row, trace = self.execute()
        trace[0]["output"]["as_of"] = "2099-01-01"
        self.assertEqual(self.evaluator.evaluate("case_161", row, trace)["verdict"], "FAIL")

    def test_partial_creative_trace(self):
        row, trace = self.execute("case_37", "C")
        creative = [e for e in trace if e["step"] == "creative_details"]
        self.assertGreaterEqual(len(creative), 2)
        for altered in ([e for e in trace if e is not creative[0]], trace + creative[:1]):
            result = self.evaluator.evaluate("case_37", row, altered)
            self.assertEqual(result["verdict"], "FAIL")
            self.assertIn("Incomplete or duplicate creative inspections", result["reasons"])

    def verify_mutation(self, key, change, expected):
        # Exercise the independent checks alone, without equality against the reference row.
        state = self.evaluator.replay.run(key)
        row = deepcopy(state["row"])
        errors = []
        check_decision(state["evidence"], row, errors, self.evaluator.index)
        self.assertEqual(errors, [])
        change(row)
        check_decision(state["evidence"], row, errors, self.evaluator.index)
        self.assertIn(expected, errors)

    def test_client_limit_and_duplicate(self):
        self.verify_mutation("case_161", lambda r: r["decision_metrics_json"][0]["secondary"].update(limit=99),
                             "Secondary constraint differs from client instruction")
        self.verify_mutation("case_161", lambda r: r["allocations_json"].append(r["allocations_json"][0]),
                             "Duplicate allocation")

    def test_comparison_assignment_and_claim(self):
        def swap(row):
            arms = row["comparisons_json"][0]["arm_metrics"]
            a, b = sorted(arms)
            arms[a], arms[b] = arms[b], arms[a]
        self.verify_mutation("case_161", swap, "Comparison arm differs from assignment records")
        self.verify_mutation("case_161", lambda r: r["comparisons_json"][0].update(
            finding="Treatment minus control was +999 qualifying outcomes."),
            "Unsupported comparison outcome difference")

    def test_market_and_combined_limits(self):
        def change(row):
            for m in row["decision_metrics_json"]:
                m["market_projection"].update(uninstalls=11, installs=100)
                m["secondary"].update(numerator=11, denominator=100, value=11)
        self.verify_mutation("case_442", change, "Combined uninstall limit exceeded")

    def test_false_asset_description(self):
        self.verify_mutation("case_513", lambda r: r["creative_recommendations_json"][0].update(
            reference="Two green cups"), "Creative claim differs from cited asset")

    def test_reviewed_media_inventory(self):
        index = self.evaluator.index
        files = {p.relative_to(index.root).as_posix() for p in (index.root / "media").rglob("*")
                 if p.suffix.lower() in {".jpg", ".mp4"}}
        self.assertEqual(files, set(index.catalog))
        for path in files:
            observations = index.observations(path)
            self.assertTrue(observations, path)
            for fact in observations:
                self.assertTrue(fact["detail"].strip())
                if path.endswith(".mp4"):
                    self.assertGreaterEqual(fact["at_ms"], 0)
                else:
                    self.assertIsNone(fact["at_ms"])

    def test_cost_and_timing(self):
        errors = []
        check_quote(dict(estimated_cost_usd=60, available_for_test_usd=50, fits_budget=True,
                         start_date="2026-12-01", result_date="2026-12-02", required_per_arm=50,
                         daily_per_arm=20, review_days=2, feasible=True), 50, errors)
        self.assertEqual(len(errors), 2)

    def test_malformed_plan(self):
        for invalid in ('{}', '{"x":"AA"}', '{"x":"A","x":"B"}', '{"x":"run"}', '{"x":null}'):
            with self.assertRaises(ValueError):
                parse(invalid, {"x":"question"})
        with self.assertRaises(ValueError):
            replay_plans(requests(), [])
        self.assertEqual(sum(map(len, groups(requests()))), 500)

    def test_reports(self):
        call = dict(model=MODEL, provider="groq", status="ok",
                    tokens=dict(input_tokens=10, output_tokens=5, total_tokens=15))
        self.assertIn("7.50", token_report([call], 2, "test"))
        with self.assertRaises(ValueError):
            token_report([dict(call, tokens=None)], 2, "test")
        with TemporaryDirectory() as path:
            output = Path(path)/"output.csv"
            output.write_text("wrong,header\n", encoding="utf8")
            with self.assertRaises(ValueError):
                verify_csv(output, {})

    def test_worked_cases_end_to_end(self):
        with (DATA/"sample_output.csv").open(encoding="utf-8-sig", newline="") as f:
            for sample in csv.DictReader(f):
                key = sample["case_id"]
                with self.subTest(case_id=key):
                    row, events = self.execute(key)
                    self.assertCountEqual(row["allocations_json"], json.loads(sample["allocations_json"]))
                    self.assertEqual(row["unallocated_budget_usd"], float(sample["unallocated_budget_usd"]))
                    self.assertNotEqual(self.evaluator.evaluate(key, row, events)["verdict"], "FAIL")
