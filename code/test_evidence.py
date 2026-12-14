import csv
import json
import sqlite3
import unittest

from evidence import DATA, TABLES, EvidenceStore


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)

    def test_read_only_and_unknown_case(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.store.db.execute("DELETE FROM ads")
        with self.assertRaises(KeyError):
            self.store.retrieve("unknown")

    def test_all_requests(self):
        self.assertEqual(len(self.store.requests), 537)
        seen = set()
        for key in self.store.requests:
            result = self.store.retrieve(key)
            request = result["request"]
            cutoff = request["as_of"]
            self.assertIn(request["campaign_id"], result["brief"])
            for scope in result["scopes"]:
                self.assertEqual(key, scope["case_id"])
                for limit in scope["limits"]:
                    self.assertLessEqual(max(limit["reported_on"], limit["effective_on"]), cutoff)
                for d in scope["deliveries"]:
                    self.assertNotIn(d["delivery_id"], seen)
                    seen.add(d["delivery_id"])
                    self.assertEqual(d["ad_source"], "campaign")
                    self.assertLessEqual(d["delivery_date"], cutoff)
                    for path in d["media"]:
                        self.assertTrue((DATA / path).is_file())
                    for name in TABLES[4:]:
                        for report in d[name]:
                            self.assertEqual(report["delivery_id"], d["delivery_id"])
                            self.assertLessEqual(report["reported_on"], cutoff)
        self.assertEqual(len(seen), 2110)

    def test_peers_are_never_fundable(self):
        peers = 0
        for key in self.store.requests:
            for scope in self.store.retrieve(key, peers=True)["scopes"]:
                if scope["case_id"] is None:
                    self.assertFalse(scope["fundable_scope"])
                    for d in scope["deliveries"]:
                        self.assertEqual(d["ad_source"], "peer")
                        peers += 1
        self.assertGreater(peers, 0)

    def test_starbucks_worked_example(self):
        # Independent reconstruction for this fixture only. Each scope has one passing ad.
        result = self.store.retrieve("case_01")
        req = result["request"]
        with (DATA / "sample_output.csv").open(encoding="utf-8", newline="") as file:
            sample = next(r for r in csv.DictReader(file) if r["case_id"] == req["case_id"])
        metrics, funded, arms = {}, {}, set()
        for scope in result["scopes"]:
            self.assertTrue(scope["fundable_scope"])
            for d in scope["deliveries"]:
                key = (scope["scope_id"], d["ad_id"])
                outcome, = [r for r in d["outcome_reports"]
                            if r["stage"] == "outcome" and r["event"] == req["success_event"]]
                report, = d["secondary_reports"]
                self.assertEqual(report["metric"], req["secondary_metric"])
                rate = None
                if report["numerator"] is not None:
                    rate = 100 * report["numerator"] / report["denominator"]
                else:
                    self.assertEqual(report["report_id"], "secondary-report_04")
                    self.assertGreater(report["settles_on"], req["decision_deadline"])
                metrics[key] = (d["spend_usd"] / outcome["count"],
                                None if rate is None else round(rate, 2))
                if rate is not None and rate <= float(req["secondary_limit_pct"]):
                    caps = [r["max_spend_usd"] for r in scope["limits"] if r["ad_id"] == d["ad_id"]]
                    funded[key] = min([scope["max_spend_usd"]] + caps)
                arms.update((r["comparison_id"], r["arm_id"]) for r in d["ab_tests"])
        self.assertEqual(arms, {("ab-test_01", "arm_01"), ("ab-test_01", "arm_02")})
        self.assertEqual(metrics, {
            (m["scope"]["scope_id"], m["ad_variant_id"]): (m["primary"]["value"], m["secondary"]["value"])
            for m in json.loads(sample["decision_metrics_json"])})
        self.assertEqual(funded, {
            (a["scope"]["scope_id"], a["ad_variant_id"]): a["allocation_usd"]
            for a in json.loads(sample["allocations_json"])})
        self.assertEqual(float(req["budget_usd"]) - sum(funded.values()),
                         float(sample["unallocated_budget_usd"]))
