import unittest
from unittest.mock import patch

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from agent import ModelHarness
from evidence import EvidenceStore
from pilot import providers


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


class Unavailable(ScriptedModel):
    def _generate(self, *args, **kwargs):
        raise TimeoutError("simulated outage")


def script(*names):
    usage = dict(input_tokens=25, output_tokens=5, total_tokens=30)
    return ScriptedModel(responses=[
        AIMessage(content="", usage_metadata=usage,
                  tool_calls=[dict(name=name, args={}, id=str(i)) for i, name in enumerate(names)]),
        AIMessage(content="The control meets the return limit.", usage_metadata=usage)])


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = EvidenceStore()
        cls.addClassCleanup(cls.store.close)

    def test_primary_tools(self):
        events = []
        model = script("client_brief", "performance", "rollout", "recorded_comparison", "experiment")
        agent = ModelHarness(self.store, [("openai", "mock", model)], (TimeoutError,))
        state = agent.run("case_161", trace=events.append)
        self.assertEqual(state["row"]["allocations_json"][0]["ad_variant_id"], "ad_92")
        self.assertEqual(len(state["usage"]), 2)
        self.assertEqual(sum(e["step"] == "tool" for e in events), 5)
        self.assertEqual(state["row"]["rationale"], "The control meets the return limit.")

    def test_failover(self):
        events = []
        backup = script("performance", "client_brief", "rollout")
        agent = ModelHarness(self.store, [("openai", "mock", Unavailable(responses=[])),
                            ("google", "mock", backup)], (TimeoutError,))
        agent.run("case_38", trace=events.append)
        self.assertEqual([e["provider"] for e in events if e["step"] == "request"], ["openai", "google"])
        self.assertEqual(events[-1]["provider"], "google")
        self.assertEqual(events[-1]["step"], "validated")

    def test_failed_investigation_does_not_trigger_fallback(self):
        agent = ModelHarness(self.store, [("openai", "mock", script("client_brief")),
                            ("google", "mock", script("rollout"))], (TimeoutError,))
        with self.assertRaisesRegex(ValueError, "Missing model tool calls"):
            agent.run("case_38")

    def test_provider_construction_only(self):
        with patch("pilot.secret", return_value="offline-test"):
            configured, _ = providers("test-openai", "test-google")
        self.assertEqual([p[0] for p in configured], ["openai", "google"])
