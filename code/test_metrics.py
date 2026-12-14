import csv
from copy import deepcopy
import json
import unittest

from evidence import DATA, EvidenceStore
from metrics import calculate, calculate_metrics, secondary_metric


class MetricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)

    def test_worked_metrics(self):
        checked = 0
        with (DATA / "sample_output.csv").open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                actual = calculate_metrics(self.store.retrieve(row["case_id"]))
                for expected in json.loads(row["decision_metrics_json"]):
                    match, = [m for m in actual if m["scope"] == expected["scope"]
                              and m["ad_variant_id"] == expected["ad_variant_id"]]
                    for field in ("primary", "secondary"):
                        for key, value in expected[field].items():
                            self.assertEqual(match[field][key], value, (row["case_id"], key))
                    checked += 1
        self.assertEqual(checked, 270)

    def test_complete_dataset(self):
        total = 0
        for key in self.store.requests:
            results = calculate_metrics(self.store.retrieve(key, peers=True))
            json.dumps(results, allow_nan=False)
            for result in results:
                if result["secondary"]["status"] != "confirmed":
                    self.assertIsNone(result["secondary"]["meets_limit"])
                total += 1
        self.assertEqual(total, 2110)

    def test_signed_reconciliation(self):
        m = calculate_metrics(self.store.retrieve("case_323"))[0]
        self.assertEqual(m["qualifying_outcomes"], 13)
        self.assertIn("outcome-report_2200", m["report_ids"])

    def test_signed_finance(self):
        m = calculate_metrics(self.store.retrieve("case_36"))[0]
        self.assertEqual(m["primary"]["value"], 4819.36)
        m = calculate_metrics(self.store.retrieve("case_59"))[0]
        self.assertEqual(m["finance_source_id"], "ad-limit_739")
        self.assertEqual(m["projected_outcomes"], 28)
        self.assertEqual(m["primary"]["status"], "projected")
        self.assertEqual(m["primary"]["value"], 26)

    def test_rounding_and_limit_direction(self):
        req = self.store.requests["case_01"].copy()
        m = secondary_metric(req, 10001, 100000, "confirmed")
        self.assertEqual(m["value"], 10)
        self.assertFalse(m["meets_limit"])
        req["secondary_operator"] = ">="
        self.assertTrue(secondary_metric(req, 1, 10, "confirmed")["meets_limit"])
        self.assertFalse(secondary_metric(req, 0, 10, "confirmed")["meets_limit"])
        self.assertIsNone(secondary_metric(req, 0, 0, "confirmed")["meets_limit"])

    def test_zero_partial_and_pending(self):
        e = self.store.retrieve("case_01")
        scope = e["scopes"][0]
        d = scope["deliveries"][0]
        row = next(x for x in d["outcome_reports"] if x["stage"] == "outcome")
        row["count"] = 0
        d["secondary_reports"][0]["settles_on"] = "2026-06-08"
        m = calculate(e["request"], scope, [d])
        self.assertEqual(m["qualifying_outcomes"], 0)
        self.assertIsNone(m["primary"]["value"])
        self.assertEqual(m["secondary"]["status"], "partial_window")
        self.assertIsNone(m["secondary"]["meets_limit"])
        row.update(count=None, settles_on="2026-06-08")
        self.assertEqual(calculate(e["request"], scope, [d])["primary"]["status"], "pending")

    def test_weighted_pool(self):
        e = self.store.retrieve("case_01")
        scope = next(s for s in e["scopes"] if s["scope_id"] == "scope_110")
        d = next(d for d in scope["deliveries"] if d["delivery_id"] == "delivery_01")
        d["ab_tests"] = []  # Synthetic ordinary cohort, outside the experiment.
        other = deepcopy(d)
        other.update(delivery_id="synthetic", spend_usd=28)
        for x in other["outcome_reports"] + other["secondary_reports"]:
            x.update(delivery_id="synthetic", report_id="new-" + x["report_id"])
        next(x for x in other["outcome_reports"] if x["stage"] == "outcome")["count"] = 4
        other["secondary_reports"][0].update(numerator=1, denominator=15)
        m = calculate(e["request"], scope, [d, other])
        self.assertEqual(m["primary"]["value"], 6.25)
        self.assertEqual(m["secondary"]["value"], 10)
        with self.assertRaises(ValueError):
            calculate(e["request"], scope, [d, d])
        other["secondary_reports"][0]["window_days"] = 3
        with self.assertRaises(ValueError):
            calculate(e["request"], scope, [d, other])
