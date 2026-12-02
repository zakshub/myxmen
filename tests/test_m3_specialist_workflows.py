"""Milestone 3 Tests: Specialist Context Packaging, Manual & Deterministic Local Runs, Review Independence, Retry & Escalation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.helpers import TestServerHarness


class TestM3SpecialistWorkflows(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="myxmen_m3_")
        self.harness = TestServerHarness(Path(self._tmp.name))
        self.harness.start()
        _, org, _ = self.harness.request("GET", "/api/v1/organization")
        self.roles = {r["slug"]: r["id"] for r in org["roles"]}
        _, proj, _ = self.harness.request(
            "POST",
            "/api/v1/projects",
            {
                "work_type": "project",
                "title": "Specialist Coordination Verification",
                "problem_statement": "Need bounded specialist execution with honest provenance.",
                "desired_outcome": "Verified outputs without self-approval.",
                "scope_summary": "Requirements audit, implementation, and security review.",
                "exclusions": "External paid APIs.",
            },
            actor="zak",
        )
        self.pid = proj["id"]

    def tearDown(self) -> None:
        self.harness.stop()
        self._tmp.cleanup()

    def test_reject_self_approval_at_assignment_and_review(self) -> None:
        # Assigning owner == reviewer MUST fail with 403
        code, resp, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Self-Reviewed Task",
                "objective": "Should be blocked",
                "owner_role_id": self.roles["spider-man"],
                "reviewer_role_id": self.roles["spider-man"],
                "acceptance_criteria": "Never allowed",
            },
            actor="sirfaraz",
        )
        self.assertEqual(code, 403)
        self.assertEqual(resp["error"]["code"], "AUTHORITY_VIOLATION")

        # Create valid item without reviewer, submit manual run, then try self-reviewing -> MUST fail 403
        _, wi, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Frontend Shell",
                "objective": "Build mobile responsive shell",
                "owner_role_id": self.roles["spider-man"],
                "acceptance_criteria": "Zero overflow at 393px",
            },
            actor="sirfaraz",
        )
        _, run, _ = self.harness.request("POST", f"/api/v1/work-items/{wi['id']}/runs", {"execution_mode": "manual"}, actor="sirfaraz")
        self.harness.request(
            "POST",
            f"/api/v1/specialist-runs/{run['id']}/submit",
            {"work_performed": "Built responsive shell", "artifacts_produced": ["Shell v1"]},
            actor="specialist",
        )
        c_self, _, _ = self.harness.request(
            "POST",
            f"/api/v1/specialist-runs/{run['id']}/review",
            {"verdict": "approved", "review_notes": "Self approving", "reviewer_role_id": self.roles["spider-man"]},
            actor="sirfaraz",
        )
        self.assertEqual(c_self, 403)

    def test_manual_workflow_revision_loop_and_context_package(self) -> None:
        _, wi, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "API Implementation",
                "objective": "Build clean REST endpoints",
                "owner_role_id": self.roles["vision"],
                "reviewer_role_id": self.roles["daredevil"],
                "acceptance_criteria": "All endpoints return JSON and validate input",
            },
            actor="sirfaraz",
        )

        # Context package JSON + Markdown
        c_pkg, pkg, _ = self.harness.request("GET", f"/api/v1/work-items/{wi['id']}/context-package")
        self.assertEqual(c_pkg, 200)
        self.assertEqual(pkg["company_authority"]["central_commander"], "Sirfaraz (Nick Fury)")
        self.assertIn("MYXMEN Specialist Context Package", pkg["markdown"])

        # Round 1: Manual run -> Submit -> Independent reviewer requests changes
        _, run1, _ = self.harness.request("POST", f"/api/v1/work-items/{wi['id']}/runs", {"execution_mode": "manual"}, actor="sirfaraz")
        self.assertEqual(run1["status"], "packaged")
        self.assertEqual(run1["execution_mode"], "manual")

        _, sub1, _ = self.harness.request(
            "POST",
            f"/api/v1/specialist-runs/{run1['id']}/submit",
            {"work_performed": "Drafted endpoints v1", "artifacts_produced": ["API Spec v1"]},
            actor="specialist",
        )
        self.assertEqual(sub1["status"], "submitted")

        _, rev1, _ = self.harness.request(
            "POST",
            f"/api/v1/specialist-runs/{run1['id']}/review",
            {"verdict": "changes_requested", "review_notes": "Missing 403 error tests.", "reviewer_role_id": self.roles["daredevil"]},
            actor="sirfaraz",
        )
        self.assertEqual(rev1["status"], "changes_requested")

        # Round 2: Retry manual run (attempt 2) -> Resubmit -> Independent Approve -> Work item Verified
        _, run2, _ = self.harness.request("POST", f"/api/v1/work-items/{wi['id']}/runs", {"execution_mode": "manual"}, actor="sirfaraz")
        self.assertEqual(run2["attempt_number"], 2)
        self.harness.request(
            "POST",
            f"/api/v1/specialist-runs/{run2['id']}/submit",
            {"work_performed": "Added 403 error tests", "artifacts_produced": ["API Spec v1"]},
            actor="specialist",
        )
        _, rev2, _ = self.harness.request(
            "POST",
            f"/api/v1/specialist-runs/{run2['id']}/review",
            {"verdict": "approved", "review_notes": "All checks verified.", "reviewer_role_id": self.roles["daredevil"]},
            actor="sirfaraz",
        )
        self.assertEqual(rev2["status"], "approved")

        _, ws, _ = self.harness.request("GET", f"/api/v1/projects/{self.pid}")
        wi_now = next(w for w in ws["work_items"] if w["id"] == wi["id"])
        self.assertEqual(wi_now["status"], "Verified")

    def test_deterministic_local_analyzers_and_mock_timeout_escalation(self) -> None:
        # Test Beast + Living Tribunal deterministic local analyzers (real DB inspection, non-LLM)
        for slug, rev_slug in [("beast", "shuri"), ("living-tribunal", "daredevil"), ("winter-soldier", "doctor-strange")]:
            _, wi, _ = self.harness.request(
                "POST",
                f"/api/v1/projects/{self.pid}/work-items",
                {
                    "title": f"Local Audit by {slug}",
                    "objective": "Execute real deterministic local inspection",
                    "owner_role_id": self.roles[slug],
                    "reviewer_role_id": self.roles[rev_slug],
                    "acceptance_criteria": "Deterministic report produced",
                },
                actor="sirfaraz",
            )
            c, run, _ = self.harness.request(
                "POST", f"/api/v1/work-items/{wi['id']}/runs", {"execution_mode": "deterministic_local"}, actor="sirfaraz"
            )
            self.assertEqual(c, 201)
            self.assertEqual(run["execution_mode"], "deterministic_local")
            self.assertEqual(run["status"], "submitted")
            self.assertIn("NON-LLM", run["output"]["execution_disclaimer"])

        # Test Mock Timeout -> Retry -> Escalation to Sirfaraz -> Blocked
        _, wi_mock, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Timeout Recovery Drill",
                "objective": "Verify timeout, retry, and escalation handling",
                "owner_role_id": self.roles["rocket-raccoon"],
                "reviewer_role_id": self.roles["daredevil"],
                "acceptance_criteria": "Escalation blocks item and alerts inbox",
            },
            actor="sirfaraz",
        )
        _, run_to, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi_mock['id']}/runs",
            {"execution_mode": "mock_demo", "simulate_outcome": "timeout"},
            actor="sirfaraz",
        )
        self.assertEqual(run_to["status"], "timed_out")
        self.assertIn("MOCK", run_to["output"]["execution_disclaimer"])

        _, esc, _ = self.harness.request(
            "POST",
            f"/api/v1/specialist-runs/{run_to['id']}/escalate",
            {"action": "escalate", "notes": "Timed out twice; escalating to Sirfaraz."},
            actor="sirfaraz",
        )
        self.assertEqual(esc["status"], "escalated")

        # External OpenAI-compatible adapter MUST fail cleanly when disabled ($0.00 guard)
        _, run_llm, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi_mock['id']}/runs",
            {"execution_mode": "openai_compatible"},
            actor="sirfaraz",
        )
        self.assertEqual(run_llm["status"], "failed")
        self.assertIn("DISABLED", run_llm["failure_reason"])


if __name__ == "__main__":
    unittest.main()
