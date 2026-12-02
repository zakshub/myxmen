"""Communication adapter registry for MYXMEN Human Collaboration (Milestone 4).

Provides an active Local Inbox adapter and clearly labeled PENDING/MOCK stubs
for WhatsApp, Microsoft Teams, and Email — never sending external messages
without owner credentials and explicit authorization.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CommsAdapterDescriptor:
    id: str
    name: str
    status: str  # active | pending_authorization
    is_mock: bool
    supports_live_send: bool
    description: str
    requirements_to_enable: str


COMMS_ADAPTERS: tuple[CommsAdapterDescriptor, ...] = (
    CommsAdapterDescriptor(
        id="local_inbox",
        name="MYXMEN Local Operational Inbox",
        status="active",
        is_mock=False,
        supports_live_send=True,
        description="Persisted local briefing, escalation alert, and meeting record channel stored in SQLite.",
        requirements_to_enable="Enabled by default (local-only, zero external dependencies).",
    ),
    CommsAdapterDescriptor(
        id="whatsapp_business",
        name="WhatsApp Integration Adapter",
        status="pending_authorization",
        is_mock=True,
        supports_live_send=False,
        description="Stub adapter reserved for future WhatsApp briefing and approval notifications. Does NOT send real messages.",
        requirements_to_enable="Requires explicit Zak authorization, verified Meta Cloud API / WhatsApp credentials, and consent policy.",
    ),
    CommsAdapterDescriptor(
        id="microsoft_teams",
        name="Microsoft Teams Adapter",
        status="pending_authorization",
        is_mock=True,
        supports_live_send=False,
        description="Stub adapter reserved for future Teams meeting scheduling and channel updates. Does NOT connect externally.",
        requirements_to_enable="Requires explicit Zak authorization and Microsoft Graph OAuth tenant credentials.",
    ),
    CommsAdapterDescriptor(
        id="email_smtp",
        name="Email (SMTP/IMAP) Adapter",
        status="pending_authorization",
        is_mock=True,
        supports_live_send=False,
        description="Stub adapter reserved for future stakeholder email summaries. Does NOT send real email.",
        requirements_to_enable="Requires explicit Zak authorization and owner-supplied SMTP credentials.",
    ),
)


def list_comms_adapters() -> list[dict]:
    return [asdict(a) for a in COMMS_ADAPTERS]


def is_valid_comms_adapter(adapter_id: str) -> bool:
    return any(a.id == adapter_id for a in COMMS_ADAPTERS)
