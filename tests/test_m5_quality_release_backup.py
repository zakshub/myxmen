"""Milestone 5 Tests: Quality Gates, Honest Verifications, 6-Blocker Release Gate, Handover Closure, Export, Backup & Restore."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.helpers import TestServerHarness


class TestM5QualityReleaseBackup(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="myxmen_m5_")
        self.harness = TestServerHarness(Path(self._tmp.name))
        self.harness.start()
        _, org, _ = self.harness.request("GET", "/api/v1/organization")
        self.roles = {r["slug"]: r["id"] for r in org["roles"]}
        _, proj, _ = self.harness.request(
            "POST",
            "/api/v1/projects",
            {
                "work_type": "project",
                "title": "Release & Backup Verification Project",
                "problem_statement": "Need strict release gates and safe local backup/restore.",
                "desired_outcome": "Zero unverified releases and verified local disaster recovery.",
                "scope_summary": "Full QA, security, release, handover, and export.",
                "exclusions": "Cloud deployment.",
            },
            actor="zak",
        )
        self.pid = proj["id"]

    def tearDown(self) -> None:
        self.harness.stop()
        self._tmp.cleanup()

    def test_release_blockers_enforcement_and_full_handover_closure(self) -> None:
        # 1. Add a work item and attempt self-verification -> MUST fail 403
        _, wi, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/work-items",
            {
                "title": "Build Core Feature",
                "objective": "Implement release candidate",
                "owner_role_id": self.roles["vision"],
                "reviewer_role_id": self.roles["daredevil"],
                "acceptance_criteria": "Passes automated tests",
            },
            actor="sirfaraz",
        )
        c_selfv, _, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/verifications",
            {
                "work_item_id": wi["id"],
                "category": "functional_test",
                "title": "Self Test",
                "verifier_role_id": self.roles["vision"],
                "outcome": "passed",
                "evidence_summary": "Trying to verify own work",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_selfv, 403)

        # 2. Record a high security risk & a 'not_run' check -> prepare release -> MUST be BLOCKED
        _, sec_risk, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/risks",
            {
                "description": "Unresolved test security finding",
                "category": "security_privacy",
                "likelihood": "medium",
                "impact": "high",
                "mitigation": "Patch before release",
                "owner_role_id": self.roles["winter-soldier"],
            },
            actor="sirfaraz",
        )
        c_rel1, rel1, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/releases",
            {
                "version": "v1.0.0",
                "title": "First Release",
                "package_inventory": "MYXMEN core app + docs",
                "rollback_plan": "Stop server and run ./scripts/restore.sh <pre-release-backup.db>",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_rel1, 201)
        self.assertEqual(rel1["status"], "blocked")
        blocker_rules = {b["rule"] for b in rel1["blockers"]}
        self.assertIn("no_verification_checks", blocker_rules)
        self.assertIn("unresolved_security_risk", blocker_rules)
        self.assertIn("missing_release_approval", blocker_rules)

        # Attempting to execute blocked release fails with 409
        c_exec_fail, _, _ = self.harness.request(
            "POST", f"/api/v1/releases/{rel1['id']}/execute", {"reason": "Force release"}, actor="zak"
        )
        self.assertEqual(c_exec_fail, 409)

        # 3. Resolve every single release blocker cleanly!
        # a) Record passing independent verification & artifact
        self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/verifications",
            {
                "work_item_id": wi["id"],
                "category": "functional_test",
                "title": "Independent Functional Suite",
                "verifier_role_id": self.roles["daredevil"],
                "outcome": "passed",
                "evidence_summary": "All functional tests passed cleanly.",
            },
            actor="sirfaraz",
        )
        self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/artifacts",
            {
                "work_item_id": wi["id"],
                "title": "Test Evidence Log",
                "artifact_type": "verification_report",
                "content": "100% test pass output",
            },
            actor="sirfaraz",
        )
        # b) Close security risk (Sirfaraz cannot accept high-impact risk, Zak can accept or close)
        c_rforbid, _, _ = self.harness.request(
            "PATCH", f"/api/v1/risks/{sec_risk['id']}", {"status": "accepted", "reason": "Bypass"}, actor="sirfaraz"
        )
        self.assertEqual(c_rforbid, 403)
        self.harness.request(
            "PATCH", f"/api/v1/risks/{sec_risk['id']}", {"status": "closed", "reason": "Security patch verified."}, actor="zak"
        )
        # c) Request & approve production_release approval as Zak
        _, apr, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/approvals",
            {
                "approval_type": "production_release",
                "title": "Authorize v1.0.0 Release",
                "what_is_needed": "Production release sign-off",
                "why_now": "All tests passed and security risk closed",
                "options_summary": "Release v1.0.0 or defer",
                "tradeoffs": "Immediate value vs extra soak time",
                "supporting_evidence": "Daredevil independent test pass + rollback plan",
                "delay_impact": "Delays handover",
                "option_risks": "Low; verified SQLite backup rollback ready",
                "exact_authorization": "Execute release v1.0.0",
                "required_tier": "OWNER",
            },
            actor="sirfaraz",
        )
        self.harness.request(
            "POST", f"/api/v1/approvals/{apr['id']}/resolve", {"action": "approve", "notes": "Authorized by Zak"}, actor="zak"
        )

        # Execute release as Zak -> SUCCEEDS!
        c_exec_ok, rel_done, _ = self.harness.request(
            "POST", f"/api/v1/releases/{rel1['id']}/execute", {"reason": "All 6 blockers clear"}, actor="zak"
        )
        self.assertEqual(c_exec_ok, 200)
        self.assertEqual(rel_done["status"], "released")

        # 4. Closure blocked before Handover dossier exists
        c_noclose, _, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/handover/accept",
            {"acceptance_status": "accepted", "acceptance_notes": "Closing without handover"},
            actor="zak",
        )
        self.assertEqual(c_noclose, 409)

        # Save Handover Dossier & Zak accepts closure
        c_ho, _, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/handover",
            {
                "release_id": rel1["id"],
                "deliverable_inventory": "MYXMEN app, scripts, docs, automated tests",
                "operator_instructions": "Run ./scripts/myxmen.sh start",
                "verification_summary": "All unit, integration, and release checks passed.",
                "known_limitations": "Physical Pixel 7 Pro manual run pending owner verification; external comms stubbed.",
            },
            actor="sirfaraz",
        )
        self.assertEqual(c_ho, 201)

        c_acc, ho_done, _ = self.harness.request(
            "POST",
            f"/api/v1/projects/{self.pid}/handover/accept",
            {"acceptance_status": "accepted", "acceptance_notes": "Accepted by Zak."},
            actor="zak",
        )
        self.assertEqual(c_acc, 200)
        self.assertEqual(ho_done["acceptance_status"], "accepted")

        # Verify JSON & Markdown exports work cleanly
        c_ej, exp_json, _ = self.harness.request("GET", f"/api/v1/projects/{self.pid}/export?format=json")
        self.assertEqual(c_ej, 200)
        self.assertEqual(exp_json["export_schema"], "myxmen.project.export.v1")
        self.assertIsNotNone(exp_json["handover"])

        c_em, exp_md, _ = self.harness.request("GET", f"/api/v1/projects/{self.pid}/export?format=markdown")
        self.assertEqual(c_em, 200)
        self.assertIn("MYXMEN Delivery Dossier", exp_md)
        self.assertIn("Known Limitations", exp_md)

    def test_hot_backup_verified_restore_and_demo_data_isolation(self) -> None:
        # Create verified backup containing only our 1 live project
        c_bak, bak, _ = self.harness.request("POST", "/api/v1/system/backups", {"label": "before_mutation"}, actor="zak")
        self.assertEqual(c_bak, 201)
        self.assertEqual(len(bak["sha256"]), 64)

        # Seed demo data (+2 demo projects -> total 3 projects)
        c_seed, _, _ = self.harness.request("POST", "/api/v1/system/demo/seed", {}, actor="sirfaraz")
        self.assertEqual(c_seed, 201)
        _, p_after_seed, _ = self.harness.request("GET", "/api/v1/projects")
        self.assertEqual(len(p_after_seed["projects"]), 3)

        # Clear ONLY demo data -> live project survives!
        c_clr, clr, _ = self.harness.request("POST", "/api/v1/system/demo/clear", {}, actor="zak")
        self.assertEqual(c_clr, 200)
        self.assertEqual(clr["removed_count"], 2)
        _, p_after_clr, _ = self.harness.request("GET", "/api/v1/projects")
        self.assertEqual(len(p_after_clr["projects"]), 1)

        # Add a temporary project, then restore from pre-mutation backup -> temp project disappears cleanly!
        self.harness.request(
            "POST",
            "/api/v1/projects",
            {"title": "Temp Unsaved Project", "problem_statement": "Temp", "desired_outcome": "Will be rolled back"},
            actor="zak",
        )
        _, p_before_restore, _ = self.harness.request("GET", "/api/v1/projects")
        self.assertEqual(len(p_before_restore["projects"]), 2)

        # Sirfaraz cannot restore DB (Zak-only)
        c_rforb, _, _ = self.harness.request("POST", "/api/v1/system/restore", {"filename": bak["filename"]}, actor="sirfaraz")
        self.assertEqual(c_rforb, 403)

        c_rest, rest, _ = self.harness.request("POST", "/api/v1/system/restore", {"filename": bak["filename"]}, actor="zak")
        self.assertEqual(c_rest, 200)
        self.assertIsNotNone(rest["pre_restore_snapshot"])

        _, p_after_restore, _ = self.harness.request("GET", "/api/v1/projects")
        self.assertEqual(len(p_after_restore["projects"]), 1)
        self.assertEqual(p_after_restore["projects"][0]["id"], self.pid)

        # Doctor diagnostics pass
        c_doc, doc, _ = self.harness.request("GET", "/api/v1/system/doctor")
        self.assertEqual(c_doc, 200)
        self.assertTrue(doc["ok"])


if __name__ == "__main__":
    unittest.main()
