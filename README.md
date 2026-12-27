# Yeelight YLYDD-0056

Home Assistant custom integration for Yeelight YLYDD-0056 Bluetooth string
lights. It sends the verified JSON-RPC power command over BLE.

## Installation

Copy `custom_components/yeelight_ylydd_0056` into Home Assistant's
`custom_components` directory, restart Home Assistant, then add **Yeelight
YLYDD-0056** from Settings > Devices & services. Enter the device's Bluetooth
address. Home Assistant's Bluetooth integration must be configured with an
adapter or Bluetooth proxy that can connect to the lights.

## Controls

The light entity supports power. The `props` messages observed on the notify
characteristic are state reports, not control commands. Brightness, color, and
effect control are not included until their write commands are captured.

The integration keeps an optimistic state for commands sent from Home
Assistant. State changes made in the Yeelight app are not currently reported
back to Home Assistant.

## BLE protocol

Power commands use a Yeelight JSON-RPC `set_power` request, terminated by
CRLF, on write characteristic `0000ae3b-0000-1000-8000-00805f9b34fb`. The
paired `0000ae3c-0000-1000-8000-00805f9b34fb` characteristic returns the RPC
acknowledgment and property notifications. For example:

```json
{"id":1,"method":"set_power","params":["on","sudden",0]}
```

The original BLE inspection probes are in `tools/`.
