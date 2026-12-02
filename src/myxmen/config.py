"""Runtime configuration loader for MYXMEN.

Supports environment variables and an optional local `.env` file without requiring
third-party packages. Enforces fail-closed security when binding beyond loopback.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from myxmen.errors import ConfigurationError

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _repo_root() -> Path:
    # src/myxmen/config.py -> parents[2] is repository root
    return Path(__file__).resolve().parents[2]


def _parse_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        values[key] = val
    return values


def _resolve_path(raw: str, base_dir: Path) -> Path:
    p = Path(raw).expanduser()
    if p.is_absolute():
        return p
    return (base_dir / p).resolve()


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    web_dir: Path
    host: str
    port: int
    data_dir: Path
    db_path: Path
    backup_dir: Path
    export_dir: Path
    owner_pin: str
    session_secret: str
    llm_enabled: bool
    llm_base_url: str
    llm_model: str
    llm_api_key: str
    llm_timeout_seconds: int

    @property
    def is_loopback(self) -> bool:
        return self.host.strip().lower() in LOOPBACK_HOSTS

    @property
    def pin_required(self) -> bool:
        return bool(self.owner_pin)

    def validate_network_safety(self) -> None:
        """Fail closed if binding on non-loopback without a strong owner PIN."""
        if not self.is_loopback and len(self.owner_pin) < 8:
            raise ConfigurationError(
                "Refusing to bind MYXMEN to non-loopback host "
                f"'{self.host}' without MYXMEN_OWNER_PIN set to at least 8 characters. "
                "Keep MYXMEN_HOST=127.0.0.1 for local-only mode or configure MYXMEN_OWNER_PIN in .env."
            )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.export_dir.mkdir(parents=True, exist_ok=True)


def load_settings(
    base_dir: Path | None = None,
    env_override: dict[str, str] | None = None,
) -> Settings:
    root = (base_dir or _repo_root()).resolve()
    dotenv = _parse_dotenv(root / ".env")

    def get_env(key: str, default: str = "") -> str:
        if env_override is not None and key in env_override:
            return env_override[key]
        if key in os.environ:
            return os.environ[key]
        return dotenv.get(key, default)

    host = get_env("MYXMEN_HOST", "127.0.0.1").strip() or "127.0.0.1"
    raw_port = get_env("MYXMEN_PORT", "8787").strip() or "8787"
    try:
        port = int(raw_port)
        if not (1 <= port <= 65535):
            raise ValueError("port out of range")
    except ValueError as exc:
        raise ConfigurationError(f"Invalid MYXMEN_PORT value: {raw_port!r}") from exc

    data_dir = _resolve_path(get_env("MYXMEN_DATA_DIR", "./data"), root)
    db_path = _resolve_path(
        get_env("MYXMEN_DB_PATH", str(data_dir / "myxmen.db")), root
    )
    backup_dir = _resolve_path(get_env("MYXMEN_BACKUP_DIR", "./backups"), root)
    export_dir = _resolve_path(get_env("MYXMEN_EXPORT_DIR", "./exports"), root)

    owner_pin = get_env("MYXMEN_OWNER_PIN", "").strip()
    session_secret = get_env("MYXMEN_SESSION_SECRET", "").strip()
    if not session_secret:
        session_secret = secrets.token_hex(32)

    llm_enabled = get_env("MYXMEN_LLM_ENABLED", "false").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    llm_base_url = get_env("MYXMEN_LLM_BASE_URL", "http://127.0.0.1:11434/v1").strip()
    llm_model = get_env("MYXMEN_LLM_MODEL", "").strip()
    llm_api_key = get_env("MYXMEN_LLM_API_KEY", "").strip()
    raw_timeout = get_env("MYXMEN_LLM_TIMEOUT_SECONDS", "30").strip() or "30"
    try:
        llm_timeout = max(5, min(300, int(raw_timeout)))
    except ValueError:
        llm_timeout = 30

    web_dir = (root / "web").resolve()
    if not web_dir.exists():
        web_dir = (_repo_root() / "web").resolve()

    return Settings(
        repo_root=root,
        web_dir=web_dir,
        host=host,
        port=port,
        data_dir=data_dir,
        db_path=db_path,
        backup_dir=backup_dir,
        export_dir=export_dir,
        owner_pin=owner_pin,
        session_secret=session_secret,
        llm_enabled=llm_enabled,
        llm_base_url=llm_base_url,
        llm_model=llm_model,
        llm_api_key=llm_api_key,
        llm_timeout_seconds=llm_timeout,
    )
