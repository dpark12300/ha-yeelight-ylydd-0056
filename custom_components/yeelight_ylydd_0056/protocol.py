"""Encoding for the YLYDD-0056 JSON-over-BLE protocol."""

import json
from typing import Any

COMMAND_ID = 1


def encode_power(is_on: bool) -> bytes:
    """Encode a Yeelight set_power request terminated with CRLF."""
    message = {
        "id": COMMAND_ID,
        "method": "set_power",
        "params": ["on" if is_on else "off", "sudden", 0],
    }
    return (json.dumps(message, separators=(",", ":")) + "\r\n").encode("utf-8")


def encode_effect(effect_id: int, custom_id: int) -> bytes:
    """Encode a captured set_fx_effect request."""
    message = {
        "id": COMMAND_ID,
        "method": "set_fx_effect",
        "params": [effect_id, custom_id, 1, {}],
    }
    return (json.dumps(message, separators=(",", ":")) + "\r\n").encode("utf-8")


def parse_notification(data: bytes | bytearray) -> dict[str, Any] | None:
    """Parse a complete Yeelight JSON notification."""
    try:
        message = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return message if isinstance(message, dict) else None


def parse_state_update(message: dict[str, Any]) -> dict[str, Any]:
    """Extract power and effect state from a Yeelight notification."""
    params = message.get("params")
    if not isinstance(params, dict):
        return {}

    state: dict[str, Any] = {}
    power = params.get("power")
    if power in ("on", "off"):
        state["is_on"] = power == "on"

    fx_effect = params.get("fx_effect")
    if isinstance(fx_effect, str):
        try:
            fx_effect = json.loads(fx_effect)
        except json.JSONDecodeError:
            fx_effect = None
    if isinstance(fx_effect, dict):
        effect_id = fx_effect.get("effect_id")
        custom_id = fx_effect.get("custom_id")
        if isinstance(effect_id, int):
            state["effect"] = (
                effect_id,
                custom_id if isinstance(custom_id, int) else 0,
            )
    return state
