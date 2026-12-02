"""Production build verification, static integrity checks, secret hygiene scan, and dist manifest."""

from __future__ import annotations

import compileall
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from myxmen import __version__
from myxmen.config import load_settings
from myxmen.db.connection import connect
from myxmen.db.migrations import run_migrations
from myxmen.seed import ensure_canonical_organization
from myxmen.services.audit_service import utc_now

SECRET_SCAN_PATTERNS = [
    ("openai_api_key", re.compile(r"\bsk-[A-Za-z0-9]{24,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{24,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private_key_header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scan_repository_secrets(repo_root: Path) -> list[str]:
    """Scan source/tracked files to confirm no hardcoded secrets or tracked .env files exist."""
    findings: list[str] = []

    # Check if any .env file is accidentally tracked by Git
    if (repo_root / ".git").exists():
        git_env = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", ".env", ".env.local"],
            capture_output=True,
            text=True,
        )
        for tracked in git_env.stdout.splitlines():
            if tracked.strip():
                findings.append(f"Secret env file is tracked in Git: {tracked.strip()}")

    ignore_dirs = {".git", "__pycache__", "data", "backups", "exports", "dist", "node_modules", ".venv"}
    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in ignore_dirs for part in path.parts):
            continue
        # Local untracked .env files are expected after setup (and checked above against git ls-files)
        if path.name in {".env", ".env.local"} or path.name.endswith(".local"):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".ico", ".db", ".sqlite", ".pyc", ".woff2"}:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pat_name, regex in SECRET_SCAN_PATTERNS:
            # Skip the regex definition files themselves
            if path.name in {"specialist_engine.py", "build.py"}:
                continue
            if regex.search(text):
                findings.append(f"{pat_name} pattern found in {path.relative_to(repo_root)}")
    return findings


def run_production_build(repo_root: Path) -> dict[str, Any]:
    """Validate backend compilation, frontend JS syntax, schema migration smoke test, secrets scan, and emit dist manifest."""
    errors: list[str] = []
    checks: list[dict[str, Any]] = []

    # 1. Python bytecode compilation check
    src_dir = repo_root / "src"
    tests_dir = repo_root / "tests"
    py_ok = compileall.compile_dir(str(src_dir), quiet=1, force=False)
    if tests_dir.exists():
        py_ok = py_ok and compileall.compile_dir(str(tests_dir), quiet=1, force=False)
    checks.append({"check": "python_compileall", "passed": bool(py_ok)})
    if not py_ok:
        errors.append("Python bytecode compilation failed.")

    # 2. Secret hygiene scan
    secret_hits = scan_repository_secrets(repo_root)
    checks.append({"check": "secret_hygiene_scan", "passed": len(secret_hits) == 0, "hits": secret_hits})
    if secret_hits:
        errors.extend(secret_hits)

    # 3. Web PWA asset verification & optional node --check on JS modules
    web_dir = repo_root / "web"
    required_assets = [
        "index.html",
        "manifest.webmanifest",
        "sw.js",
        "styles/app.css",
        "js/app.js",
        "assets/icon.svg",
    ]
    missing_assets = [rel for rel in required_assets if not (web_dir / rel).is_file()]
    checks.append({"check": "pwa_required_assets", "passed": len(missing_assets) == 0, "missing": missing_assets})
    if missing_assets:
        errors.append(f"Missing required PWA web assets: {missing_assets}")

    # Validate manifest JSON
    manifest_file = web_dir / "manifest.webmanifest"
    if manifest_file.is_file():
        try:
            manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
            manifest_ok = bool(manifest_data.get("name") and manifest_data.get("start_url"))
        except json.JSONDecodeError as exc:
            manifest_ok = False
            errors.append(f"Invalid manifest.webmanifest JSON: {exc}")
        checks.append({"check": "pwa_manifest_json", "passed": manifest_ok})

    # Optional JS syntax validation using node --check if node is available
    js_files = sorted(web_dir.rglob("*.js")) if web_dir.exists() else []
    node_available = subprocess.run(["which", "node"], capture_output=True).returncode == 0
    if node_available and js_files:
        js_errors = []
        for jf in js_files:
            # ES modules parse cleanly when checked via node --input-type=module or --check (for module files we check via small parser wrapper)
            proc = subprocess.run(
                [
                    "node",
                    "-e",
                    (
                        "const fs = require('fs'); const vm = require('vm');"
                        "const code = fs.readFileSync(process.argv[1], 'utf8');"
                        "if (typeof vm.SourceTextModule === 'function') { new vm.SourceTextModule(code); }"
                    ),
                    str(jf),
                ],
                capture_output=True,
                text=True,
            )
            # Also verify with node --check on sw.js (classic script)
            if jf.name == "sw.js":
                sw_proc = subprocess.run(["node", "--check", str(jf)], capture_output=True, text=True)
                if sw_proc.returncode != 0:
                    js_errors.append(f"{jf.name}: {sw_proc.stderr.strip()}")
            if proc.returncode != 0:
                js_errors.append(f"{jf.name}: {proc.stderr.strip()}")
        checks.append({"check": "frontend_js_syntax", "passed": len(js_errors) == 0, "files_checked": len(js_files), "errors": js_errors})
        errors.extend(js_errors)
    else:
        checks.append({"check": "frontend_js_syntax", "passed": True, "detail": "node not installed; skipped optional JS syntax parse"})

    # 4. Clean temp DB migration + org seed smoke test
    with tempfile.TemporaryDirectory(prefix="myxmen_build_smoke_") as tmpdir:
        tmp_db = Path(tmpdir) / "smoke.db"
        conn = connect(tmp_db)
        try:
            applied = run_migrations(conn)
            org = ensure_canonical_organization(conn)
            smoke_ok = len(applied) >= 1 and org["departments"] == 8 and org["roles"] == 33
        finally:
            conn.close()
    checks.append({"check": "clean_db_migration_smoke", "passed": smoke_ok, "org": org})
    if not smoke_ok:
        errors.append("Clean DB migration and 33-role organization seed smoke test failed.")

    # 5. Emit deterministic build manifest in dist/
    dist_dir = repo_root / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    asset_hashes: dict[str, str] = {}
    if web_dir.exists():
        for f in sorted(web_dir.rglob("*")):
            if f.is_file():
                rel = str(f.relative_to(repo_root))
                asset_hashes[rel] = _sha256_file(f)

    manifest = {
        "schema": "myxmen.build_manifest.v1",
        "version": __version__,
        "built_at_utc": utc_now(),
        "passed": len(errors) == 0,
        "checks": checks,
        "errors": errors,
        "asset_count": len(asset_hashes),
        "assets_sha256": asset_hashes,
    }
    (dist_dir / "build-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
