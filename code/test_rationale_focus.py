import unittest

from focus_batch import focus_batches, plan_choices
from planning import MODEL
from rationale_focus import FOCUS_PROMPT, focus_cards, focus_choices, focus_input, focused_rationale


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "case_id": "example",
            "rationale": "USD 20.00 remains after rollout.",
            "evidence_refs_json": [{"source_id": "test"}, {"source_id": "image"}],
            "comparisons_json": [{"status": "analyzed", "comparison_id": "test",
                                  "finding": "The second arm met the guardrail."}],
            "creative_recommendations_json": [{"reference": "Image 1 shows the offer.",
                                              "source_ids": ["image", "unverified"]}],
        }

    def test_only_traced_choices_change_rationale(self):
        cards = focus_cards(self.row)
        self.assertEqual(cards["e2"]["sources"], ["image"])
        first, _ = focused_rationale(self.row, "e1")
        second, _ = focused_rationale(self.row, "e2")
        self.assertNotEqual(first, second)
        self.assertTrue(first.endswith(self.row["rationale"]))
        self.assertTrue(second.endswith(self.row["rationale"]))
        self.assertNotIn("unverified", second)
        with self.assertRaises(ValueError):
            focused_rationale(self.row, "e3")

    def test_reject_invented_text_duplicate_keys_and_missing_cases(self):
        batch = {"example":focus_input("Compare the results.",focus_cards(self.row))}
        self.assertEqual(focus_choices('{"example":"e1"}', batch), {"example":"e1"})
        for answer in ('{}', '{"example":"e9"}', '{"example":"Fund $999"}',
                       '{"example":"e1","example":"e2"}'):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                focus_choices(answer, batch)

    def test_replay_binds_model_response_to_exact_batch(self):
        batches = list(focus_batches({"example":"Analyze the comparison."}, {"example":self.row}))
        call = dict(batch=0,input=batches[0],prompt=FOCUS_PROMPT,model=MODEL,provider="groq",
                    status="ok",response='{"example":"e2"}')
        self.assertEqual(plan_choices(batches,[call]), ({"example":"e2"},{0}))
        with self.assertRaises(ValueError):
            plan_choices(batches,[dict(call,input={"example":{}})])
        with self.assertRaises(ValueError):
            plan_choices(batches,[call,call])

    def test_retry_requests_only_unresolved_cases(self):
        item=focus_input("Compare the results.",focus_cards(self.row))
        original={"a":item,"b":item}
        first=dict(batch=0,input=original,prompt=FOCUS_PROMPT,model=MODEL,provider="groq",
                   allow_partial=True,status="partial",response='{"a":"e1","b":"unknown"}')
        second=dict(first,input={"b":item},status="ok",response='{"b":"e2"}')
        self.assertEqual(plan_choices([original],[first,second]),({"a":"e1","b":"e2"},{0}))
        with self.assertRaises(ValueError):
            plan_choices([original],[first,dict(second,input=original)])
