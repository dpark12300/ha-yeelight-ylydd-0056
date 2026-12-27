# Yeelight YLYDD-0056

Home Assistant custom integration for Yeelight YLYDD-0056 Bluetooth string
lights. It sends the JSON-over-BLE commands observed from the Yeelight app.

## Installation

Copy `custom_components/yeelight_ylydd_0056` into Home Assistant's
`custom_components` directory, restart Home Assistant, then add **Yeelight
YLYDD-0056** from Settings > Devices & services. Enter the device's Bluetooth
address. Home Assistant's Bluetooth integration must be configured with an
adapter or Bluetooth proxy that can connect to the lights.

## Controls

The light entity supports power and the captured built-in effects (custom IDs
3, 17, 39, 42, 47, 97, 98, and 99). Effect names are shown as their numeric
IDs because descriptive names have not been captured. Brightness and color
commands are not included because their protocol has not been verified.

The integration keeps an optimistic state for commands sent from Home
Assistant. State changes made in the Yeelight app are not currently reported
back to Home Assistant.

## BLE protocol

Commands are UTF-8 JSON followed by CRLF and written to characteristic
`0000ae3b-0000-1000-8000-00805f9b34fb`. The paired
`0000ae3c-0000-1000-8000-00805f9b34fb` characteristic provides notifications.
For example:

```json
{"method":"props","params":{"power":"on"}}
```

Effects use the `fx_effect` property, whose value is itself a JSON string:

```json
{"method":"props","params":{"fx_effect":"{\"effect_id\":0,\"custom_id\":3}"}}
```

The original BLE inspection probes are in `tools/`.
