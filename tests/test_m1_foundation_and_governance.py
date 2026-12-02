"""Milestone 1 Tests: Foundation, Persistence Across Restart, Auth/PIN Safety, and Authority Hierarchy."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from myxmen.config import load_settings
from myxmen.errors import ConfigurationError
from tests.helpers import TestServerHarness


class TestM1FoundationAndGovernance(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="myxmen_m1_")
        self.tmpdir = Path(self._tmp.name)
        self.harness = TestServerHarness(self.tmpdir)
        self.harness.start()

    def tearDown(self) -> None:
        self.harness.stop()
        self._tmp.cleanup()

    def test_health_and_canonical_33_role_organization(self) -> None:
        code, health, _ = self.harness.request("GET", "/api/v1/health")
        self.assertEqual(code, 200)
        self.assertTrue(health["ok"])
        self.assertFalse(health["llm_enabled"])

        code, org, _ = self.harness.request("GET", "/api/v1/organization")
        self.assertEqual(code, 200)
        self.assertEqual(len(org["departments"]), 8)
        self.assertEqual(len(org["roles"]), 33)
        self.assertEqual(org["owner"]["display_name"], "Zak")
        self.assertEqual(org["commander"]["display_name"], "Sirfaraz")
        self.assertEqual(org["commander"]["marvel_identity"], "Nick Fury")

        # Verify all specialist & oversight roles report strictly to Sirfaraz
        commander_id = org["commander"]["id"]
        for role in org["roles"]:
            if role["role_tier"] in {"SPECIALIST", "OVERSIGHT"}:
                self.assertEqual(role["reports_to_role_id"], commander_id, f"{role['slug']} must report to Sirfaraz")

    def test_prevent_parallel_commander_or_hierarchy_bypass(self) -> None:
        # Attempt to create a second commander must be rejected with HTTP 403
        code, resp, _ = self.harness.request(
            "POST",
            "/api/v1/roles",
            {
                "slug": "shadow-commander",
                "display_name": "Shadow Commander",
                "role_title": "Parallel Executive",
                "role_tier": "COMMANDER",
                "responsibilities": "Competing command chain",
            },
            actor="zak",
        )
        self.assertEqual(code, 403)
        self.assertEqual(resp["error"]["code"], "AUTHORITY_VIOLATION")

        # Attempt to create specialist reporting to someone other than Sirfaraz must fail
        code2, resp2, _ = self.harness.request(
            "POST",
            "/api/v1/roles",
            {
                "slug": "rogue-specialist",
                "display_name": "Rogue Specialist",
                "role_title": "Independent",
                "role_tier": "SPECIALIST",
                "reports_to_slug": "captain-america",
                "responsibilities": "Bypasses Sirfaraz",
            },
            actor="sirfaraz",
        )
        self.assertEqual(code2, 403)
        self.assertEqual(resp2["error"]["code"], "AUTHORITY_VIOLATION")

    def test_persistence_across_full_server_restart(self) -> None:
        code, created, _ = self.harness.request(
            "POST",
            "/api/v1/projects",
            {
                "work_type": "project",
                "title": "Persistent Restart Verification Project",
                "problem_statement": "Must survive complete server process shutdown and restart.",
                "desired_outcome": "SQLite WAL retains project and audit history across restarts.",
            },
            actor="zak",
        )
        self.assertEqual(code, 201)
        pid = created["id"]

        # Full server stop and clean restart pointing to same DB file
        self.harness.stop()
        restarted = TestServerHarness(self.tmpdir)
        restarted.start()
        try:
            code2, ws, _ = restarted.request("GET", f"/api/v1/projects/{pid}")
            self.assertEqual(code2, 200)
            self.assertEqual(ws["project"]["title"], "Persistent Restart Verification Project")
            self.assertEqual(len(ws["quality_gates"]), 7)
            self.assertGreaterEqual(len(ws["audit_events"]), 1)

            code3, audit, _ = restarted.request("GET", "/api/v1/audit")
            self.assertEqual(code3, 200)
            self.assertTrue(audit["integrity"]["valid"])
        finally:
            restarted.stop()

    def test_lan_bind_fails_closed_without_pin_and_enforces_auth_with_pin(self) -> None:
        # Non-loopback host without PIN MUST fail closed
        unsafe_settings = load_settings(
            env_override={"MYXMEN_HOST": "0.0.0.0", "MYXMEN_OWNER_PIN": "short"}
        )
        with self.assertRaises(ConfigurationError):
            unsafe_settings.validate_network_safety()

        # PIN-protected server rejects unauthenticated requests with 401, unlocks via login cookie
        with tempfile.TemporaryDirectory(prefix="myxmen_pin_") as pdir:
            pin_harness = TestServerHarness(
                Path(pdir),
                env_extra={"MYXMEN_OWNER_PIN": "strong-owner-pin-99"},
            )
            pin_harness.start()
            try:
                c1, _, _ = pin_harness.request("GET", "/api/v1/projects")
                self.assertEqual(c1, 401)

                c2, _, _ = pin_harness.request("POST", "/api/v1/session/login", {"pin": "wrong-pin"})
                self.assertEqual(c2, 401)

                c3, login_body, resp_headers = pin_harness.request(
                    "POST", "/api/v1/session/login", {"pin": "strong-owner-pin-99", "actor": "zak"}
                )
                self.assertEqual(c3, 200)
                self.assertTrue(login_body["authenticated"])
                cookie_val = resp_headers.get("Set-Cookie", "").split(";")[0]

                c4, projs, _ = pin_harness.request(
                    "GET", "/api/v1/projects", headers={"Cookie": cookie_val}
                )
                self.assertEqual(c4, 200)
                self.assertIn("projects", projs)
            finally:
                pin_harness.stop()


if __name__ == "__main__":
    unittest.main()
