"""Encoding for the YLYDD-0056 JSON-over-BLE protocol."""

import json
from collections.abc import Mapping
from typing import Any


def encode_props(params: Mapping[str, Any]) -> bytes:
    """Encode a Yeelight props command terminated with CRLF."""
    message = {"method": "props", "params": params}
    return (json.dumps(message, separators=(",", ":")) + "\r\n").encode("utf-8")


def encode_effect(custom_id: int) -> bytes:
    """Encode a command selecting one of the light's custom effects."""
    effect = json.dumps(
        {"effect_id": 0, "custom_id": custom_id},
        separators=(",", ":"),
    )
    return encode_props({"fx_effect": effect})
