import json
import unittest
from collections import Counter
from copy import deepcopy

from allocation import optimize
from comparisons import analyze_comparisons
from evidence import EvidenceStore
from experiments import priced_proposal, propose_test


class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)

    def analysis(self, case):
        e = self.store.retrieve(case)
        result, = analyze_comparisons(e, optimize(e))
        return result

    def proposal(self, case):
        e = self.store.retrieve(case)
        return priced_proposal(e, optimize(e))

    def test_full_assignment_coverage(self):
        expected = Counter(self.store.db.execute(
            "SELECT comparison_id,arm_id,delivery_id FROM ab_tests").fetchall())
        expected = Counter({tuple(row): count for row, count in expected.items()})
        actual = Counter()
        tests, prices = set(), []
        for key in self.store.requests:
            e = self.store.retrieve(key, peers=True)
            plan = optimize(e)
            before = deepcopy(plan)
            for result in analyze_comparisons(e, plan):
                json.dumps(result, allow_nan=False)
                tests.add(result["comparison_id"])
                self.assertTrue(result["held_fixed"])
                self.assertEqual(len(result["arms"]), 2)
                for arm, metrics in result["arm_metrics"].items():
                    for m in metrics:
                        for delivery in m["delivery_ids"]:
                            actual[result["comparison_id"], arm, delivery] += 1
            proposal = priced_proposal(e, plan)
            if proposal:
                prices.append(proposal)
                self.assertEqual(proposal["available_for_test_usd"], plan["unallocated_budget_usd"])
                self.assertEqual(len(proposal["varied"]), 1)
                self.assertIn(e["request"]["secondary_metric"], proposal["decision_rule"])
            self.assertEqual(plan, before)
        self.assertEqual(actual, expected)
        self.assertEqual(len(tests), 98)
        self.assertEqual(len(prices), 22)

    def test_pending_and_corrected_arms(self):
        pending, = self.analysis("case_58")["arm_metrics"]["arm_02"]
        self.assertEqual(pending["primary"]["status"], "pending")
        self.assertIsNone(pending["qualifying_outcomes"])
        self.assertEqual(pending["secondary"]["value"], 8.77)
        revised, = self.analysis("case_161")["arm_metrics"]["arm_02"]
        self.assertEqual(revised["qualifying_outcomes"], 113)
        self.assertEqual(revised["secondary"]["value"], 10.46)
        self.assertFalse(revised["secondary"]["meets_limit"])

    def test_confounding(self):
        refill = self.analysis("case_52")
        self.assertEqual(len(refill["arm_metrics"]["arm_02"]), 2)
        self.assertIn("different roster", refill["finding"])
        result = self.analysis("case_32")
        self.assertEqual(set(result["varied"]), {"flavor", "composition"})
        self.assertIn("-6 qualifying outcomes", result["finding"])
        self.assertIn("not isolated", result["finding"])
        self.assertIn("31700-35800 ms", " ".join(self.analysis("case_71")["varied"]))

    def test_shared_limit_and_language(self):
        for case, balance in [("case_82", 15), ("case_165", 0)]:
            self.assertEqual(optimize(self.store.retrieve(case))["unallocated_budget_usd"], balance)
        for case in ("case_638", "case_639"):
            e = self.store.retrieve(case)
            self.assertFalse(optimize(e)["allocations"])
            result = self.analysis(case)
            self.assertEqual(result["audience_languages"], ["mr-IN"])
            self.assertIn("Marathi", result["varied"][0])

    def test_cost_and_dates(self):
        self.assertEqual(self.proposal("case_121")["estimated_cost_usd"], 60)
        self.assertEqual(self.proposal("case_636")["surplus_usd"], 10)
        short = self.proposal("case_637")
        self.assertEqual(short["shortfall_usd"], 20)
        self.assertEqual(short["affordable_per_arm_usd"], 15)
        self.assertNotIn("fits_deadline", short)
        self.assertTrue(self.proposal("case_50")["feasible"])
        self.assertFalse(self.proposal("case_88")["fits_budget"])
        self.assertTrue(self.proposal("case_138")["fits_deadline"])
        late = self.proposal("case_426")
        self.assertEqual(late["result_date"], "2026-12-14")
        self.assertFalse(late["fits_deadline"])
        self.assertEqual(self.proposal("case_433")["selected_slot"], "Accelerated")
        blocked = self.proposal("case_459")
        self.assertIsNone(blocked["selected_slot"])
        self.assertFalse(blocked["slot_options"][1]["fits_inventory"])

    def test_unpriced_design(self):
        e = self.store.retrieve("case_32")
        proposal = propose_test(e, optimize(e), control="One oolong cup", treatment="Two oolong cups",
                                element="cup count", fixed=["flavor", "audience", "offer", "placement"])
        self.assertNotIn("estimated_cost_usd", proposal)
        self.assertIsNone(proposal["comparison_id"])
        self.assertIn("<= 8", proposal["decision_rule"])
