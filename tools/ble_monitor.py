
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

def notification_handler(sender, data):
    print(
        f"[NOTIFY] {sender.uuid}: "
        f"{data.hex(' ')}"
    )

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--address",
        default=os.environ.get("YEELIGHT_BLE_ADDRESS"),
        required="YEELIGHT_BLE_ADDRESS" not in os.environ,
    )
    args = parser.parse_args()
    print("Looking for Yeelight...")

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
                await client.start_notify(
                    uuid, notification_handler
                )
                print(f"Subscribed: {uuid}")
            except Exception as error:
                print(f"Failed {uuid}: {error}")

        print("\nListening for 90 seconds.")
        print("Try pressing the physical controller button.")
        print("Press Ctrl+C to stop.")

        await asyncio.sleep(90)

asyncio.run(main())
