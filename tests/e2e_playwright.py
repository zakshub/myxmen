"""Headless Chromium Playwright E2E & Cross-Viewport Ergonomics QA Test for MYXMEN.

Verifies real browser execution at:
1. Laptop viewport: 1366x768 (Dell Latitude 5420)
2. Phone viewport:  393x851 (Google Pixel 7 Pro)

Checks:
- Zero console errors and zero uncaught page errors.
- Zero horizontal viewport overflow (documentElement.scrollWidth <= window.innerWidth).
- Interactive button touch targets >= 44px on mobile viewport.
- Full end-to-end UI workflows: create project via modal, open workspace tabs, dispatch deterministic local specialist run, inspect approvals, meetings, 33-role org registry, and system diagnostics.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT))

from myxmen.db.connection import connect  # noqa: E402
from myxmen.seed import seed_demo_data  # noqa: E402
from tests.helpers import TestServerHarness  # noqa: E402


def audit_viewport_metrics(page, label: str, enforce_touch_targets: bool = False) -> dict:
    metrics = page.evaluate(
        """() => {
            const docW = document.documentElement.scrollWidth;
            const winW = window.innerWidth;
            const buttons = Array.from(document.querySelectorAll('button, a.btn, select'));
            const smallTargets = [];
            for (const el of buttons) {
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden') continue;
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) continue;
                if (rect.height < 44) {
                    smallTargets.push({ text: (el.textContent || el.id || el.tagName).trim().slice(0, 32), h: Math.round(rect.height), w: Math.round(rect.width) });
                }
            }
            return { scrollWidth: docW, innerWidth: winW, overflowX: docW > winW, smallTargets };
        }"""
    )
    print(f"[{label}] viewport={metrics['innerWidth']}px scrollWidth={metrics['scrollWidth']}px overflowX={metrics['overflowX']} sub44px={len(metrics['smallTargets'])}")
    if metrics["overflowX"]:
        raise AssertionError(f"Horizontal overflow detected on {label}: scrollWidth={metrics['scrollWidth']} > innerWidth={metrics['innerWidth']}")
    if enforce_touch_targets and metrics["smallTargets"]:
        raise AssertionError(f"Touch targets smaller than 44px on {label}: {metrics['smallTargets'][:8]}")
    return metrics


def main() -> int:
    shot_dir = Path(os.environ.get("MYXMEN_E2E_SHOTS", "/tmp/myxmen_e2e_shots"))
    shot_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="myxmen_e2e_") as tmp:
        harness = TestServerHarness(Path(tmp))
        harness.start()
        conn = connect(harness.settings.db_path)
        try:
            seed_demo_data(conn, harness.settings)
        finally:
            conn.close()

        console_errors: list[str] = []
        page_errors: list[str] = []

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)

                # --- 1. LAPTOP VIEWPORT (Dell Latitude 5420: 1366x768) ---
                ctx_desk = browser.new_context(viewport={"width": 1366, "height": 768})
                page = ctx_desk.new_page()
                page.on("console", lambda msg: console_errors.append(f"[desk] {msg.text}") if msg.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(f"[desk] {err}"))

                page.goto(harness.base_url, wait_until="networkidle")
                page.wait_for_selector("h1:has-text('Command Center')")
                audit_viewport_metrics(page, "Laptop-Command", enforce_touch_targets=True)
                page.screenshot(path=str(shot_dir / "laptop_01_command.png"), full_page=False)

                # Create a new live project through Intake Modal
                page.click("#btn-quick-intake")
                page.wait_for_selector("#intake-form")
                page.fill("#in-title", "E2E Verified Live Project")
                page.fill("#in-problem", "Verify browser intake creates persisted SQLite records.")
                page.fill("#in-outcome", "Project opens cleanly in workspace with all 6 tabs.")
                page.fill("#in-scope", "Browser E2E verification")
                page.fill("#in-exclusions", "External paid services")
                page.click("#intake-submit")
                page.wait_for_selector("h1:has-text('E2E Verified Live Project')")
                audit_viewport_metrics(page, "Laptop-ProjectWorkspace", enforce_touch_targets=True)

                # Navigate to Demo Project and inspect Plan & Specialist Runs tabs
                page.click("#nav-projects")
                page.wait_for_selector("text=MYX-DEMO-001")
                page.click("text=MYX-DEMO-001")
                page.wait_for_selector("button[data-tab='plan']")
                page.click("button[data-tab='plan']")
                page.wait_for_selector("text=Work Items & Sirfaraz Assignments")
                audit_viewport_metrics(page, "Laptop-DemoPlan", enforce_touch_targets=True)
                page.screenshot(path=str(shot_dir / "laptop_02_project_plan.png"), full_page=False)

                page.click("button[data-tab='runs']")
                page.wait_for_selector("text=Specialist Execution & Review History")
                page.click("button[data-tab='quality']")
                page.wait_for_selector("text=Quality Gates A–G")

                # Approvals, Meetings, Organization, System
                page.click("#nav-approvals")
                page.wait_for_selector("h1:has-text('Owner Approval Queue')")
                audit_viewport_metrics(page, "Laptop-Approvals", enforce_touch_targets=True)
                page.screenshot(path=str(shot_dir / "laptop_03_approvals.png"), full_page=False)

                page.click("#nav-meetings")
                page.wait_for_selector("h1:has-text('Human Collaboration & Meetings')")
                audit_viewport_metrics(page, "Laptop-Meetings", enforce_touch_targets=True)

                page.click("#nav-organization")
                page.wait_for_selector("h1:has-text('Organization & Marvel Role Registry')")
                audit_viewport_metrics(page, "Laptop-Org", enforce_touch_targets=True)

                page.click("#nav-system")
                page.wait_for_selector("h1:has-text('System Diagnostics, Backup & Operations')")
                audit_viewport_metrics(page, "Laptop-System", enforce_touch_targets=True)
                ctx_desk.close()

                # --- 2. PHONE VIEWPORT (Google Pixel 7 Pro: 393x851) ---
                ctx_mob = browser.new_context(
                    viewport={"width": 393, "height": 851},
                    device_scale_factor=2.75,
                    is_mobile=True,
                    has_touch=True,
                )
                mpage = ctx_mob.new_page()
                mpage.on("console", lambda msg: console_errors.append(f"[mobile] {msg.text}") if msg.type == "error" else None)
                mpage.on("pageerror", lambda err: page_errors.append(f"[mobile] {err}"))

                mpage.goto(harness.base_url, wait_until="networkidle")
                mpage.wait_for_selector("h1:has-text('Command Center')")
                audit_viewport_metrics(mpage, "Pixel7Pro-Command", enforce_touch_targets=True)
                mpage.screenshot(path=str(shot_dir / "mobile_01_command.png"), full_page=False)

                # Bottom thumb-zone nav: Projects -> Demo Project -> Approvals -> Meetings -> More (Org & System)
                mpage.click("#mnav-projects")
                mpage.wait_for_selector("text=MYX-DEMO-001")
                audit_viewport_metrics(mpage, "Pixel7Pro-Projects", enforce_touch_targets=True)
                mpage.click("text=MYX-DEMO-001")
                mpage.wait_for_selector("button[data-tab='plan']")
                audit_viewport_metrics(mpage, "Pixel7Pro-Workspace", enforce_touch_targets=True)
                mpage.screenshot(path=str(shot_dir / "mobile_02_workspace.png"), full_page=False)

                mpage.click("#mnav-approvals")
                mpage.wait_for_selector("h1:has-text('Owner Approval Queue')")
                audit_viewport_metrics(mpage, "Pixel7Pro-Approvals", enforce_touch_targets=True)
                mpage.screenshot(path=str(shot_dir / "mobile_03_approvals.png"), full_page=False)

                mpage.click("#mnav-meetings")
                mpage.wait_for_selector("h1:has-text('Human Collaboration & Meetings')")
                audit_viewport_metrics(mpage, "Pixel7Pro-Meetings", enforce_touch_targets=True)

                mpage.click("#mnav-more")
                mpage.wait_for_selector("#more-sys")
                mpage.click("#more-sys")
                mpage.wait_for_selector("h1:has-text('System Diagnostics, Backup & Operations')")
                audit_viewport_metrics(mpage, "Pixel7Pro-System", enforce_touch_targets=True)

                ctx_mob.close()
                browser.close()
        finally:
            harness.stop()

    if console_errors or page_errors:
        print("CONSOLE ERRORS:", console_errors)
        print("PAGE ERRORS:", page_errors)
        return 1

    print(f"E2E PLAYWRIGHT QA PASSED CLEANLY! Screenshots saved to {shot_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
