"""Honest specialist execution adapters for MYXMEN.

Strictly separates:
1. `deterministic_local`: Real Python rule-based analyzers inspecting live DB state (Non-LLM).
2. `mock_demo`: Deterministic test harness for timeout/failure/retry/escalation drills (Badged MOCK).
3. `openai_compatible`: Optional external HTTP LLM adapter (DISABLED by default; $0.00 spend).
4. `manual`: Human-operated specialist workflow (handled via context packaging & structured submission).
"""

from __future__ import annotations

import json
import re
import sqlite3
import urllib.error
import urllib.request
from typing import Any

from myxmen.config import Settings
from myxmen.db.connection import rows_to_dicts
from myxmen.domain.governance import evaluate_release_blockers

SECRET_PATTERNS = [
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


def run_deterministic_local_analyzer(
    conn: sqlite3.Connection,
    *,
    role_slug: str,
    project_id: int,
    work_item: dict[str, Any],
    context_package: dict[str, Any],
) -> dict[str, Any]:
    """Execute a genuine deterministic local rule-based analysis over live project records."""
    project = context_package["project_context"]
    reqs = context_package["approved_context_records"]["requirements"]
    assumptions = context_package["approved_context_records"]["open_assumptions"]
    evidence = context_package["approved_context_records"]["discovery_evidence"]
    work_items = rows_to_dicts(
        conn.execute("SELECT * FROM work_items WHERE project_id = ?", (project_id,)).fetchall()
    )
    risks = rows_to_dicts(
        conn.execute("SELECT * FROM risks WHERE project_id = ?", (project_id,)).fetchall()
    )
    verifications = rows_to_dicts(
        conn.execute("SELECT * FROM verifications WHERE project_id = ?", (project_id,)).fetchall()
    )
    approvals = rows_to_dicts(
        conn.execute("SELECT * FROM approvals WHERE project_id = ?", (project_id,)).fetchall()
    )
    artifacts = rows_to_dicts(
        conn.execute("SELECT * FROM artifacts WHERE project_id = ?", (project_id,)).fetchall()
    )
    decisions = rows_to_dicts(
        conn.execute("SELECT * FROM decisions WHERE project_id = ?", (project_id,)).fetchall()
    )

    findings: list[str] = []
    risks_blockers: list[str] = []
    decisions_req: list[str] = []
    checks: list[str] = []

    if role_slug == "beast":
        checks.append("Deterministic Requirements & Intake Gap Audit (Non-LLM)")
        if not project["scope_summary"]:
            findings.append("Project scope_summary is empty — Gate B (Definition Quality) requires explicit scope.")
        if not project["exclusions"]:
            findings.append("Explicit exclusions are blank — document what is out of scope to prevent drift.")
        if not project["constraints"]:
            findings.append("Project constraints are blank — record technical, schedule, or budget constraints.")
        if not reqs:
            risks_blockers.append("Zero requirements recorded for this project.")
        else:
            weak_ac = [r["code"] for r in reqs if len(r["acceptance_criteria"].strip()) < 12]
            if weak_ac:
                findings.append(f"Weak/short acceptance criteria on requirements: {', '.join(weak_ac)}.")
            draft_reqs = [r["code"] for r in reqs if r["status"] == "draft"]
            if draft_reqs:
                decisions_req.append(f"Clarify and approve draft requirement(s): {', '.join(draft_reqs)}.")
        open_assumptions = [a for a in assumptions if a["status"] == "open"]
        if open_assumptions:
            findings.append(f"{len(open_assumptions)} open assumption(s) require validation before locking baseline.")
        if not findings and not risks_blockers:
            findings.append("Intake fields, requirements, acceptance criteria, and exclusions pass deterministic completeness checks.")
        artifact_title = f"Beast Requirements Gap Audit — {work_item['code']}"

    elif role_slug == "daredevil":
        checks.append("Deterministic Independent QA & Traceability Audit (Non-LLM)")
        no_reviewer = [w["code"] for w in work_items if not w["reviewer_role_id"]]
        if no_reviewer:
            risks_blockers.append(f"Work item(s) missing an independent reviewer: {', '.join(no_reviewer)}.")
        self_review = [w["code"] for w in work_items if w["reviewer_role_id"] == w["owner_role_id"]]
        if self_review:
            risks_blockers.append(f"CRITICAL INDEPENDENCE VIOLATION: self-review on {', '.join(self_review)}.")
        non_passing = [v for v in verifications if v["outcome"] not in {"passed", "not_applicable"}]
        if not verifications:
            risks_blockers.append("No verification records exist yet — Gate E cannot pass without evidence.")
        elif non_passing:
            findings.append(
                f"{len(non_passing)} verification check(s) are not passing: "
                + ", ".join(f"{v['title']} ({v['outcome']})" for v in non_passing[:5])
            )
        else:
            findings.append(f"All {len(verifications)} recorded verification check(s) passed or are N/A.")
        blocked_items = [w["code"] for w in work_items if w["status"] == "Blocked"]
        if blocked_items:
            risks_blockers.append(f"Blocked work item(s): {', '.join(blocked_items)}.")
        artifact_title = f"Daredevil Independent QA Audit — {work_item['code']}"

    elif role_slug == "winter-soldier":
        checks.append("Deterministic Security & Secret Pattern Baseline Scan (Non-LLM)")
        secret_hits: list[str] = []
        scan_targets = [
            (f"project:{project['code']}", project.get("context_notes", "") + "\n" + project.get("constraints", "")),
        ] + [(f"artifact:{a['title']}", a.get("content", "")) for a in artifacts]
        for label, text in scan_targets:
            for pat_name, regex in SECRET_PATTERNS:
                if regex.search(text or ""):
                    secret_hits.append(f"{pat_name} detected in {label}")
        if secret_hits:
            risks_blockers.extend(secret_hits)
        else:
            findings.append(f"Scanned {len(scan_targets)} project/artifact text corpus(es): 0 hardcoded secret patterns matched.")
        sec_risks = [
            r for r in risks
            if r["category"] == "security_privacy" and r["status"] not in {"closed"}
        ]
        if sec_risks:
            findings.append(f"{len(sec_risks)} open security/privacy risk(s) tracked in Risk Register.")
            high_sec = [r["code"] for r in sec_risks if r["impact"] in {"high", "critical"} and r["status"] != "accepted"]
            if high_sec:
                risks_blockers.append(f"High/critical unaccepted security risk(s): {', '.join(high_sec)}.")
        if project["data_sensitivity"] in {"confidential", "restricted"}:
            decisions_req.append(
                f"Project sensitivity is '{project['data_sensitivity']}': confirm Zak data-boundary approval before external sharing."
            )
        artifact_title = f"Winter Soldier Security Baseline Report — {work_item['code']}"

    elif role_slug == "war-machine":
        checks.append("Deterministic 6-Blocker Release Readiness Evaluation (Non-LLM)")
        latest_release = conn.execute(
            "SELECT * FROM releases WHERE project_id = ? ORDER BY id DESC LIMIT 1", (project_id,)
        ).fetchone()
        rollback_plan = latest_release["rollback_plan"] if latest_release else ""
        blockers = evaluate_release_blockers(
            verifications=verifications,
            risks=risks,
            approvals=approvals,
            rollback_plan=rollback_plan,
            evidence_count=len(artifacts) + len(verifications),
        )
        if blockers:
            for b in blockers:
                risks_blockers.append(f"[{b['rule']}] {b['message']}")
            findings.append(f"Release readiness BLOCKED with {len(blockers)} unresolved release blocker(s).")
        else:
            findings.append("All 6 mandatory MYXMEN release blockers passed deterministic evaluation.")
        artifact_title = f"War Machine Release Readiness Report — {work_item['code']}"

    elif role_slug == "living-tribunal":
        checks.append("Deterministic Independent Governance & Authority Audit (Non-LLM)")
        owners = conn.execute("SELECT COUNT(*) AS c FROM roles WHERE role_tier = 'OWNER'").fetchone()["c"]
        commanders = conn.execute("SELECT COUNT(*) AS c FROM roles WHERE role_tier = 'COMMANDER'").fetchone()["c"]
        findings.append(f"Command structure verified: {owners} Owner (Zak), {commanders} Central Commander (Sirfaraz).")
        if owners != 1 or commanders != 1:
            risks_blockers.append("CRITICAL GOVERNANCE BREACH: Owner/Commander singleton invariant violated!")
        bad_reports = conn.execute(
            """
            SELECT r.slug FROM roles r
            LEFT JOIN roles rep ON rep.id = r.reports_to_role_id
            WHERE r.role_tier IN ('SPECIALIST', 'OVERSIGHT') AND rep.slug != 'sirfaraz-commander'
            """
        ).fetchall()
        if bad_reports:
            risks_blockers.append("Reporting line anomaly detected: " + ", ".join(r["slug"] for r in bad_reports))
        else:
            findings.append("100% of specialist and oversight roles report operationally through Sirfaraz.")
        pending_zak = [a for a in approvals if a["status"] == "pending" and a["required_tier"] == "OWNER"]
        if pending_zak:
            decisions_req.append(f"{len(pending_zak)} approval request(s) currently awaiting Zak's decision.")
        unrationale_dec = [d["code"] for d in decisions if d["status"] == "approved" and not d["rationale"].strip()]
        if unrationale_dec:
            findings.append(f"Approved decision(s) missing recorded rationale: {', '.join(unrationale_dec)}.")
        artifact_title = f"Living Tribunal Governance Audit — {work_item['code']}"

    else:
        checks.append(f"Deterministic Local Project Context Snapshot for {work_item['owner_role_name']} (Non-LLM)")
        findings.append(
            f"Compiled structured local context audit for {work_item['code']} ({work_item['title']}): "
            f"{len(reqs)} requirements, {len(assumptions)} assumptions, {len(evidence)} evidence items, "
            f"{len(work_items)} work items, {len(risks)} risks."
        )
        findings.append(
            "Note: This role runs in deterministic local inspection mode (no LLM inference). "
            "Use Manual Submission for domain creative/engineering work or enable an optional LLM adapter."
        )
        artifact_title = f"{work_item['owner_role_name']} Local Context Audit — {work_item['code']}"

    next_action = (
        "Escalate listed blockers to Sirfaraz for remediation before independent sign-off."
        if risks_blockers
        else "Submit to assigned independent reviewer for Gate verification."
    )

    return {
        "execution_disclaimer": "EXECUTED BY DETERMINISTIC LOCAL RULE-BASED ANALYZER (NON-LLM). Real DB state inspected.",
        "work_performed": "\n".join(f"- {f}" for f in findings) if findings else "Completed deterministic local checks.",
        "artifacts_produced": [artifact_title],
        "sources_and_evidence": [
            f"Live SQLite project records for {project['code']}",
            f"Requirements inspected: {len(reqs)}, Work items: {len(work_items)}, Verifications: {len(verifications)}, Risks: {len(risks)}",
        ],
        "decisions_requested": decisions_req,
        "assumptions_and_uncertainty": [
            "Deterministic local checks verify structural, governance, and traceability rules; human judgment remains required for semantic quality."
        ],
        "risks_and_blockers": risks_blockers,
        "checks_performed": checks,
        "suggested_next_action": next_action,
    }


def run_mock_specialist_drill(
    *,
    work_item: dict[str, Any],
    simulate_outcome: str = "success",
) -> tuple[str, dict[str, Any], str]:
    """Clearly badged MOCK drill for testing success, failure, timeout, and escalation paths."""
    if simulate_outcome == "timeout":
        return (
            "timed_out",
            {
                "execution_disclaimer": "MOCK / SIMULATED DRILL — NOT REAL AGENT EXECUTION",
                "work_performed": "Simulated timeout triggered to test MYXMEN retry and Sirfaraz escalation workflow.",
                "risks_and_blockers": ["Simulated execution timeout after threshold."],
                "suggested_next_action": "Retry execution or escalate to Sirfaraz.",
            },
            "Simulated timeout triggered (MOCK drill).",
        )
    if simulate_outcome == "failure":
        return (
            "failed",
            {
                "execution_disclaimer": "MOCK / SIMULATED DRILL — NOT REAL AGENT EXECUTION",
                "work_performed": "Simulated execution failure triggered to test failure recovery.",
                "risks_and_blockers": ["Simulated specialist execution error."],
                "suggested_next_action": "Inspect failure reason, retry, or block task.",
            },
            "Simulated specialist execution failure (MOCK drill).",
        )
    return (
        "submitted",
        {
            "execution_disclaimer": "MOCK / SIMULATED DRILL — NOT REAL AGENT EXECUTION",
            "work_performed": (
                f"[MOCK OUTPUT] Simulated specialist draft completed for {work_item['code']}: {work_item['title']}. "
                "Do not treat as real engineering or AI output."
            ),
            "artifacts_produced": [f"[MOCK] Draft Deliverable for {work_item['code']}"],
            "sources_and_evidence": ["Simulated drill input (no external source verified)."],
            "decisions_requested": [],
            "assumptions_and_uncertainty": ["This output is synthetic mock data for workflow verification only."],
            "risks_and_blockers": [],
            "checks_performed": ["Mock contract formatting check"],
            "suggested_next_action": "Submit to independent reviewer to verify review/revision workflow.",
        },
        "",
    )


def run_openai_compatible_adapter(
    settings: Settings,
    *,
    context_package: dict[str, Any],
) -> dict[str, Any]:
    """Optional external/local OpenAI-compatible chat completion adapter (DISABLED by default)."""
    if not settings.llm_enabled:
        raise RuntimeError(
            "External/OpenAI-compatible LLM adapter is DISABLED (MYXMEN_LLM_ENABLED=false). "
            "No external API calls or paid usage are allowed without explicit owner configuration in .env."
        )
    if not settings.llm_model:
        raise RuntimeError("MYXMEN_LLM_MODEL is not configured in .env.")

    endpoint = settings.llm_base_url.rstrip("/") + "/chat/completions"
    system_msg = (
        "You are operating as a bounded MYXMEN specialist reporting strictly to Sirfaraz under Owner Zak. "
        "Return a valid JSON object containing keys: work_performed, artifacts_produced (list), "
        "sources_and_evidence (list), decisions_requested (list), assumptions_and_uncertainty (list), "
        "risks_and_blockers (list), checks_performed (list), suggested_next_action."
    )
    body = json.dumps({
        "model": settings.llm_model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": json.dumps(context_package, ensure_ascii=False)},
        ],
    }).encode("utf-8")

    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=settings.llm_timeout_seconds) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise TimeoutError(f"LLM endpoint request failed: {exc}") from exc

    content = raw["choices"][0]["message"]["content"]
    try:
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            parsed["execution_disclaimer"] = f"EXECUTED VIA OPENAI-COMPATIBLE ADAPTER ({settings.llm_model})"
            return parsed
    except json.JSONDecodeError:
        pass

    return {
        "execution_disclaimer": f"EXECUTED VIA OPENAI-COMPATIBLE ADAPTER ({settings.llm_model})",
        "work_performed": content,
        "artifacts_produced": [],
        "sources_and_evidence": [],
        "decisions_requested": [],
        "assumptions_and_uncertainty": ["Model returned unstructured text rather than JSON."],
        "risks_and_blockers": [],
        "checks_performed": [],
        "suggested_next_action": "Review unstructured model output carefully before acceptance.",
    }
