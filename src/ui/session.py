"""Streamlit session-state helpers (one isolated AssistantSession per browser session)."""

from __future__ import annotations

import hashlib
from typing import Any

import streamlit as st

from src.config import Settings
from src.errors import ConfigError
from src.session import AssistantSession

SESSION_KEY = "ida_assistant_session"
UI_KEY = "ida_ui_state"
SETTINGS_KEY = "ida_settings"


def _default_ui_state() -> dict[str, Any]:
    return {
        "processed": {},  # file signature -> "added" | "duplicate" | "rejected"
        "uploader_nonce": 0,
        "messages": [],  # ingest feedback for the latest batch
        "provider_switch_error": None,
    }


def get_settings() -> Settings:
    """Load settings once per browser session; raise ConfigError if invalid."""
    if SETTINGS_KEY not in st.session_state:
        try:
            st.session_state[SETTINGS_KEY] = Settings.from_env()
        except ConfigError as exc:
            st.session_state[SETTINGS_KEY] = exc
    value = st.session_state[SETTINGS_KEY]
    if isinstance(value, ConfigError):
        raise value
    return value


def get_session() -> AssistantSession:
    """Return this browser session's AssistantSession, creating it on first use."""
    if st.session_state.get(SESSION_KEY) is None:
        settings = get_settings()
        st.session_state[SESSION_KEY] = AssistantSession(settings)
    return st.session_state[SESSION_KEY]


def get_ui_state() -> dict[str, Any]:
    if st.session_state.get(UI_KEY) is None:
        st.session_state[UI_KEY] = _default_ui_state()
    return st.session_state[UI_KEY]


def file_signature(name: str, data: bytes) -> str:
    digest = hashlib.sha256()
    digest.update(name.encode("utf-8", errors="replace"))
    digest.update(b"\x00")
    digest.update(hashlib.sha256(data).digest())
    return digest.hexdigest()


def reset_session() -> None:
    """Clear the active session's documents, index, chat and upload references."""
    session = st.session_state.get(SESSION_KEY)
    if isinstance(session, AssistantSession):
        session.clear()

    ui = get_ui_state()
    nonce = int(ui.get("uploader_nonce", 0)) + 1
    # Remove file-uploader widget state from previous runs so uploaded bytes are
    # no longer referenced by this browser session's state.
    for key in [k for k in list(st.session_state.keys()) if isinstance(k, str) and k.startswith("uploader_")]:
        try:
            del st.session_state[key]
        except Exception:
            pass
    # The cloud-consent checkbox must start unchecked again after a reset.
    try:
        if "cloud_consent_cb" in st.session_state:
            del st.session_state["cloud_consent_cb"]
    except Exception:
        pass
    fresh = _default_ui_state()
    fresh["uploader_nonce"] = nonce
    st.session_state[UI_KEY] = fresh


__all__ = [
    "SESSION_KEY",
    "SETTINGS_KEY",
    "UI_KEY",
    "file_signature",
    "get_session",
    "get_settings",
    "get_ui_state",
    "reset_session",
]
