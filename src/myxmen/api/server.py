"""MYXMEN HTTP REST API and Progressive Web App static server (Python stdlib)."""

from __future__ import annotations

import json
import mimetypes
import re
import sqlite3
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from myxmen import __version__
from myxmen.api.auth import (
    SESSION_COOKIE_NAME,
    create_session_token,
    require_authenticated,
    resolve_actor_key,
    resolve_request_session,
    verify_owner_pin,
)
from myxmen.config import Settings
from myxmen.db.connection import connect
from myxmen.db.migrations import run_migrations
from myxmen.domain.constants import (
    ASSUMPTION_STATUSES,
    DECISION_CLASSES,
    DEFECT_SEVERITIES,
    EVIDENCE_EPISTEMIC_TYPES,
    EXECUTION_MODES,
    EXECUTION_MODE_LABELS,
    MEETING_JUSTIFICATIONS,
    MEETING_NOTES_PROVENANCE,
    OPERATING_STAGES,
    PRIORITIES,
    QUALITY_GATES,
    REQUIREMENT_STATUSES,
    REQUIREMENT_TYPES,
    RISK_CATEGORIES,
    RISK_LEVELS,
    RISK_STATUSES,
    SENSITIVITY_LEVELS,
    STAGE_LABELS,
    STATUS_VOCABULARY,
    VERIFICATION_CATEGORIES,
    VERIFICATION_OUTCOMES,
    WORK_TYPES,
)
from myxmen.errors import AuthenticationError, MyxmenError, NotFoundError, ValidationError
from myxmen.seed import clear_demo_data, ensure_canonical_organization, seed_demo_data
from myxmen.services.audit_service import compute_company_overview, list_audit_events, verify_audit_chain
from myxmen.services.backup_service import create_backup, list_backups, restore_backup, run_doctor
from myxmen.services.collaboration_service import (
    add_meeting_action,
    confirm_meeting_decisions,
    convert_action_to_work_item,
    create_meeting,
    get_collaboration_status,
    get_meeting,
    list_meetings,
    mark_inbox_read,
    record_meeting_notes,
)
from myxmen.services.governance_service import (
    accept_handover_and_close,
    create_approval_request,
    create_artifact,
    create_decision,
    create_or_evaluate_release,
    create_risk,
    decide_decision,
    evaluate_quality_gate,
    execute_release,
    get_handover,
    list_approvals,
    list_artifacts,
    list_decisions,
    list_quality_gates,
    list_releases,
    list_risks,
    list_verifications,
    record_verification,
    resolve_approval,
    save_handover,
    update_risk_status,
)
from myxmen.services.org_service import create_specialist_role, get_organization_tree
from myxmen.services.project_service import (
    create_assumption,
    create_discovery_evidence,
    create_project_intake,
    create_requirement,
    create_stakeholder,
    export_project_bundle,
    get_project,
    list_assumptions,
    list_discovery_evidence,
    list_projects,
    list_requirements,
    list_stakeholders,
    render_project_markdown_report,
    set_project_control,
    update_assumption,
    update_project_definition,
    update_requirement_status,
)
from myxmen.services.specialist_service import (
    escalate_or_block_run,
    list_specialist_runs,
    review_specialist_run,
    start_specialist_run,
    submit_manual_specialist_output,
)
from myxmen.services.work_service import (
    add_work_item_dependency,
    build_context_package,
    create_milestone,
    create_work_item,
    list_milestones,
    list_work_items,
    reassign_work_item,
    render_context_package_markdown,
    transition_work_item_status,
)

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")


class MyxmenHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, settings: Settings) -> None:
        settings.validate_network_safety()
        settings.ensure_directories()
        self.settings = settings
        self.started_at = time.time()

        # Run migrations & seed canonical 8 departments / 33 roles on startup
        conn = connect(settings.db_path)
        try:
            run_migrations(conn)
            ensure_canonical_organization(conn)
        finally:
            conn.close()

        super().__init__((settings.host, settings.port), MyxmenRequestHandler)


