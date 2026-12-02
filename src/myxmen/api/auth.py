"""Local Owner Mode and PIN-protected HMAC-SHA256 cookie session authentication."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from http.cookies import SimpleCookie
from typing import Any

from myxmen.config import Settings
from myxmen.domain.constants import COMMANDER_ROLE_SLUG, OWNER_ROLE_SLUG
from myxmen.domain.governance import SIRFARAZ_ACTOR, ZAK_ACTOR, ActorContext
from myxmen.errors import AuthenticationError, ValidationError

SESSION_COOKIE_NAME = "myxmen_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days

AVAILABLE_ACTORS: dict[str, ActorContext] = {
    "zak": ZAK_ACTOR,
    OWNER_ROLE_SLUG: ZAK_ACTOR,
    "sirfaraz": SIRFARAZ_ACTOR,
    COMMANDER_ROLE_SLUG: SIRFARAZ_ACTOR,
    "specialist": ActorContext(
        actor_name="Specialist Operator",
        role_slug="specialist-operator",
        role_tier="SPECIALIST",
    ),
}


def resolve_actor_key(key: str | None) -> ActorContext:
    norm = (key or "zak").strip().lower()
    if norm not in AVAILABLE_ACTORS:
        raise ValidationError(
            f"Unknown actor persona '{key}'. Choose 'zak', 'sirfaraz', or 'specialist'."
        )
    return AVAILABLE_ACTORS[norm]


def _sign(secret: str, payload_b64: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def create_session_token(settings: Settings, actor_key: str = "zak") -> str:
    actor = resolve_actor_key(actor_key)
    payload = {
        "actor": actor.role_slug,
        "iat": int(time.time()),
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = _sign(settings.session_secret, b64)
    return f"{b64}.{sig}"


def verify_session_token(settings: Settings, token: str | None) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    b64, sig = token.rsplit(".", 1)
    expected = _sign(settings.session_secret, b64)
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        raw = base64.urlsafe_b64decode(b64.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


def verify_owner_pin(settings: Settings, provided_pin: str) -> bool:
    if not settings.pin_required:
        return True
    return hmac.compare_digest(provided_pin.strip(), settings.owner_pin)


def extract_cookie_token(cookie_header: str | None) -> str | None:
    if not cookie_header:
        return None
    jar = SimpleCookie()
    try:
        jar.load(cookie_header)
    except Exception:
        return None
    morsel = jar.get(SESSION_COOKIE_NAME)
    return morsel.value if morsel else None


def resolve_request_session(
    settings: Settings,
    *,
    cookie_header: str | None,
    actor_header: str | None,
    auth_header: str | None = None,
) -> tuple[bool, ActorContext]:
    """Resolve authentication status and active ActorContext for an incoming API request.

    - If MYXMEN_OWNER_PIN is configured (mandatory on non-loopback binds), the caller
      must present a valid signed session cookie OR `Authorization: Bearer <PIN>`.
    - In loopback Local Owner Mode with no PIN configured, requests are locally
      authenticated and honor the active persona header or session cookie.
    """
    token = extract_cookie_token(cookie_header)
    session_data = verify_session_token(settings, token)

    authenticated = False
    if not settings.pin_required:
        authenticated = True
    elif session_data is not None:
        authenticated = True
    elif auth_header and auth_header.startswith("Bearer "):
        candidate = auth_header[7:].strip()
        if verify_owner_pin(settings, candidate):
            authenticated = True

    if actor_header:
        actor = resolve_actor_key(actor_header)
    elif session_data and session_data.get("actor"):
        actor = resolve_actor_key(str(session_data["actor"]))
    else:
        actor = ZAK_ACTOR

    return authenticated, actor


def require_authenticated(authenticated: bool) -> None:
    if not authenticated:
        raise AuthenticationError(
            "Authentication required. Unlock MYXMEN with the configured MYXMEN_OWNER_PIN."
        )
