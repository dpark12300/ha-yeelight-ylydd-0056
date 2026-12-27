# Yeelight YLYDD-0056

Home Assistant custom integration for Yeelight YLYDD-0056 Bluetooth string
lights. It sends captured Yeelight JSON-RPC power and effect commands over BLE.

## Installation

Copy `custom_components/yeelight_ylydd_0056` into Home Assistant's
`custom_components` directory, restart Home Assistant, then add **Yeelight
YLYDD-0056** from Settings > Devices & services. Enter the device's Bluetooth
address. Home Assistant's Bluetooth integration must be configured with an
adapter or Bluetooth proxy that can connect to the lights.

## Controls

The light entity supports power and all 23 effects shown in the Yeelight app,
captured from the app's BLE traffic. Their `(effect_id, custom_id)` mappings
are recorded in `custom_components/yeelight_ylydd_0056/const.py`; the app
sends each as `[effect_id, 0, 1, {}]`. Earlier failed guesses had the pair
reversed. Brightness and color controls are not included because their write
commands have not been captured.

The integration keeps an optimistic state for commands sent from Home
Assistant. It keeps a BLE connection open while the integration is loaded,
reconnects after an unexpected disconnect, and closes the connection when the
integration is unloaded. State changes made in the Yeelight app are not
currently reported back to Home Assistant.

## BLE protocol

Power commands use a Yeelight JSON-RPC `set_power` request, terminated by
CRLF, on write characteristic `0000ae3b-0000-1000-8000-00805f9b34fb`. The
paired `0000ae3c-0000-1000-8000-00805f9b34fb` characteristic returns the RPC
acknowledgment and property notifications. For example:

```json
{"id":1,"method":"set_power","params":["on","sudden",0]}
```

The app's captured **Independence Day** effect request is:

```json
{"id":8,"method":"set_fx_effect","params":[80,0,1,{}]}
```

The original BLE inspection probes are in `tools/`. Pass a device address on
the command line or set `YEELIGHT_BLE_ADDRESS`:

```bash
python tools/ble_monitor.py --address AA:BB:CC:DD:EE:FF
# or
YEELIGHT_BLE_ADDRESS=AA:BB:CC:DD:EE:FF python tools/ble_inspector.py
```