class MyxmenRequestHandler(BaseHTTPRequestHandler):
    server: MyxmenHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Quiet clean request logging to stderr without dumping sensitive headers/cookies
        pass

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Cache-Control", "no-store" if self.path.startswith("/api/") else "no-cache")

    def _send_json(
        self,
        payload: Any,
        status: int = 200,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._send_security_headers()
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_text(
        self,
        text: str,
        *,
        content_type: str = "text/markdown; charset=utf-8",
        status: int = 200,
        filename: str | None = None,
    ) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        raw_len = self.headers.get("Content-Length", "0").strip()
        try:
            length = int(raw_len)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        if length > 2 * 1024 * 1024:
            raise ValidationError("Request body exceeds 2 MB limit.")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Invalid JSON request body: {exc}") from exc
        if not isinstance(data, dict):
            raise ValidationError("JSON body must be an object.")
        return data

    def _serve_static(self, req_path: str) -> None:
        web_dir = self.server.settings.web_dir.resolve()
        rel = req_path.lstrip("/")
        if not rel or rel == "":
            rel = "index.html"
        target = (web_dir / rel).resolve()
        # Prevent path traversal outside web_dir
        try:
            target.relative_to(web_dir)
        except ValueError:
            self._send_json({"error": {"code": "FORBIDDEN", "message": "Forbidden path."}}, status=403)
            return
        if not target.is_file():
            # SPA client-side route fallback if no file extension
            if "." not in Path(rel).name:
                target = web_dir / "index.html"
            else:
                self._send_json({"error": {"code": "NOT_FOUND", "message": "Asset not found."}}, status=404)
                return

        content = target.read_bytes()
        mime, _ = mimetypes.guess_type(str(target))
        if not mime:
            mime = "application/octet-stream"
        if mime.startswith("text/") or mime in {"application/javascript", "application/manifest+json"}:
            mime = f"{mime}; charset=utf-8"

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}

        if not path.startswith("/api/"):
            if method == "GET":
                self._serve_static(path)
            else:
                self._send_json({"error": {"code": "METHOD_NOT_ALLOWED", "message": "Method not allowed."}}, status=405)
            return

        settings = self.server.settings
        authenticated, actor = resolve_request_session(
            settings,
            cookie_header=self.headers.get("Cookie"),
            actor_header=self.headers.get("X-Myxmen-Actor"),
            auth_header=self.headers.get("Authorization"),
        )

        # Public health & session endpoints
        try:
            if path == "/api/v1/health" and method == "GET":
                conn = connect(settings.db_path)
                try:
                    db_ok = conn.execute("SELECT 1").fetchone()[0] == 1
                finally:
                    conn.close()
                self._send_json({
                    "ok": db_ok,
                    "app": "MYXMEN",
                    "version": __version__,
                    "uptime_seconds": round(time.time() - self.server.started_at, 1),
                    "host": settings.host,
                    "port": settings.port,
                    "pin_required": settings.pin_required,
                    "llm_enabled": settings.llm_enabled,
                })
                return

            if path == "/api/v1/session" and method == "GET":
                self._send_json({
                    "authenticated": authenticated,
                    "pin_required": settings.pin_required,
                    "is_loopback": settings.is_loopback,
                    "actor": {
                        "name": actor.actor_name,
                        "role_slug": actor.role_slug,
                        "role_tier": actor.role_tier,
                    },
                    "available_personas": [
                        {"key": "zak", "name": "Zak", "role_tier": "OWNER", "label": "Zak — Owner (Ultimate Authority)"},
                        {"key": "sirfaraz", "name": "Sirfaraz", "role_tier": "COMMANDER", "label": "Sirfaraz — Central Commander (Nick Fury)"},
                        {"key": "specialist", "name": "Specialist Operator", "role_tier": "SPECIALIST", "label": "Specialist — Bounded Execution"},
                    ],
                })
                return

            if path == "/api/v1/session/login" and method == "POST":
                body = self._read_json_body()
                pin = str(body.get("pin", ""))
                actor_key = str(body.get("actor", "zak"))
                if not verify_owner_pin(settings, pin):
                    raise AuthenticationError("Invalid MYXMEN_OWNER_PIN.")
                chosen = resolve_actor_key(actor_key)
                token = create_session_token(settings, actor_key)
                cookie = f"{SESSION_COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800"
                self._send_json(
                    {
                        "authenticated": True,
                        "actor": {"name": chosen.actor_name, "role_slug": chosen.role_slug, "role_tier": chosen.role_tier},
                    },
                    extra_headers={"Set-Cookie": cookie},
                )
                return

            if path == "/api/v1/session/logout" and method == "POST":
                cookie = f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
                self._send_json({"authenticated": not settings.pin_required}, extra_headers={"Set-Cookie": cookie})
                return

            if path == "/api/v1/session/actor" and method == "POST":
                require_authenticated(authenticated)
                body = self._read_json_body()
                actor_key = str(body.get("actor", "zak"))
                chosen = resolve_actor_key(actor_key)
                token = create_session_token(settings, actor_key)
                cookie = f"{SESSION_COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800"
                self._send_json(
                    {
                        "authenticated": True,
                        "actor": {"name": chosen.actor_name, "role_slug": chosen.role_slug, "role_tier": chosen.role_tier},
                    },
                    extra_headers={"Set-Cookie": cookie},
                )
                return

            # All other API endpoints require authentication (always true on loopback local owner mode)
            require_authenticated(authenticated)

            conn = connect(settings.db_path)
            try:
                self._route_api(conn, settings, method, path, query, actor)
            finally:
                conn.close()

        except MyxmenError as exc:
            self._send_json(exc.to_dict(), status=exc.status_code)
        except sqlite3.IntegrityError as exc:
            self._send_json(
                {"error": {"code": "INTEGRITY_ERROR", "message": f"Database integrity violation: {exc}"}},
                status=409,
            )
        except Exception as exc:
            self._send_json(
                {"error": {"code": "INTERNAL_ERROR", "message": f"Unexpected server error: {exc}"}},
                status=500,
            )

    def _route_api(
        self,
        conn: sqlite3.Connection,
        settings: Settings,
        method: str,
        path: str,
        query: dict[str, str],
        actor: Any,
    ) -> None:
        # Vocabularies
        if path == "/api/v1/vocabularies" and method == "GET":
            self._send_json({
                "work_types": list(WORK_TYPES),
                "operating_stages": list(OPERATING_STAGES),
                "stage_labels": STAGE_LABELS,
                "statuses": list(STATUS_VOCABULARY),
                "priorities": list(PRIORITIES),
                "risk_levels": list(RISK_LEVELS),
                "risk_categories": list(RISK_CATEGORIES),
                "risk_statuses": list(RISK_STATUSES),
                "epistemic_types": list(EVIDENCE_EPISTEMIC_TYPES),
                "requirement_types": list(REQUIREMENT_TYPES),
                "requirement_statuses": list(REQUIREMENT_STATUSES),
                "assumption_statuses": list(ASSUMPTION_STATUSES),
                "sensitivity_levels": list(SENSITIVITY_LEVELS),
                "decision_classes": DECISION_CLASSES,
                "execution_modes": list(EXECUTION_MODES),
                "execution_mode_labels": EXECUTION_MODE_LABELS,
                "quality_gates": [{"code": g[0], "name": g[1], "criteria": g[2]} for g in QUALITY_GATES],
                "verification_outcomes": list(VERIFICATION_OUTCOMES),
                "verification_categories": list(VERIFICATION_CATEGORIES),
                "defect_severities": list(DEFECT_SEVERITIES),
                "meeting_justifications": list(MEETING_JUSTIFICATIONS),
                "meeting_notes_provenance": list(MEETING_NOTES_PROVENANCE),
            })
            return

        # Overview
        if path == "/api/v1/overview" and method == "GET":
            self._send_json(compute_company_overview(conn))
            return

        # Organization & Roles
        if path == "/api/v1/organization" and method == "GET":
            self._send_json(get_organization_tree(conn))
            return

        if path == "/api/v1/roles" and method == "POST":
            body = self._read_json_body()
            self._send_json(create_specialist_role(conn, actor=actor, payload=body), status=201)
            return

        # Projects Portfolio & Intake
        if path == "/api/v1/projects" and method == "GET":
            self._send_json({"projects": list_projects(conn)})
            return

        if path == "/api/v1/projects" and method == "POST":
            body = self._read_json_body()
            self._send_json(create_project_intake(conn, actor=actor, payload=body), status=201)
            return

        # Project Workspace
        m = re.fullmatch(r"/api/v1/projects/(\d+)", path)
        if m:
            pid = int(m.group(1))
            if method == "GET":
                project = get_project(conn, pid)
                self._send_json({
                    "project": project,
                    "stakeholders": list_stakeholders(conn, pid),
                    "requirements": list_requirements(conn, pid),
                    "assumptions": list_assumptions(conn, pid),
                    "discovery_evidence": list_discovery_evidence(conn, pid),
                    "milestones": list_milestones(conn, pid),
                    "work_items": list_work_items(conn, pid),
                    "specialist_runs": list_specialist_runs(conn, project_id=pid),
                    "artifacts": list_artifacts(conn, pid),
                    "decisions": list_decisions(conn, pid),
                    "approvals": list_approvals(conn, project_id=pid),
                    "risks": list_risks(conn, pid),
                    "meetings": list_meetings(conn, project_id=pid),
                    "quality_gates": list_quality_gates(conn, pid),
                    "verifications": list_verifications(conn, pid),
                    "releases": list_releases(conn, pid),
                    "handover": get_handover(conn, pid),
                    "audit_events": list_audit_events(conn, project_id=pid, limit=80),
                })
                return
            if method == "PATCH":
                body = self._read_json_body()
                self._send_json(update_project_definition(conn, project_id=pid, actor=actor, payload=body))
                return

        # Project Control (Owner Pause / Resume / Stop)
        m = re.fullmatch(r"/api/v1/projects/(\d+)/control", path)
        if m and method == "POST":
            pid = int(m.group(1))
            body = self._read_json_body()
            self._send_json(
                set_project_control(
                    conn,
                    project_id=pid,
                    actor=actor,
                    control=str(body.get("control", "")),
                    reason=str(body.get("reason", "")),
                )
            )
            return

        # Project Export (JSON or Markdown)
        m = re.fullmatch(r"/api/v1/projects/(\d+)/export", path)
        if m and method == "GET":
            pid = int(m.group(1))
            bundle = export_project_bundle(conn, pid)
            fmt = query.get("format", "json").lower()
            code = bundle["project"]["code"]
            if fmt == "markdown":
                md = render_project_markdown_report(bundle)
                self._send_text(md, filename=f"{code}-handover.md")
            else:
                self._send_json(
                    bundle,
                    extra_headers={"Content-Disposition": f'attachment; filename="{code}-export.json"'},
                )
            return

        # Stakeholders, Requirements, Assumptions, Discovery Evidence
        m = re.fullmatch(r"/api/v1/projects/(\d+)/stakeholders", path)
        if m and method == "POST":
            self._send_json(
                create_stakeholder(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/requirements", path)
        if m and method == "POST":
            self._send_json(
                create_requirement(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/requirements/(\d+)", path)
        if m and method == "PATCH":
            body = self._read_json_body()
            self._send_json(
                update_requirement_status(
                    conn,
                    requirement_id=int(m.group(1)),
                    actor=actor,
                    status=str(body.get("status", "")),
                    reason=str(body.get("reason", "")),
                )
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/assumptions", path)
        if m and method == "POST":
            self._send_json(
                create_assumption(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/assumptions/(\d+)", path)
        if m and method == "PATCH":
            body = self._read_json_body()
            self._send_json(
                update_assumption(
                    conn,
                    assumption_id=int(m.group(1)),
                    actor=actor,
                    status=str(body.get("status", "")),
                    resolution_notes=str(body.get("resolution_notes", "")),
                )
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/evidence", path)
        if m and method == "POST":
            self._send_json(
                create_discovery_evidence(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        # Milestones & Work Items
        m = re.fullmatch(r"/api/v1/projects/(\d+)/milestones", path)
        if m and method == "POST":
            self._send_json(
                create_milestone(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/work-items", path)
        if m and method == "POST":
            self._send_json(
                create_work_item(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/work-items/(\d+)/transition", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                transition_work_item_status(
                    conn,
                    work_item_id=int(m.group(1)),
                    actor=actor,
                    new_status=str(body.get("status", "")),
                    reason=str(body.get("reason", "")),
                    evidence_summary=body.get("evidence_summary"),
                )
            )
            return

        m = re.fullmatch(r"/api/v1/work-items/(\d+)/reassign", path)
        if m and method == "POST":
            body = self._read_json_body()
            rev_id = body.get("reviewer_role_id")
            self._send_json(
                reassign_work_item(
                    conn,
                    work_item_id=int(m.group(1)),
                    actor=actor,
                    owner_role_id=int(body["owner_role_id"]),
                    reviewer_role_id=int(rev_id) if rev_id not in (None, "") else None,
                    assignment_rationale=str(body.get("assignment_rationale", "")),
                )
            )
            return

        m = re.fullmatch(r"/api/v1/work-items/(\d+)/dependencies", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                add_work_item_dependency(
                    conn,
                    work_item_id=int(m.group(1)),
                    depends_on_item_id=int(body["depends_on_item_id"]),
                    actor=actor,
                )
            )
            return

        m = re.fullmatch(r"/api/v1/work-items/(\d+)/context-package", path)
        if m and method == "GET":
            pkg = build_context_package(conn, int(m.group(1)))
            if query.get("format", "json").lower() == "markdown":
                self._send_text(render_context_package_markdown(pkg))
            else:
                self._send_json({**pkg, "markdown": render_context_package_markdown(pkg)})
            return

        # Specialist Runs
        if path == "/api/v1/specialist-runs" and method == "GET":
            pid_q = int(query["project_id"]) if "project_id" in query else None
            self._send_json({"runs": list_specialist_runs(conn, project_id=pid_q)})
            return

        m = re.fullmatch(r"/api/v1/work-items/(\d+)/runs", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                start_specialist_run(
                    conn,
                    settings=settings,
                    work_item_id=int(m.group(1)),
                    actor=actor,
                    execution_mode=str(body.get("execution_mode", "manual")),
                    simulate_outcome=str(body.get("simulate_outcome", "success")),
                ),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/specialist-runs/(\d+)/submit", path)
        if m and method == "POST":
            self._send_json(
                submit_manual_specialist_output(conn, run_id=int(m.group(1)), actor=actor, payload=self._read_json_body())
            )
            return

        m = re.fullmatch(r"/api/v1/specialist-runs/(\d+)/review", path)
        if m and method == "POST":
            body = self._read_json_body()
            rev_id = body.get("reviewer_role_id")
            self._send_json(
                review_specialist_run(
                    conn,
                    run_id=int(m.group(1)),
                    actor=actor,
                    verdict=str(body.get("verdict", "")),
                    review_notes=str(body.get("review_notes", "")),
                    reviewer_role_id=int(rev_id) if rev_id not in (None, "") else None,
                )
            )
            return

        m = re.fullmatch(r"/api/v1/specialist-runs/(\d+)/escalate", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                escalate_or_block_run(
                    conn,
                    run_id=int(m.group(1)),
                    actor=actor,
                    action=str(body.get("action", "escalate")),
                    notes=str(body.get("notes", "")),
                )
            )
            return

        # Artifacts
        m = re.fullmatch(r"/api/v1/projects/(\d+)/artifacts", path)
        if m and method == "POST":
            self._send_json(
                create_artifact(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        # Decisions & Approvals
        m = re.fullmatch(r"/api/v1/projects/(\d+)/decisions", path)
        if m and method == "POST":
            self._send_json(
                create_decision(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/decisions/(\d+)/resolve", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                decide_decision(
                    conn,
                    decision_id=int(m.group(1)),
                    actor=actor,
                    status=str(body.get("status", "")),
                    rationale=str(body.get("rationale", "")),
                )
            )
            return

        if path == "/api/v1/approvals" and method == "GET":
            pid_q = int(query["project_id"]) if "project_id" in query else None
            self._send_json({"approvals": list_approvals(conn, project_id=pid_q, status=query.get("status"))})
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/approvals", path)
        if m and method == "POST":
            self._send_json(
                create_approval_request(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/approvals/(\d+)/resolve", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                resolve_approval(
                    conn,
                    approval_id=int(m.group(1)),
                    actor=actor,
                    action=str(body.get("action", "")),
                    notes=str(body.get("notes", "")),
                )
            )
            return

        # Risks
        m = re.fullmatch(r"/api/v1/projects/(\d+)/risks", path)
        if m and method == "POST":
            self._send_json(
                create_risk(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/risks/(\d+)", path)
        if m and method == "PATCH":
            body = self._read_json_body()
            self._send_json(
                update_risk_status(
                    conn,
                    risk_id=int(m.group(1)),
                    actor=actor,
                    status=str(body.get("status", "")),
                    reason=str(body.get("reason", "")),
                )
            )
            return

        # Quality Gates, Verifications, Releases, Handover
        m = re.fullmatch(r"/api/v1/projects/(\d+)/quality-gates/([A-Ga-g])", path)
        if m and method == "POST":
            body = self._read_json_body()
            rev_id = body.get("reviewer_role_id")
            self._send_json(
                evaluate_quality_gate(
                    conn,
                    project_id=int(m.group(1)),
                    gate_code=m.group(2).upper(),
                    actor=actor,
                    status=str(body.get("status", "")),
                    evidence_notes=str(body.get("evidence_notes", "")),
                    reviewer_role_id=int(rev_id) if rev_id not in (None, "") else None,
                )
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/verifications", path)
        if m and method == "POST":
            self._send_json(
                record_verification(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/releases", path)
        if m and method == "POST":
            self._send_json(
                create_or_evaluate_release(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/releases/(\d+)/execute", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                execute_release(
                    conn,
                    release_id=int(m.group(1)),
                    actor=actor,
                    reason=str(body.get("reason", "Owner authorized release execution")),
                )
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/handover", path)
        if m and method == "POST":
            self._send_json(
                save_handover(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/handover/accept", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                accept_handover_and_close(
                    conn,
                    project_id=int(m.group(1)),
                    actor=actor,
                    acceptance_status=str(body.get("acceptance_status", "accepted")),
                    acceptance_notes=str(body.get("acceptance_notes", "")),
                )
            )
            return

        # Meetings & Human Collaboration
        if path == "/api/v1/meetings" and method == "GET":
            pid_q = int(query["project_id"]) if "project_id" in query else None
            self._send_json({"meetings": list_meetings(conn, project_id=pid_q)})
            return

        m = re.fullmatch(r"/api/v1/projects/(\d+)/meetings", path)
        if m and method == "POST":
            self._send_json(
                create_meeting(conn, project_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/meetings/(\d+)", path)
        if m and method == "GET":
            self._send_json(get_meeting(conn, int(m.group(1))))
            return

        m = re.fullmatch(r"/api/v1/meetings/(\d+)/notes", path)
        if m and method == "POST":
            self._send_json(
                record_meeting_notes(conn, meeting_id=int(m.group(1)), actor=actor, payload=self._read_json_body())
            )
            return

        m = re.fullmatch(r"/api/v1/meetings/(\d+)/confirm", path)
        if m and method == "POST":
            body = self._read_json_body()
            self._send_json(
                confirm_meeting_decisions(
                    conn,
                    meeting_id=int(m.group(1)),
                    actor=actor,
                    confirmation_notes=str(body.get("confirmation_notes", "")),
                )
            )
            return

        m = re.fullmatch(r"/api/v1/meetings/(\d+)/actions", path)
        if m and method == "POST":
            self._send_json(
                add_meeting_action(conn, meeting_id=int(m.group(1)), actor=actor, payload=self._read_json_body()),
                status=201,
            )
            return

        m = re.fullmatch(r"/api/v1/meeting-actions/(\d+)/convert", path)
        if m and method == "POST":
            body = self._read_json_body()
            rev_id = body.get("reviewer_role_id")
            ms_id = body.get("milestone_id")
            self._send_json(
                convert_action_to_work_item(
                    conn,
                    action_id=int(m.group(1)),
                    actor=actor,
                    reviewer_role_id=int(rev_id) if rev_id not in (None, "") else None,
                    milestone_id=int(ms_id) if ms_id not in (None, "") else None,
                ),
                status=201,
            )
            return

        if path == "/api/v1/collaboration" and method == "GET":
            self._send_json(get_collaboration_status(conn))
            return

        m = re.fullmatch(r"/api/v1/inbox/(\d+)/read", path)
        if m and method == "POST":
            self._send_json(mark_inbox_read(conn, int(m.group(1))))
            return

        # Audit & System Operations
        if path == "/api/v1/audit" and method == "GET":
            pid_q = int(query["project_id"]) if "project_id" in query else None
            lim = int(query.get("limit", "100"))
            self._send_json({
                "events": list_audit_events(conn, project_id=pid_q, limit=lim),
                "integrity": verify_audit_chain(conn),
            })
            return

        if path == "/api/v1/system/doctor" and method == "GET":
            self._send_json(run_doctor(settings))
            return

        if path == "/api/v1/system/backups" and method == "GET":
            self._send_json({"backups": list_backups(settings)})
            return

        if path == "/api/v1/system/backups" and method == "POST":
            body = self._read_json_body()
            self._send_json(
                create_backup(settings, label=str(body.get("label", "manual")), actor=actor),
                status=201,
            )
            return

        if path == "/api/v1/system/restore" and method == "POST":
            body = self._read_json_body()
            self._send_json(
                restore_backup(settings, filename=str(body.get("filename", "")), actor=actor)
            )
            return

        if path == "/api/v1/system/demo/seed" and method == "POST":
            self._send_json(seed_demo_data(conn, settings), status=201)
            return

        if path == "/api/v1/system/demo/clear" and method == "POST":
            self._send_json(clear_demo_data(conn, actor=actor))
            return

        raise NotFoundError(f"API endpoint not found: {method} {path}")


def create_server(settings: Settings) -> MyxmenHTTPServer:
    return MyxmenHTTPServer(settings)
