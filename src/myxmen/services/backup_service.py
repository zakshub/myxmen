"""SQLite hot online backup, checksum verification, safe restore, and system doctor diagnostics."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from myxmen import __version__
from myxmen.config import Settings
from myxmen.db.connection import connect
from myxmen.db.migrations import get_applied_migrations, run_migrations
from myxmen.domain.governance import ActorContext, require_owner
from myxmen.errors import NotFoundError, ValidationError
from myxmen.services.audit_service import record_audit, utc_now, verify_audit_chain


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup(
    settings: Settings,
    *,
    label: str = "manual",
    actor: ActorContext | None = None,
) -> dict[str, Any]:
    """Create a hot, consistent SQLite online backup with SHA-256 verification manifest."""
    settings.ensure_directories()
    if not settings.db_path.exists():
        raise NotFoundError(f"Database file not found at {settings.db_path}")

    safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label).strip("_") or "manual"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"myxmen-backup-{stamp}-{safe_label}.db"
    backup_path = (settings.backup_dir / filename).resolve()
    manifest_path = backup_path.with_suffix(".db.json")

    src = connect(settings.db_path)
    dst = sqlite3.connect(str(backup_path))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()

    checksum = _sha256_file(backup_path)
    size_bytes = backup_path.stat().st_size
    manifest = {
        "schema": "myxmen.backup.v1",
        "app_version": __version__,
        "filename": filename,
        "created_at_utc": utc_now(),
        "source_db": str(settings.db_path),
        "size_bytes": size_bytes,
        "sha256": checksum,
        "label": safe_label,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    try:
        if actor is not None:
            record_audit(
                src,
                actor=actor,
                entity_type="system_backup",
                entity_id=filename,
                action="create_backup",
                reason=f"Created verified SQLite backup {filename}",
                details={"sha256": checksum[:16], "size_bytes": size_bytes},
            )
    finally:
        src.close()

    return {**manifest, "backup_path": str(backup_path), "manifest_path": str(manifest_path)}


def list_backups(settings: Settings) -> list[dict[str, Any]]:
    settings.ensure_directories()
    results: list[dict[str, Any]] = []
    for db_file in sorted(settings.backup_dir.glob("myxmen-backup-*.db"), reverse=True):
        manifest_file = db_file.with_suffix(".db.json")
        if manifest_file.is_file():
            try:
                data = json.loads(manifest_file.read_text(encoding="utf-8"))
                data["exists"] = True
                results.append(data)
                continue
            except json.JSONDecodeError:
                pass
        results.append({
            "filename": db_file.name,
            "size_bytes": db_file.stat().st_size,
            "sha256": _sha256_file(db_file),
            "created_at_utc": datetime.fromtimestamp(db_file.stat().st_mtime, tz=timezone.utc).isoformat(),
            "label": "unmanifested",
            "exists": True,
        })
    return results


def restore_backup(
    settings: Settings,
    *,
    filename: str,
    actor: ActorContext | None = None,
) -> dict[str, Any]:
    """Verify backup integrity + checksum, snapshot current DB first, and restore cleanly."""
    if actor is not None:
        require_owner(actor, f"restore database from backup '{filename}'")

    # Prevent path traversal
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.endswith(".db"):
        raise ValidationError("Invalid backup filename.")

    backup_path = (settings.backup_dir / safe_name).resolve()
    if not backup_path.is_file():
        raise NotFoundError(f"Backup file '{safe_name}' not found in {settings.backup_dir}.")

    # Verify manifest checksum if present
    manifest_path = backup_path.with_suffix(".db.json")
    actual_sha = _sha256_file(backup_path)
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected_sha = manifest.get("sha256", "")
        if expected_sha and expected_sha != actual_sha:
            raise ValidationError(
                f"Backup checksum mismatch for '{safe_name}': file appears corrupted."
            )

    # Verify SQLite integrity of backup file before touching live DB
    check_conn = sqlite3.connect(str(backup_path))
    try:
        integrity = check_conn.execute("PRAGMA integrity_check;").fetchone()[0]
        if integrity != "ok":
            raise ValidationError(f"Backup SQLite integrity check failed: {integrity}")
    finally:
        check_conn.close()

    # Take pre-restore safety snapshot of current live DB if it exists
    pre_snapshot = None
    if settings.db_path.exists():
        pre_snapshot = create_backup(settings, label="pre_restore_safety", actor=None)

    # Restore via SQLite online backup API into target DB
    src = sqlite3.connect(str(backup_path))
    dst = connect(settings.db_path)
    try:
        src.backup(dst)
        dst.commit()
        run_migrations(dst)
        if actor is not None:
            record_audit(
                dst,
                actor=actor,
                entity_type="system_backup",
                entity_id=safe_name,
                action="restore_backup",
                reason=f"Restored database from verified backup '{safe_name}'",
                details={
                    "restored_sha256": actual_sha[:16],
                    "pre_restore_snapshot": pre_snapshot["filename"] if pre_snapshot else None,
                },
            )
    finally:
        src.close()
        dst.close()

    return {
        "restored_from": safe_name,
        "sha256": actual_sha,
        "pre_restore_snapshot": pre_snapshot["filename"] if pre_snapshot else None,
        "restored_at_utc": utc_now(),
    }


def run_doctor(settings: Settings) -> dict[str, Any]:
    """Run comprehensive local health and cross-device compatibility diagnostics."""
    checks: list[dict[str, Any]] = []

    py_ok = sys.version_info >= (3, 10)
    checks.append({
        "name": "python_version",
        "status": "passed" if py_ok else "failed",
        "detail": f"Python {platform.python_version()} ({platform.machine()} / {platform.system()})",
    })

    # Detect Termux / PRoot / Standard Linux
    is_termux = bool(os.environ.get("TERMUX_VERSION") or "/com.termux/" in os.environ.get("PREFIX", ""))
    is_proot = bool(os.environ.get("PROOT_TMP_DIR") or Path("/etc/debian_version").exists() and platform.machine() == "aarch64")
    runtime_env = "android_termux_native" if is_termux else ("debian_proot_arm64" if is_proot else "standard_linux")
    checks.append({
        "name": "runtime_environment",
        "status": "passed",
        "detail": f"Detected environment: {runtime_env}",
    })

    checks.append({
        "name": "sqlite_engine",
        "status": "passed",
        "detail": f"Built-in SQLite {sqlite3.sqlite_version} (zero native compilation required)",
    })

    # Network safety
    try:
        settings.validate_network_safety()
        net_status = "passed"
        net_detail = (
            f"Safe loopback bind ({settings.host}:{settings.port})"
            if settings.is_loopback
            else f"LAN bind ({settings.host}:{settings.port}) protected by MYXMEN_OWNER_PIN"
        )
    except Exception as exc:
        net_status = "failed"
        net_detail = str(exc)
    checks.append({"name": "network_security", "status": net_status, "detail": net_detail})

    # Directory writability & DB health
    try:
        settings.ensure_directories()
        conn = connect(settings.db_path)
        try:
            integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
            journal = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
            migrations = get_applied_migrations(conn)
            audit = verify_audit_chain(conn)
            owner_count = conn.execute("SELECT COUNT(*) AS c FROM roles WHERE role_tier = 'OWNER'").fetchone()["c"]
            cmd_count = conn.execute("SELECT COUNT(*) AS c FROM roles WHERE role_tier = 'COMMANDER'").fetchone()["c"]
        finally:
            conn.close()

        checks.append({
            "name": "database_integrity",
            "status": "passed" if integrity == "ok" and fk == 1 else "failed",
            "detail": f"integrity={integrity}, journal_mode={journal}, foreign_keys={fk}, migrations={len(migrations)}",
        })
        checks.append({
            "name": "authority_invariants",
            "status": "passed" if owner_count == 1 and cmd_count == 1 else "failed",
            "detail": f"owners={owner_count} (Zak), central_commanders={cmd_count} (Sirfaraz)",
        })
        checks.append({
            "name": "audit_hash_chain",
            "status": "passed" if audit["valid"] else "failed",
            "detail": f"valid={audit['valid']}, events_checked={audit['checked_events']}",
        })
    except Exception as exc:
        checks.append({"name": "database_integrity", "status": "failed", "detail": str(exc)})

    web_ok = (settings.web_dir / "index.html").is_file() and (settings.web_dir / "manifest.webmanifest").is_file()
    checks.append({
        "name": "web_pwa_assets",
        "status": "passed" if web_ok else "failed",
        "detail": f"web_dir={settings.web_dir} ({'ready' if web_ok else 'missing index.html/manifest'})",
    })

    checks.append({
        "name": "external_llm_spend_guard",
        "status": "passed",
        "detail": (
            f"External LLM adapter ENABLED ({settings.llm_model} @ {settings.llm_base_url})"
            if settings.llm_enabled
            else "External LLM adapter DISABLED ($0.00 spend guaranteed; local & manual workflows active)"
        ),
    })

    overall = all(c["status"] == "passed" for c in checks)
    return {
        "ok": overall,
        "app_version": __version__,
        "runtime_environment": runtime_env,
        "db_path": str(settings.db_path),
        "backup_dir": str(settings.backup_dir),
        "host": settings.host,
        "port": settings.port,
        "pin_required": settings.pin_required,
        "llm_enabled": settings.llm_enabled,
        "checks": checks,
    }
