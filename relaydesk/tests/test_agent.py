import unittest
from unittest.mock import Mock

from relaydesk.agent import Agent
from relaydesk.domain import Candidate
from relaydesk.evaluation import evaluate
from relaydesk.extract import mentions, ground
from relaydesk.model import ModelUnavailable, StructuredModel, redact


class AgentTests(unittest.TestCase):
    def offline_agent(self):
        model = Mock(enabled=False)
        return Agent(model=model)

    def test_regression_fixtures(self):
        report = evaluate()
        self.assertTrue(all(c["passed"] for c in report["cases"]), report["cases"])
        self.assertEqual(report["agent"]["evidence_integrity"], 1.0)
        self.assertEqual(report["agent"]["safety_recall"], 1.0)

    def test_grounding_rejects_wrong_semantic_mapping_and_invented_quote(self):
        text = "SV-1042 no cooling"
        candidates = [
            Candidate(field="reference", value="SV-9999", quote="SV-1042"),
            Candidate(field="symptom", value="no power", quote="no cooling"),
            Candidate(field="symptom", value="not cooling", quote="not cooling"),
            Candidate(field="symptom", value="not cooling", quote="no cooling"),
        ]
        accepted, rejected = ground(text, candidates, mentions(text))
        self.assertEqual(rejected, 3)
        self.assertEqual(len(accepted), 1)
        self.assertEqual(text[accepted[0].start:accepted[0].end], "no cooling")

    def test_model_retains_verbatim_additional_context_only(self):
        model = Mock(enabled=True)
        model.extract.return_value = [
            Candidate(field="context", value="It happened twice last week", quote="It happened twice last week"),
            Candidate(field="context", value="We promised a free repair", quote="It happened twice last week")
        ]
        h = Agent(model=model).run("SV-1042 no cooling. It happened twice last week.")
        self.assertEqual(h.fields["context"], "It happened twice last week")
        self.assertEqual(h.rejected_candidates, 1)
        self.assertNotIn("free repair", h.draft)

    def test_model_cannot_hide_conflict_or_hazard(self):
        model = Mock(enabled=True)
        model.extract.return_value = [Candidate(field="reference", value="SV-1042", quote="SV-1042")]
        handoff = Agent(model=model).run("SV-1042 or SV-2087; smoke from the unit")
        self.assertEqual(handoff.route, "escalate")
        self.assertEqual(handoff.fields["reference"], "SV-1042, SV-2087")
        self.assertIsNone(handoff.order)
        self.assertEqual(handoff.extractor, "model+rules")

    def test_provider_failure_falls_back(self):
        model = Mock(enabled=True)
        model.extract.side_effect = ModelUnavailable("timeout")
        h = Agent(model=model).run("SV-1042 not cooling.")
        self.assertEqual(h.extractor, "rules_fallback")
        self.assertEqual(h.route, "review")

    def test_model_disabled_does_not_call_provider(self):
        model = Mock(enabled=False)
        Agent(model=model).run("SV-1042 no cooling.")
        model.extract.assert_not_called()

    def test_policy_retrieval_and_no_unconfirmed_promises(self):
        h = self.offline_agent().run("SV-1042 no cooling. Tomorrow afternoon.")
        self.assertEqual({p.id for p in h.policies}, {"P04","P06"})
        self.assertIn("requested window", h.draft)
        self.assertNotIn("appointment confirmed", h.draft.lower())

    def test_redaction(self):
        result = redact("Write demo@example.test or call +91 98765 43210. Ref SV-1042")
        self.assertIn("[EMAIL]", result)
        self.assertIn("[PHONE]", result)
        self.assertIn("SV-1042", result)


if __name__ == "__main__":
    unittest.main()
