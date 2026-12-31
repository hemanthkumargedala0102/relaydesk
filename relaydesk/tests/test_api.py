import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from fastapi.testclient import TestClient

from relaydesk.agent import Agent
from relaydesk.api import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "test.sqlite3"
        self.client = TestClient(create_app(self.db, Agent(model=Mock(enabled=False)), seed=False))

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def create(self, text="SV-1042 not cooling. Tomorrow morning."):
        response = self.client.post("/api/cases",json={"channel":"Chat","message":text})
        self.assertEqual(response.status_code,201)
        return response.json()

    def decision(self, case, **changes):
        body={"version":case["version"],"action":"approve","draft":case["draft"],
              "acknowledged":True,"note":""}
        body.update(changes)
        return self.client.post(f"/api/cases/{case['id']}/decision",json=body)

    def test_creation_and_persistence(self):
        c = self.create()
        self.assertEqual(c["status"],"pending")
        self.assertEqual(c["handoff"]["route"],"review")
        again = TestClient(create_app(self.db, Agent(model=Mock(enabled=False)),seed=False))
        self.assertEqual(again.get(f"/api/cases/{c['id']}").json()["message"],c["message"])
        again.close()

    def test_acknowledgement_required_and_approved_immutable(self):
        c = self.create()
        self.assertEqual(self.decision(c,acknowledged=False).status_code,422)
        approved=self.decision(c).json()
        self.assertEqual(approved["status"],"approved")
        self.assertEqual(approved["audit"][-1]["action"],"approve")
        self.assertEqual(self.decision(approved,action="save").status_code,409)

    def test_save_edit_and_optimistic_concurrency(self):
        c = self.create()
        saved=self.decision(c,action="save",draft="Reviewed draft",note="Updated wording").json()
        self.assertEqual(saved["version"],2)
        self.assertEqual(saved["draft"],"Reviewed draft")
        self.assertEqual(saved["audit"][-1]["draft"],"Reviewed draft")
        self.assertEqual(self.decision(c).status_code,409)
        self.assertEqual(self.decision(saved).json()["status"],"approved")

    def test_rejection_requires_note(self):
        c=self.create()
        self.assertEqual(self.decision(c,action="reject").status_code,422)
        rejected=self.decision(c,action="reject",note="Wrong customer").json()
        self.assertEqual(rejected["status"],"rejected")
        self.assertEqual(rejected["audit"][-1]["note"],"Wrong customer")

    def test_validation_and_missing_case(self):
        self.assertEqual(self.client.post("/api/cases",json={"message":"  "}).status_code,422)
        self.assertEqual(self.client.post("/api/cases",json={"message":"a"*6001}).status_code,422)
        self.assertEqual(self.client.post("/api/cases",json={"message":"abc","channel":"Other"}).status_code,422)
        self.assertEqual(self.client.get("/api/cases/missing").status_code,404)

    def test_frontend_assets_and_original_source(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/static/app.js").status_code,200)
        self.assertEqual(self.client.get("/static/style.css").status_code,200)
        message = "  Hi 🔧 SV-1042 no cooling.  "
        c = self.create(message)
        self.assertEqual(c["message"],message)
        for evidence in c["handoff"]["evidence"]:
            self.assertEqual(message[evidence["start"]:evidence["end"]],evidence["quote"])

    def test_api_never_sends(self):
        self.assertFalse(self.client.get("/api/health").json()["outbound_enabled"])
        self.assertEqual(self.client.post("/api/send",json={}).status_code,404)

    def test_evaluation_endpoint(self):
        report=self.client.get("/api/evaluation").json()
        self.assertEqual(report["count"],28)
        self.assertEqual(report["agent"]["route_correct"],28)


if __name__ == "__main__":
    unittest.main()
