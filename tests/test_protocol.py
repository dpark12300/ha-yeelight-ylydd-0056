"""Tests for the YLYDD-0056 command encoder."""

import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PROTOCOL_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "yeelight_ylydd_0056"
    / "protocol.py"
)
_PROTOCOL_SPEC = spec_from_file_location("yeelight_protocol", _PROTOCOL_PATH)
if _PROTOCOL_SPEC is None or _PROTOCOL_SPEC.loader is None:
    raise RuntimeError("Could not load Yeelight protocol module")
_PROTOCOL_MODULE = module_from_spec(_PROTOCOL_SPEC)
_PROTOCOL_SPEC.loader.exec_module(_PROTOCOL_MODULE)
encode_effect = _PROTOCOL_MODULE.encode_effect
encode_props = _PROTOCOL_MODULE.encode_props


class ProtocolTests(unittest.TestCase):
    """Verify commands against captured Yeelight BLE payloads."""

    def test_encode_power_command(self) -> None:
        """Power commands match the captured JSON and CRLF terminator."""
        self.assertEqual(
            encode_props({"power": "on"}),
            b'{"method":"props","params":{"power":"on"}}\r\n',
        )

    def test_encode_effect_command(self) -> None:
        """The effect parameter is a JSON string nested in the props object."""
        self.assertEqual(
            encode_effect(3),
            b'{"method":"props","params":{"fx_effect":"{\\"effect_id\\":0,'
            b'\\"custom_id\\":3}"}}\r\n',
        )


if __name__ == "__main__":
    unittest.main()
