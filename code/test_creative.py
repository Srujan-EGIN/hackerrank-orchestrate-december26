from collections import Counter
import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from comparisons import analyze_comparisons
from creative import CreativeIndex, follow_up, opening_test, peer_idea, plan_rollout, recommendations
from evidence import DATA, EvidenceStore


class CreativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)
        cls.index = CreativeIndex()

    def plan(self, case):
        return plan_rollout(self.store.retrieve(case), self.index)

    def test_asset_integrity(self):
        paths = {p.relative_to(DATA).as_posix() for p in (DATA / "media").rglob("*") if p.is_file()}
        self.assertEqual(paths, set(self.index.catalog))
        self.assertEqual(len(paths), 88)
        for path in paths:
            self.assertTrue(self.index.observations(path))
        with TemporaryDirectory() as folder:
            index = CreativeIndex(folder)
            file = Path(folder) / path
            file.parent.mkdir(parents=True)
            file.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed"):
                index.observations(path)

    def test_same_video_different_windows(self):
        plan = self.plan("case_71")
        a, b = sorted(plan["creative_reviews"], key=lambda r: r["ad_id"])
        self.assertEqual(a["facts"][0]["media_path"], b["facts"][0]["media_path"])
        self.assertEqual([f["tag"] for f in a["facts"]], ["training"])
        self.assertEqual([f["tag"] for f in b["facts"]], ["clip"])
        self.assertEqual(a["window_ms"], [400, 4400])
        self.assertEqual(b["window_ms"], [31700, 35800])
        self.assertTrue(a["accepted"])
        self.assertFalse(b["accepted"])
        self.assertEqual(self.plan("case_192")["allocations"][0]["ad_variant_id"], "ad_201")

    def test_placement_pairs(self):
        for case, ad in [(78, 219), (588, 218), (388, 216), (455, 217), (188, 34),
                         (303, 33), (249, 192), (394, 193), (237, 23), (614, 21),
                         (452, 72), (171, 68), (581, 67), (638, 188), (570, 12)]:
            with self.subTest(case=case):
                line, = self.plan(f"case_{case}")["allocations"]
                self.assertEqual(line["ad_variant_id"], f"ad_{ad}")
        self.assertFalse(self.plan("case_639")["allocations"])
        self.assertIn("76%", str(recommendations(self.plan("case_638"))))
        plan = self.plan("case_513")
        self.assertFalse(plan["allocations"])
        self.assertEqual([r["ad_id"] for r in plan["creative_reviews"] if r["accepted"]], ["ad_101"])

    def test_opening_uses_segment_evidence(self):
        for case, instant in [("case_01", "00:03.500"), ("case_34", "00:06.500")]:
            e = self.store.retrieve(case)
            proposal = opening_test(e, self.plan(case), self.index)
            self.assertIn(instant, proposal["arms"][1])
            self.assertIn("cost per qualifying outcome", proposal["decision_rule"])
        self.assertEqual(proposal["engagement"][0]["clicks_per_100"], 0.71)
        self.assertEqual(proposal["engagement"][2]["clicks_per_100"], 5.28)

    def test_scored_rollouts(self):
        counts = Counter()
        with (DATA / "marketing_requests.csv").open(encoding="utf8", newline="") as file:
            for req in csv.DictReader(file):
                e = self.store.retrieve(req["case_id"])
                plan = plan_rollout(e, self.index)
                json.dumps(recommendations(plan), allow_nan=False)
                self.assertAlmostEqual(sum(a["allocation_usd"] for a in plan["allocations"])
                                       + plan["unallocated_budget_usd"], float(req["budget_usd"]))
                if plan["creative_reviews"]:
                    counts["reviews"] += 1
                    for line in plan["allocations"]:
                        self.assertTrue(any(r["accepted"] and r["scope_id"] == line["scope"]["scope_id"]
                                            and r["ad_id"] == line["ad_variant_id"]
                                            for r in plan["creative_reviews"]))
                for result in analyze_comparisons(e, plan):
                    self.assertFalse(result["requires_media_review"])
                proposal = follow_up(e, plan)
                if proposal:
                    counts["tests"] += 1
                    self.assertEqual(len(proposal["varied"]), 1)
                    self.assertEqual(proposal["base_ad_id"], plan["allocations"][0]["ad_variant_id"])
        self.assertEqual(counts, {"reviews": 66, "tests": 30})

    def test_named_peer_is_separate_from_reference(self):
        for k, req in self.store.requests.items():
            if "peer" not in req["question"].lower() and "new still-image ad" not in req["question"]:
                continue
            e = self.store.retrieve(k, peers=True)
            plan = plan_rollout(e, self.index)
            idea = peer_idea(e, plan, self.index)
            self.assertTrue(idea["reference"])
            self.assertNotIn(idea["source_ids"][0], [a["ad_variant_id"] for a in plan["allocations"]])
            if k in {"case_190", "case_193"}:
                self.assertEqual(idea["reference_ad_source"], "campaign")
                self.assertEqual(idea["source_ids"][0], "ad_105")
            if k == "case_275":
                self.assertIn("Kangoo E-Tech Electric", idea["proposed_change"])
                self.assertIn("ad_76", idea["source_ids"])
