"""Milestone 2 Tests: Core Company Operations, Dependencies, Controlled Statuses, Decisions & Approvals."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.helpers import TestServerHarness


class TestM2CoreOperations(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="myxmen_m2_")
        self.harness = TestServerHarness(Path(self._tmp.name))
        self.harness.start()
        _, org, _ = self.harness.request("GET", "/api/v1/organization")
        self.roles = {r["slug"]: r["id"] for r in org["roles"]}

        _, proj, _ = self.harness.request(
            "POST",
            "/api/v1/projects",
            {
                "work_type": "project",
                "title": "Core Lifecycle Verification Project",
                "problem_statement": "Manual workflows lose decisions and task dependencies.",
                "desired_outcome": "Full traceable lifecycle from intake to approved plan.",
                "scope_summary": "Requirements, milestones, tasks, decisions, approvals.",
                "exclusions": "External CRM integration.",
            },
            actor="zak",
        )
        self.pid = proj["id"]

    def tearDown(self) -> None:
        self.harness.stop()
        self._tmp.cleanup()

    def test_requirements_assumptions_evidence_and_milestones(self) -> None:
        c1, req, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/requirements",
            {
                "req_type": "functional",
                "title": "Traceable Requirements",
                "description": "Every requirement must carry acceptance criteria.",
                "acceptance_criteria": "Stored with unique REQ code and testable criteria.",
                "priority": "high",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c1, 201)
        self.assertEqual(req["code"], "REQ-001")

        c2, assump, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/assumptions",
            {
                "statement": "SQLite WAL handles concurrent local browser tabs.",
                "confidence": "high",
                "owner_role_id": self.roles["vision"],
            },
            actor="sirfaraz",
        )
        self.assertEqual(c2, 201)
        c3, upd, _ = self.harness.request(
            "PATCH", f"/api/v1/assumptions/{assump['id']}", {"status": "validated", "resolution_notes": "Confirmed via tests."}
        )
        self.assertEqual(c3, 200)
        self.assertEqual(upd["status"], "validated")

        c4, ev, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/evidence",
            {
                "title": "SQLite WAL Concurrency Doc",
                "epistemic_type": "verified_fact",
                "summary": "SQLite WAL permits concurrent readers and serialized immediate writers.",
                "source_reference": "SQLite Official WAL Spec",
            },
        )
        self.assertEqual(c4, 201)
        self.assertEqual(ev["epistemic_type"], "verified_fact")

        c5, ms, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/milestones",
            {"title": "Milestone 1: Plan", "exit_criteria": "All baseline tasks approved."},
            actor="sirfaraz",
        )
        self.assertEqual(c5, 201)
        self.assertEqual(ms["code"], "M1")

    def test_dependency_cycle_prevention_and_controlled_status_rules(self) -> None:
        _, wi1, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Foundation Task A",
                "objective": "Establish base model.",
                "owner_role_id": self.roles["vision"],
                "reviewer_role_id": self.roles["daredevil"],
                "status": "Ready",
                "acceptance_criteria": "Base model unit tests pass.",
            },
            actor="sirfaraz",
        )
        _, wi2, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Dependent Task B",
                "objective": "Depends on Task A.",
                "owner_role_id": self.roles["spider-man"],
                "reviewer_role_id": self.roles["daredevil"],
                "status": "Ready",
                "acceptance_criteria": "UI wired to Task A API.",
                "depends_on_ids": [wi1["id"]],
            },
            actor="sirfaraz",
        )

        # Adding circular dependency wi1 -> wi2 MUST fail with 409
        c_cyc, _, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi1['id']}/dependencies",
            {"depends_on_item_id": wi2["id"]},
            actor="sirfaraz",
        )
        self.assertEqual(c_cyc, 409)

        # Starting Task B before Task A is Verified MUST fail
        c_block, _, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi2['id']}/transition",
            {"status": "In Progress", "reason": "Trying to jump ahead of dependency"},
            actor="sirfaraz",
        )
        self.assertEqual(c_block, 409)

        # Status change without mandatory reason MUST fail
        c_noreason, _, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi1['id']}/transition",
            {"status": "In Progress", "reason": ""},
            actor="sirfaraz",
        )
        self.assertEqual(c_noreason, 422)

        # Transition wi1: Ready -> In Progress -> In Review -> Verified without evidence fails, WITH evidence succeeds
        self.assertEqual(
            self.harness.request("POST", f"/api/v1/work-items/{wi1['id']}/transition", {"status": "In Progress", "reason": "Started work"}, actor="sirfaraz")[0],
            200,
        )
        self.assertEqual(
            self.harness.request("POST", f"/api/v1/work-items/{wi1['id']}/transition", {"status": "In Review", "reason": "Ready for QA"}, actor="sirfaraz")[0],
            200,
        )
        c_noev, _, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi1['id']}/transition",
            {"status": "Verified", "reason": "Claiming done without evidence"},
            actor="sirfaraz",
        )
        self.assertEqual(c_noev, 422)

        c_ok, _, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi1['id']}/transition",
            {"status": "Verified", "reason": "Daredevil verified tests", "evidence_summary": "All 12 unit tests passed."},
            actor="sirfaraz",
        )
        self.assertEqual(c_ok, 200)

        # Now Task B can start!
        c_b_start, _, _ = self.harness.request(
            "POST",
            f"/api/v1/work-items/{wi2['id']}/transition",
            {"status": "In Progress", "reason": "Task A verified; unblocked."},
            actor="sirfaraz",
        )
        self.assertEqual(c_b_start, 200)

    def test_decisions_supersede_chain_and_zak_approval_authority(self) -> None:
        _, dec1, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/decisions",
            {
                "decision_class": "major_scope_change",
                "statement": "Defer billing module to Phase 2.",
                "context": "Avoid external payment provider complexity in pilot.",
                "options": ["Defer billing", "Include billing now"],
                "recommendation": "Defer billing",
            },
            actor="sirfaraz",
        )
        # Sirfaraz CANNOT approve an OWNER-class decision
        c_forbid, _, _ = self.harness.request(
            "POST",
            f"/api/v1/decisions/{dec1['id']}/resolve",
            {"status": "approved", "rationale": "Sirfaraz trying to override Zak"},
            actor="sirfaraz",
        )
        self.assertEqual(c_forbid, 403)

        # Create 8-point decision-ready approval request
        c_apr, apr, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/approvals",
            {
                "decision_id": dec1["id"],
                "approval_type": "project_baseline",
                "title": "Approve Phase 1 Baseline",
                "what_is_needed": "Baseline scope commitment",
                "why_now": "Planning complete",
                "options_summary": "Defer billing vs build now",
                "tradeoffs": "Faster pilot vs delayed billing",
                "supporting_evidence": "Requirements & discovery audit",
                "delay_impact": "Engineering blocked",
                "option_risks": "Low risk if exclusions clear",
                "exact_authorization": "Commit Phase 1 scope",
                "required_tier": "OWNER",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_apr, 201)

        # Sirfaraz CANNOT approve OWNER approval
        c_apr_forbid, _, _ = self.harness.request(
            "POST",
            f"/api/v1/approvals/{apr['id']}/resolve",
            {"action": "approve", "notes": "Unauthorized attempt"},
            actor="sirfaraz",
        )
        self.assertEqual(c_apr_forbid, 403)

        # Zak approves cleanly, updating both approval and linked decision
        c_apr_ok, apr_done, _ = self.harness.request(
            "POST",
            f"/api/v1/approvals/{apr['id']}/resolve",
            {"action": "approve", "notes": "Approved by Zak for focused pilot."},
            actor="zak",
        )
        self.assertEqual(c_apr_ok, 200)
        self.assertEqual(apr_done["status"], "approved")

        # Superseding decision preserves previous decision history rather than overwriting
        c_sup, dec2, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/decisions",
            {
                "decision_class": "major_scope_change",
                "statement": "Keep billing deferred and add CSV export in Phase 1.",
                "context": "Owner requested portable exports.",
                "supersedes_decision_id": dec1["id"],
            },
            actor="zak",
        )
        self.assertEqual(c_sup, 201)
        _, ws, _ = self.harness.request("GET", f"/api/v1/projects/{self.pid}")
        dec_map = {d["id"]: d for d in ws["decisions"]}
        self.assertEqual(dec_map[dec1["id"]]["status"], "superseded")
        self.assertEqual(dec_map[dec2["id"]]["supersedes_decision_id"], dec1["id"])


if __name__ == "__main__":
    unittest.main()
