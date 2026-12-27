
import asyncio
import json
from bleak import BleakClient, BleakScanner

ADDRESS = "F8:24:41:3A:C2:99"
CHARACTERISTIC = "0000ae3c-0000-1000-8000-00805f9b34fb"

last_effect = None

def notification_handler(sender, data):
    global last_effect

    try:
        message = json.loads(data.decode().strip())
        params = message.get("params", {})
        effect = json.loads(params["fx_effect"])

        effect_id = effect.get("effect_id")
        custom_id = effect.get("custom_id")

        current = (effect_id, custom_id)

        if current != last_effect:
            print(
                f"Effect changed: "
                f"effect_id={effect_id}, "
                f"custom_id={custom_id}"
            )
            last_effect = current

    except (ValueError, KeyError, TypeError) as error:
        print(f"Unparsed notification: {data.hex()} ({error})")


async def main():
    device = await BleakScanner.find_device_by_address(
        ADDRESS, timeout=15
    )

    if device is None:
        print("Device not found.")
        return

    async with BleakClient(device) as client:
        await client.start_notify(
            CHARACTERISTIC, notification_handler
        )

        print("Listening for effect changes.")
        print("Press the physical button ONE time per effect.")
        print("Wait for each notification before pressing again.")
        print("Ctrl+C to stop.")

        await asyncio.sleep(180)


asyncio.run(main())
