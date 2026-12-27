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
encode_power = _PROTOCOL_MODULE.encode_power


class ProtocolTests(unittest.TestCase):
    """Verify commands against captured Yeelight BLE payloads."""

    def test_encode_power_on_command(self) -> None:
        """The verified Yeelight JSON-RPC on command is correctly framed."""
        self.assertEqual(
            encode_power(True),
            b'{"id":1,"method":"set_power","params":["on","sudden",0]}\r\n',
        )

    def test_encode_power_off_command(self) -> None:
        """The off command has the corresponding power value."""
        self.assertEqual(
            encode_power(False),
            b'{"id":1,"method":"set_power","params":["off","sudden",0]}\r\n',
        )

    def test_encode_captured_effect_command(self) -> None:
        """Effect writes match the captured Yeelight RPC structure."""
        self.assertEqual(
            encode_effect(80, 0),
            b'{"id":1,"method":"set_fx_effect","params":[80,0,1,{}]}\r\n',
        )
        self.assertEqual(
            encode_effect(0, 3),
            b'{"id":1,"method":"set_fx_effect","params":[0,3,1,{}]}\r\n',
        )


if __name__ == "__main__":
    unittest.main()
