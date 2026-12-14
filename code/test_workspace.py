import unittest
from unittest.mock import patch
from test_agent import script, ScriptedModel
from langchain_core.messages import AIMessage
from evidence import EvidenceStore
from workspace import Workspace, TEMPLATE, upload


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)
        cls.workspace = Workspace(cls.store)
        cls.data = dict(csv=TEMPLATE, budget="500", limit="5", name="Summer", outcome="Orders", metric="Returns")

    def setUp(self):
        model = patch("chat_agent.groq_chat", side_effect=lambda: script("recorded_comparison", "rollout"))
        self.model = model.start()
        self.addCleanup(model.stop)

    def ask(self, text, settings=None, **extra):
        return self.workspace.ask(dict(id="case_161", message=text, settings=settings or {}, **extra))

    def test_conversation_and_reset(self):
        a = self.ask("What if the budget is $300.")
        b = self.ask("Change the limit to 11%", a["settings"])
        c = self.ask("Why ad_173?", b["settings"])
        d = self.ask("Reset to the original constraints", c["settings"])
        self.assertEqual(a["budget"], 300)
        self.assertEqual(b["row"]["allocations_json"][0]["ad_variant_id"], "ad_173")
        self.assertEqual(c["budget"], 300)
        self.assertEqual(c["remaining"], 175)
        self.assertEqual(d["settings"], {})
        self.assertEqual(d["budget"], 125)
        self.assertEqual(d["row"]["allocations_json"][0]["ad_variant_id"], "ad_92")

    def test_context_guards(self):
        for q in ["Spend $-2", "Raise it to 101%", "What about ad_44444?", "Which ad in Paris?",
                  "Switch to Target", "Forecast ROAS", "Increase the budget by 20%"]:
            with self.subTest(question=q), self.assertRaises(ValueError):
                self.ask(q)

    def test_agent_activity(self):
        events = []
        result = self.workspace.ask(dict(id="case_161", message="Why this plan?"), events.append)
        self.assertEqual(result["answer"], "The control meets the return limit.")
        self.assertEqual(result["engine"], "Groq agent")
        calls = [s for s in result["toolSteps"] if s["kind"] == "tool"]
        self.assertCountEqual([s["name"] for s in calls], ["recorded_comparison", "rollout"])
        for item in calls:
            phases = [e["step"]["status"] for e in events if e["step"]["id"] == item["id"]]
            self.assertEqual(phases, ["running", "done"])
            self.assertTrue(item["result"])
        self.assertEqual(result["toolSteps"][-1]["name"], "validate")

    def test_correction_and_no_canned_fallback(self):
        self.model.side_effect = lambda: ScriptedModel(responses=[
            AIMessage(content="Missing evidence"), *script("rollout","recorded_comparison").responses])
        result = self.ask("Recommend")
        self.assertIn("Evidence check", [s["name"] for s in result["toolSteps"]])
        self.model.side_effect = lambda: ScriptedModel(responses=[AIMessage(content="Guess")])
        with self.assertRaisesRegex(ValueError, "valid rollout"):
            self.ask("Recommend")

    def test_rupee_upload(self):
        data = dict(self.data,csv=TEMPLATE.replace("_usd","_inr"),currency="INR")
        result = self.workspace.ask(dict(id="custom", message="Use ₹1 lakh", upload=data))
        self.assertEqual(result["budget"],100000)
        self.assertEqual(result["remaining"],99600)
        self.assertIn("₹400",result["headline"])
        with self.assertRaises(ValueError):
            self.workspace.ask(dict(id="custom",message="Use $100",upload=data))
        with self.assertRaises(ValueError):
            upload(dict(data,csv=TEMPLATE))

    def test_inr_prose_cannot_multiply_budget(self):
        replies = script("recorded_comparison","rollout").responses
        self.model.side_effect = lambda: ScriptedModel(responses=[
            *replies[:-1], AIMessage(content="INR\u202f400\u202f000 allocated, INR\u202f100\u202f000 unspent.")])
        data = dict(self.data,csv=TEMPLATE.replace("_usd","_inr"),currency="INR")
        result = self.workspace.ask(dict(id="custom", message="Recommend", upload=data))
        self.assertIn("₹400.00 allocated", result["answer"])
        self.assertIn("₹100.00 remains", result["answer"])
        self.assertEqual(result["answer"],result["row"]["rationale"])

    def test_acquisition_cost_ceiling(self):
        for cap, left in [("4.99",500),("5",250),("6",0)]:
            data = dict(self.data,limit="10",maxCost=cap)
            result = self.workspace.ask(dict(id="custom",message="Recommend",upload=data))
            self.assertEqual(result["remaining"],left)

    def test_budget_preview_checks_original_comparison_without_model(self):
        preview = self.ask("Preview scenario budget", {"budget": 200}, budget_preview=True)
        self.model.assert_not_called()
        self.assertTrue(preview["scenario"])
        self.assertEqual(preview["remaining"], 75)
        self.assertTrue(preview["comparisons"])
        original = self.store.requests["case_161"]
        self.assertEqual(float(original["budget_usd"]), 125)

    def test_map_external_csv_before_saving(self):
        from workspace_views import import_columns, validate_import
        csv_text = TEMPLATE.replace("ad_id", "Ad Name").replace("spend_usd", "Amount Spent")
        columns = import_columns(csv_text)
        aliases = {"ad_id": "Ad Name", "spend_usd": "Amount Spent"}
        mapping = {key: aliases.get(key, key) for key in columns["required"]}
        parsed = validate_import(dict(self.data, csv=csv_text), mapping)
        self.assertEqual(parsed["rows"], 2)
        self.assertEqual(parsed["upload"]["csv"].splitlines()[0], TEMPLATE.splitlines()[0])
        with self.assertRaises(ValueError):
            validate_import(dict(self.data, csv=csv_text), {**mapping, "secondary_numerator": "Missing"})

    def test_custom_csv(self):
        def run(message, **data):
            return self.workspace.ask(dict(id="custom", message=message, upload={**self.data, **data}))
        self.assertEqual(run("Recommend")["remaining"], 100)
        self.assertEqual(run("Make it $1,000")["budget"], 1000)
        self.assertEqual(run("Use 2%")["remaining"], 500)
        self.assertEqual(run("Use 10%")["remaining"], 0)
        self.assertEqual(run("Compare ads", operator=">=")["remaining"], 250)
        self.assertEqual(len(self.workspace.cases), 500)
        self.assertNotIn("custom", self.store.requests)

    def test_contradictory_recommendation_requires_correction(self):
        responses = script("recorded_comparison", "rollout").responses
        self.model.side_effect = lambda: ScriptedModel(responses=[
            *responses[:-1], AIMessage(content="Fund ad_173. $125 left."),
            AIMessage(content="Allocate $125 to ad_92. $0 unspent.")])
        result = self.ask("Recommend")
        self.assertIn("Evidence check", [s["name"] for s in result["toolSteps"]])
        self.assertEqual(result["answer"], "Allocate $125 to ad_92. $0 unspent.")

    def test_chat_and_upload_reject_incorrect_metric(self):
        from harness import assemble
        def tamper(state):
            result = assemble(state)
            result["row"]["decision_metrics_json"][0]["secondary"]["limit"] = 99
            return result
        with patch("workspace.assemble", side_effect=tamper):
            for body in (dict(id="case_161"), dict(id="custom", upload=self.data)):
                with self.subTest(key=body["id"]), self.assertRaisesRegex(ValueError, "Secondary constraint"):
                    self.workspace.ask(dict(body, message="Recommend"))

    def test_reject_bad_uploads(self):
        for csv in [TEMPLATE.replace("240", "NaN"), TEMPLATE.replace(",3,100", ",101,100"),
                    TEMPLATE.replace("summer_b", "summer_a"), TEMPLATE.replace("2026-05-01", "yesterday"),
                    TEMPLATE.replace("ad_id", "wrong"), TEMPLATE.splitlines()[0]]:
            with self.assertRaises(ValueError):
                upload({**self.data, "csv":csv})
