"""Unified cross-device CLI for MYXMEN (Linux Mint, Android Termux, Debian PRoot)."""

from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from pathlib import Path

from myxmen import __version__
from myxmen.api.server import create_server
from myxmen.build import run_production_build
from myxmen.config import load_settings
from myxmen.db.connection import connect
from myxmen.db.migrations import run_migrations
from myxmen.domain.governance import ZAK_ACTOR
from myxmen.errors import MyxmenError
from myxmen.seed import clear_demo_data, ensure_canonical_organization, seed_demo_data
from myxmen.services.backup_service import create_backup, list_backups, restore_backup, run_doctor
from myxmen.services.project_service import export_project_bundle, render_project_markdown_report


def cmd_init(args: argparse.Namespace) -> int:
    settings = load_settings()
    settings.ensure_directories()
    conn = connect(settings.db_path)
    try:
        applied = run_migrations(conn)
        org = ensure_canonical_organization(conn)
    finally:
        conn.close()
    print(f"MYXMEN initialized at {settings.db_path}")
    print(f"  Migrations applied: {applied or ['already up to date']}")
    print(f"  Organization seeded: {org['departments']} departments, {org['roles']} roles (Owner: Zak, Commander: Sirfaraz)")
    return 0


def cmd_seed_demo(args: argparse.Namespace) -> int:
    settings = load_settings()
    settings.ensure_directories()
    conn = connect(settings.db_path)
    try:
        run_migrations(conn)
        res = seed_demo_data(conn, settings)
    finally:
        conn.close()
    print(json.dumps(res, indent=2))
    return 0


def cmd_clear_demo(args: argparse.Namespace) -> int:
    settings = load_settings()
    conn = connect(settings.db_path)
    try:
        res = clear_demo_data(conn, actor=ZAK_ACTOR)
    finally:
        conn.close()
    print(json.dumps(res, indent=2))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    env_override: dict[str, str] = {}
    if args.host:
        env_override["MYXMEN_HOST"] = args.host
    if args.port:
        env_override["MYXMEN_PORT"] = str(args.port)
    settings = load_settings(env_override=env_override or None)
    server = create_server(settings)

    if args.seed_demo:
        conn = connect(settings.db_path)
        try:
            seed_demo_data(conn, settings)
        finally:
            conn.close()

    def _shutdown(signum: int, _frame: object) -> None:
        print(f"\nMYXMEN received signal {signum}; shutting down cleanly...", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    url_host = "127.0.0.1" if settings.host in {"0.0.0.0", "::"} else settings.host
    print(f"MYXMEN v{__version__} listening on http://{settings.host}:{settings.port}", flush=True)
    print(f"  Local URL:  http://{url_host}:{settings.port}", flush=True)
    print(f"  Database:   {settings.db_path}", flush=True)
    print(f"  Auth Mode:  {'PIN-Protected' if settings.pin_required else 'Local Owner Mode (loopback only)'}", flush=True)
    print(f"  LLM Spend:  {'ENABLED (' + settings.llm_model + ')' if settings.llm_enabled else 'DISABLED ($0.00 spend guaranteed)'}", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    settings = load_settings()
    report = run_doctor(settings)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


def cmd_backup(args: argparse.Namespace) -> int:
    settings = load_settings()
    res = create_backup(settings, label=args.label, actor=ZAK_ACTOR)
    print(json.dumps(res, indent=2))
    return 0


def cmd_backups(args: argparse.Namespace) -> int:
    settings = load_settings()
    print(json.dumps(list_backups(settings), indent=2))
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    settings = load_settings()
    res = restore_backup(settings, filename=args.filename, actor=ZAK_ACTOR)
    print(json.dumps(res, indent=2))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    settings = load_settings()
    settings.ensure_directories()
    conn = connect(settings.db_path)
    try:
        bundle = export_project_bundle(conn, args.project_id)
    finally:
        conn.close()
    code = bundle["project"]["code"]
    if args.format == "markdown":
        out = Path(args.output) if args.output else settings.export_dir / f"{code}-handover.md"
        out.write_text(render_project_markdown_report(bundle), encoding="utf-8")
    else:
        out = Path(args.output) if args.output else settings.export_dir / f"{code}-export.json"
        out.write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Exported project #{args.project_id} ({code}) to {out}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    settings = load_settings()
    manifest = run_production_build(settings.repo_root)
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="myxmen",
        description="MYXMEN — Standalone Virtual Digital Production Company Operating System",
    )
    parser.add_argument("--version", action="version", version=f"MYXMEN {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize database, run migrations, and seed canonical 33-role roster.")
    p_init.set_defaults(func=cmd_init)

    p_seed = sub.add_parser("seed-demo", help="Seed clearly labeled [DEMO DATA] sample project and feature.")
    p_seed.set_defaults(func=cmd_seed_demo)

    p_clear = sub.add_parser("clear-demo", help="Remove only [DEMO DATA] projects, keeping live owner projects.")
    p_clear.set_defaults(func=cmd_clear_demo)

    p_serve = sub.add_parser("serve", help="Run the MYXMEN local web server and REST API.")
    p_serve.add_argument("--host", default=None, help="Bind host (default from MYXMEN_HOST or 127.0.0.1).")
    p_serve.add_argument("--port", type=int, default=None, help="Bind port (default from MYXMEN_PORT or 8787).")
    p_serve.add_argument("--seed-demo", action="store_true", help="Seed demo data on startup if absent.")
    p_serve.set_defaults(func=cmd_serve)

    p_doc = sub.add_parser("doctor", help="Run health, DB integrity, authority invariant, and environment diagnostics.")
    p_doc.set_defaults(func=cmd_doctor)

    p_bak = sub.add_parser("backup", help="Create a verified hot SQLite backup with SHA-256 checksum.")
    p_bak.add_argument("--label", default="manual", help="Optional backup label.")
    p_bak.set_defaults(func=cmd_backup)

    p_baks = sub.add_parser("backups", help="List available local backups.")
    p_baks.set_defaults(func=cmd_backups)

    p_rest = sub.add_parser("restore", help="Verify checksum & integrity and restore from a backup filename.")
    p_rest.add_argument("filename", help="Backup filename inside MYXMEN_BACKUP_DIR.")
    p_rest.set_defaults(func=cmd_restore)

    p_exp = sub.add_parser("export", help="Export a project bundle as portable JSON or Markdown.")
    p_exp.add_argument("project_id", type=int, help="Numeric project ID.")
    p_exp.add_argument("--format", choices=["json", "markdown"], default="json")
    p_exp.add_argument("--output", default=None, help="Optional output file path.")
    p_exp.set_defaults(func=cmd_export)

    p_bld = sub.add_parser("verify-build", help="Run production build verification, secret scan, and emit dist manifest.")
    p_bld.set_defaults(func=cmd_build)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except MyxmenError as exc:
        print(f"ERROR [{exc.error_code}]: {exc.message}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
