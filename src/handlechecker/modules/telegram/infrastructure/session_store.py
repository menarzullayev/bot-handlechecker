"""Session fayllari va .env slot boshqaruvi."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from handlechecker.shared.infrastructure.config import PROJECT_ROOT, get_settings

SESSIONS_DIR = PROJECT_ROOT / "data" / "sessions"
ENV_PATH = PROJECT_ROOT / ".env"
SESSION_ENV_RE = re.compile(r"^HC_SESSION_(\d+)=(.*)$")


def _slot_key(slot: int) -> str:
    if slot < 1:
        raise ValueError(f"slot >= 1 bo'lishi kerak, got {slot}")
    return f"HC_SESSION_{slot}"


def env_session_value(slot: int) -> str:
    prefix = f"HC_SESSION_{slot}="
    if not ENV_PATH.is_file():
        return ""
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
    return ""


def slot_configured(slot: int) -> bool:
    return bool(env_session_value(slot) or session_file_path(slot).is_file())


def discover_slot_numbers() -> list[int]:
    slots: set[int] = set()
    if ENV_PATH.is_file():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            match = SESSION_ENV_RE.match(line.strip())
            if match and match.group(2).strip():
                slots.add(int(match.group(1)))
    if SESSIONS_DIR.is_dir():
        for path in SESSIONS_DIR.glob("slot_*.session.txt"):
            match = re.match(r"slot_(\d+)\.session\.txt$", path.name)
            if match:
                slots.add(int(match.group(1)))
    return sorted(slots)


def session_string_for_slot(slot: int) -> str:
    value = env_session_value(slot).strip()
    if not value:
        path = session_file_path(slot)
        if path.is_file():
            value = path.read_text(encoding="utf-8").strip()
    return value


def load_all_session_strings() -> list[str]:
    return [s for _, s in load_sessions_with_slots()]


def load_sessions_with_slots() -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for slot in discover_slot_numbers():
        value = session_string_for_slot(slot)
        if value:
            out.append((slot, value))
    return out


def session_file_path(slot: int) -> Path:
    return SESSIONS_DIR / f"slot_{slot}.session.txt"


def meta_file_path(slot: int) -> Path:
    return SESSIONS_DIR / f"slot_{slot}.meta.json"


def find_next_empty_slot() -> int:
    slot = 1
    while slot_configured(slot):
        slot += 1
    return slot


def list_sessions() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for slot in discover_slot_numbers():
        meta_path = meta_file_path(slot)
        meta: dict[str, Any] = {}
        if meta_path.is_file():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        rows.append(
            {
                "slot": slot,
                "configured": True,
                "telegram_id": meta.get("telegram_id"),
                "phone": meta.get("phone"),
                "username": meta.get("username"),
                "first_name": meta.get("first_name"),
                "saved_at": meta.get("saved_at"),
            }
        )
    return rows


def _update_env_slot(slot: int, session_string: str) -> None:
    key = _slot_key(slot)
    prefix = f"{key}="
    lines: list[str] = []
    if ENV_PATH.is_file():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    replaced = False
    out: list[str] = []
    for line in lines:
        if line.startswith(prefix):
            out.append(f"{prefix}{session_string}")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append(f"{prefix}{session_string}")
    ENV_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")
    get_settings.cache_clear()


def save_session(
    slot: int,
    session_string: str,
    *,
    telegram_id: int,
    phone: str | None = None,
    username: str | None = None,
    first_name: str | None = None,
    is_premium: bool = False,
    method: str,
) -> Path:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    path = session_file_path(slot)
    path.write_text(session_string.strip() + "\n", encoding="utf-8")
    path.chmod(0o600)

    meta = {
        "slot": slot,
        "telegram_id": telegram_id,
        "phone": phone,
        "username": username,
        "first_name": first_name,
        "is_premium": is_premium,
        "method": method,
        "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "session_file": str(path),
    }
    meta_file_path(slot).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _update_env_slot(slot, session_string.strip())
    return path


def resolve_slot(explicit: int | None) -> int:
    if explicit is not None:
        _slot_key(explicit)
        return explicit
    return find_next_empty_slot()


def phone_digits(phone: str) -> str:
    return re.sub(r"\D", "", phone.strip())
