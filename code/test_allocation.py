import csv
import json
import unittest
from collections import defaultdict
from decimal import Decimal

from allocation import optimize
from evidence import DATA, EvidenceStore


def lines(items):
    return sorted((a["scope"]["scope_id"], a["ad_variant_id"], a["allocation_usd"])
                  for a in items)


class AllocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)

    def test_all_worked_plans(self):
        with (DATA / "sample_output.csv").open(encoding="utf-8", newline="") as file:
            samples = list(csv.DictReader(file))
        self.assertEqual(len(samples), 37)
        for row in samples:
            with self.subTest(case=row["case_id"]):
                plan = optimize(self.store.retrieve(row["case_id"]))
                self.assertEqual(lines(plan["allocations"]), lines(json.loads(row["allocations_json"])))
                self.assertEqual(plan["unallocated_budget_usd"], float(row["unallocated_budget_usd"]))

    def test_all_scored_budgets(self):
        with (DATA / "marketing_requests.csv").open(encoding="utf-8", newline="") as file:
            requests = list(csv.DictReader(file))
        self.assertEqual(len(requests), 500)
        for req in requests:
            with self.subTest(case=req["case_id"]):
                e = self.store.retrieve(req["case_id"], peers=True)
                scopes = {s["scope_id"]: s for s in e["scopes"] if s["eligible"] == 1}
                plan = optimize(e)
                json.dumps(plan, allow_nan=False)
                totals = defaultdict(Decimal)
                seen = set()
                for sid, ad, amount in lines(plan["allocations"]):
                    self.assertGreater(amount, 0)
                    self.assertNotIn((sid, ad), seen)
                    seen.add((sid, ad))
                    scope = scopes[sid]
                    self.assertEqual(scope["case_id"], req["case_id"])
                    self.assertIn(ad, {d["ad_id"] for d in scope["deliveries"]
                                       if d["ad_source"] == "campaign"})
                    totals[sid] += Decimal(str(amount))
                    if scope["max_spend_usd"] is not None:
                        self.assertLessEqual(totals[sid], scope["max_spend_usd"])
                    limits = [row for row in scope["limits"] if row["ad_id"] == ad]
                    if limits:
                        self.assertLessEqual(amount, limits[-1]["max_spend_usd"])
                        self.assertNotEqual(limits[-1]["remaining_capacity"], 0)
                    if "No partial blocks" in req["question"] or "full-budget alternatives" in req["question"]:
                        self.assertEqual(len(plan["allocations"]), 1)
                        self.assertEqual(amount, limits[-1]["max_spend_usd"])
                balance = Decimal(str(plan["unallocated_budget_usd"]))
                self.assertGreaterEqual(balance, 0)
                self.assertEqual(sum(totals.values()) + balance, Decimal(req["budget_usd"]))

    def test_signed_blocks(self):
        evidence = self.store.retrieve("case_54")
        plan = optimize(evidence)
        self.assertEqual(lines(plan["allocations"]), [("scope_336", "ad_41", 150)])
        self.assertEqual(plan["unallocated_budget_usd"], 10)
        evidence["request"]["budget_usd"] = "70"
        self.assertFalse(optimize(evidence)["allocations"])
        self.assertEqual(lines(optimize(self.store.retrieve("case_59"))["allocations"]),
                         [("scope_340", "ad_101", 135)])

    def test_rollout_vs_local_limit(self):
        combined = optimize(self.store.retrieve("case_293"))
        local = optimize(self.store.retrieve("case_442"))
        self.assertEqual(combined["projected_outcomes"], 20)
        self.assertEqual(local["projected_outcomes"], 17)
        self.assertEqual(local["unallocated_budget_usd"], 20)

    def test_audit_bounds(self):
        for key, winner in [("case_642", "ad_191"), ("case_643", "ad_107")]:
            plan = optimize(self.store.retrieve(key))
            self.assertEqual(plan["allocations"][0]["ad_variant_id"], winner)

    def test_creative_gate(self):
        e = self.store.retrieve("case_71")
        self.assertFalse(optimize(e)["allocations"])
        plan = optimize(e, creative_approvals={("scope_1094", "ad_200")})
        self.assertEqual(lines(plan["allocations"]), [("scope_1094", "ad_200", 150)])

    def test_minimum_and_capacity(self):
        e = self.store.retrieve("case_70")
        e["request"]["question"] = "Require at least 20 confirmed outcomes"
        self.assertFalse(optimize(e)["allocations"])
        e = self.store.retrieve("case_01")
        boston = next(s for s in e["scopes"] if s["region"] == "Boston")
        boston["limits"][0]["remaining_capacity"] = 2
        self.assertIn(("scope_110", "ad_12", 18), lines(optimize(e)["allocations"]))
