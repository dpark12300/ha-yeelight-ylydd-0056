"""Encoding for the YLYDD-0056 JSON-over-BLE protocol."""

import json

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
