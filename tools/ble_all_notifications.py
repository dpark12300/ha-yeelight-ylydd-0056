
import asyncio
import argparse
import os
from bleak import BleakClient, BleakScanner

NOTIFY_UUIDS = [
    "0000ae02-0000-1000-8000-00805f9b34fb",
    "0000fe89-0000-1000-8000-00805f9b34fb",
    "0000ae3c-0000-1000-8000-00805f9b34fb",
    "0000ae3e-0000-1000-8000-00805f9b34fb",
]

def handler(sender, data):
    raw = bytes(data)
    try:
        decoded = raw.decode("utf-8").strip()
    except UnicodeDecodeError:
        decoded = "<binary>"

    print(f"\n[{sender.uuid}]")
    print(f"HEX: {raw.hex(' ')}")
    print(f"DATA: {decoded}")

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--address",
        default=os.environ.get("YEELIGHT_BLE_ADDRESS"),
        required="YEELIGHT_BLE_ADDRESS" not in os.environ,
    )
    args = parser.parse_args()
    device = await BleakScanner.find_device_by_address(
        args.address, timeout=15
    )

    if device is None:
        print("Device not found.")
        return

    async with BleakClient(device) as client:
        print("Connected!")

        for uuid in NOTIFY_UUIDS:
            try:
                await client.start_notify(uuid, handler)
                print(f"Subscribed: {uuid}")
            except Exception as error:
                print(f"Could not subscribe to {uuid}: {error}")

        print("\nNow test:")
        print("1. Short physical button press")
        print("2. Another short press")
        print("3. Long physical button press")
        print("4. Wait for any additional notifications")

        await asyncio.sleep(90)

asyncio.run(main())
