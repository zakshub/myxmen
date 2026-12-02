"""Milestone 4 Tests: Human Collaboration, Meetings, Decision Confirmation, Action Conversion, and Owner Pause/Stop."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.helpers import TestServerHarness


class TestM4HumanCollaboration(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="myxmen_m4_")
        self.harness = TestServerHarness(Path(self._tmp.name))
        self.harness.start()
        _, org, _ = self.harness.request("GET", "/api/v1/organization")
        self.roles = {r["slug"]: r["id"] for r in org["roles"]}
        _, proj, _ = self.harness.request(
            "POST",
            "/api/v1/projects",
            {
                "work_type": "project",
                "title": "Human Collaboration Pilot",
                "problem_statement": "Need structured meetings and real owner stop controls.",
                "desired_outcome": "Confirmed decisions convert directly into tracked work items.",
            },
            actor="zak",
        )
        self.pid = proj["id"]

    def tearDown(self) -> None:
        self.harness.stop()
        self._tmp.cleanup()

    def test_meeting_lifecycle_confirmation_and_action_conversion(self) -> None:
        # Invalid justification rejected
        c_bad, _, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/meetings",
            {"title": "Pointless Standup", "justification_type": "habit", "purpose": "Chat", "agenda": "None"},
            actor="sirfaraz",
        )
        self.assertEqual(c_bad, 422)

        # Schedule justified meeting
        c_ok, mtg, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/meetings",
            {
                "title": "Architecture & Risk Alignment",
                "justification_type": "high_impact_decision",
                "purpose": "Confirm local SQLite WAL and rollback design.",
                "agenda": "1. Review ADR-001\n2. Confirm backup frequency",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_ok, 201)
        self.assertEqual(mtg["status"], "scheduled")

        # Record notes and objections
        c_notes, mtg2, _ = self.harness.request(
            "POST",
            f"/api/v1/meetings/{mtg['id']}/notes",
            {
                "notes_provenance": "human_notes",
                "discussion_summary": "Agreed on zero-dependency Python stdlib SQLite WAL.",
                "decisions_summary": "Adopt ADR-001 and add pre-restore safety backups.",
                "risks_objections": "Physical Pixel 7 Pro verification must remain honestly flagged for manual run.",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_notes, 200)
        self.assertEqual(mtg2["status"], "held")

        # Sirfaraz CANNOT confirm material meeting decisions (Zak-reserved)
        c_forbid, _, _ = self.harness.request(
            "POST",
            f"/api/v1/meetings/{mtg['id']}/confirm",
            {"confirmation_notes": "Trying without owner"},
            actor="sirfaraz",
        )
        self.assertEqual(c_forbid, 403)

        # Zak confirms decisions
        c_conf, mtg3, _ = self.harness.request(
            "POST",
            f"/api/v1/meetings/{mtg['id']}/confirm",
            {"confirmation_notes": "Zak confirmed decisions and risk disclosures."},
            actor="zak",
        )
        self.assertEqual(c_conf, 200)
        self.assertEqual(mtg3["status"], "confirmed")
        self.assertEqual(mtg3["notes_provenance"], "participant_confirmed_minutes")

        # Add accountable action item & convert directly into assigned work item
        c_act, mtg4, _ = self.harness.request(
            "POST",
            f"/api/v1/meetings/{mtg['id']}/actions",
            {
                "title": "Implement Pre-Restore Safety Backup",
                "description": "Always snapshot live DB before restoring.",
                "owner_role_id": self.roles["war-machine"],
                "due_date": "2026-12-20",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_act, 201)
        action_id = mtg4["actions"][0]["id"]

        c_conv, conv, _ = self.harness.request(
            "POST",
            f"/api/v1/meeting-actions/{action_id}/convert",
            {"reviewer_role_id": self.roles["daredevil"]},
            actor="sirfaraz",
        )
        self.assertEqual(c_conv, 201)
        self.assertEqual(conv["work_item"]["title"], "Implement Pre-Restore Safety Backup")
        self.assertEqual(conv["meeting"]["actions"][0]["status"], "converted")

    def test_owner_pause_stop_resume_blocks_and_unblocks_work(self) -> None:
        # Sirfaraz cannot invoke Owner Pause
        c_forbid, _, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/control",
            {"control": "paused", "reason": "Unauthorized pause"},
            actor="sirfaraz",
        )
        self.assertEqual(c_forbid, 403)

        # Zak pauses project
        c_pause, paused, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/control",
            {"control": "paused", "reason": "Holding pending client clarification"},
            actor="zak",
        )
        self.assertEqual(c_pause, 200)
        self.assertEqual(paused["operational_control"], "paused")

        # Attempting to create work item while paused MUST fail with 409 GOVERNANCE_BLOCKED
        c_blocked, err_body, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Should Be Blocked While Paused",
                "objective": "Test halt gate",
                "owner_role_id": self.roles["vision"],
                "acceptance_criteria": "Blocked",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_blocked, 409)
        self.assertEqual(err_body["error"]["code"], "GOVERNANCE_BLOCKED")

        # Zak resumes project -> operations work again
        c_res, resumed, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/control",
            {"control": "active", "reason": "Clarification received; resume delivery"},
            actor="zak",
        )
        self.assertEqual(c_res, 200)
        self.assertEqual(resumed["operational_control"], "active")

        c_wi, _, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Allowed After Resume",
                "objective": "Resume execution cleanly",
                "owner_role_id": self.roles["vision"],
                "acceptance_criteria": "Created cleanly",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_wi, 201)

    def test_comms_adapters_honest_pending_status(self) -> None:
        code, collab, _ = self.harness.request("GET", "/api/v1/collaboration")
        self.assertEqual(code, 200)
        by_id = {a["id"]: a for a in collab["adapters"]}
        self.assertEqual(by_id["local_inbox"]["status"], "active")
        for external in ("whatsapp_business", "microsoft_teams", "email_smtp"):
            self.assertEqual(by_id[external]["status"], "pending_authorization")
            self.assertFalse(by_id[external]["supports_live_send"])


if __name__ == "__main__":
    unittest.main()
