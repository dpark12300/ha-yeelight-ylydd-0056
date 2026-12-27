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
parse_notification = _PROTOCOL_MODULE.parse_notification
parse_state_update = _PROTOCOL_MODULE.parse_state_update
_CONSTANTS_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "yeelight_ylydd_0056"
    / "const.py"
)
_CONSTANTS_SPEC = spec_from_file_location("yeelight_constants", _CONSTANTS_PATH)
if _CONSTANTS_SPEC is None or _CONSTANTS_SPEC.loader is None:
    raise RuntimeError("Could not load Yeelight constants")
_CONSTANTS_MODULE = module_from_spec(_CONSTANTS_SPEC)
_CONSTANTS_SPEC.loader.exec_module(_CONSTANTS_MODULE)
EFFECTS = _CONSTANTS_MODULE.EFFECTS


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
            encode_effect(*EFFECTS["Rainbow"]),
            b'{"id":1,"method":"set_fx_effect","params":[47,0,1,{}]}\r\n',
        )

    def test_effect_mappings_match_official_app_capture(self) -> None:
        """Effect names map to the IDs captured from the Yeelight app."""
        self.assertEqual(
            EFFECTS,
            {
                "Halloween": (72, 0),
                "Christmas": (81, 0),
                "Warm Glow": (97, 0),
                "Birthday Party": (74, 0),
                "Independence Day": (80, 0),
                "Valentine's day": (73, 0),
                "Snow White": (99, 0),
                "Candy Cane": (98, 0),
                "Dreamscape": (79, 0),
                "Ocean Waves": (42, 0),
                "Summer": (78, 0),
                "Cozy": (76, 0),
                "Starry Sky": (77, 0),
                "Winter": (39, 0),
                "Shooting Star": (5, 0),
                "Rainbow": (47, 0),
                "Moonlight": (93, 0),
                "Palette": (96, 0),
                "Kaleidoscope": (95, 0),
                "Flower Sea": (91, 0),
                "Wonderland": (94, 0),
                "Neon": (92, 0),
                "Magic": (90, 0),
            },
        )

    def test_parse_notification_rejects_malformed_json(self) -> None:
        """Malformed and non-object notification payloads are ignored."""
        self.assertIsNone(parse_notification(b"{"))
        self.assertIsNone(parse_notification(b"[1,2,3]"))

    def test_parse_power_state_notification(self) -> None:
        """Power property notifications update integration state."""
        self.assertEqual(
            parse_state_update({"params": {"power": "on"}}),
            {"is_on": True},
        )
        self.assertEqual(
            parse_state_update({"params": {"power": "off"}}),
            {"is_on": False},
        )

    def test_parse_effect_state_notification(self) -> None:
        """Captured effect property notifications map to effect IDs."""
        message = {
            "params": {
                "fx_effect": '{"effect_id":47,"custom_id":0}'
            }
        }
        self.assertEqual(
            parse_state_update(message),
            {"effect": (47, 0)},
        )


if __name__ == "__main__":
    unittest.main()
