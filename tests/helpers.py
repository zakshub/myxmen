"""Isolated test harness helper for MYXMEN unit and HTTP API integration tests."""

from __future__ import annotations

import json
import socket
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from myxmen.api.server import MyxmenHTTPServer
from myxmen.config import Settings, load_settings


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TestServerHarness:
    """Starts a real MyxmenHTTPServer against an isolated temporary SQLite database."""

    def __init__(self, tmpdir: Path, env_extra: dict[str, str] | None = None) -> None:
        self.tmpdir = tmpdir
        self.port = _free_port()
        env = {
            "MYXMEN_HOST": "127.0.0.1",
            "MYXMEN_PORT": str(self.port),
            "MYXMEN_DATA_DIR": str(tmpdir / "data"),
            "MYXMEN_DB_PATH": str(tmpdir / "data" / "myxmen_test.db"),
            "MYXMEN_BACKUP_DIR": str(tmpdir / "backups"),
            "MYXMEN_EXPORT_DIR": str(tmpdir / "exports"),
            "MYXMEN_OWNER_PIN": "",
            "MYXMEN_LLM_ENABLED": "false",
        }
        if env_extra:
            env.update(env_extra)
        self.settings: Settings = load_settings(env_override=env)
        self.server: MyxmenHTTPServer | None = None
        self.thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        self.server = MyxmenHTTPServer(self.settings)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        if self.thread:
            self.thread.join(timeout=5)
            self.thread = None

    def request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        *,
        actor: str | None = "zak",
        headers: dict[str, str] | None = None,
    ) -> tuple[int, Any, dict[str, str]]:
        url = self.base_url + path
        req_headers: dict[str, str] = {"Accept": "application/json"}
        if actor:
            req_headers["X-Myxmen-Actor"] = actor
        if headers:
            req_headers.update(headers)
        data = None
        if body is not None:
            req_headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                ctype = resp.headers.get("Content-Type", "")
                parsed = json.loads(raw) if "application/json" in ctype else raw
                return resp.status, parsed, dict(resp.headers.items())
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw
            return exc.code, parsed, dict(exc.headers.items())
