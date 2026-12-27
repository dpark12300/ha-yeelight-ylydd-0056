import asyncio
import argparse
import os
from bleak import BleakClient, BleakScanner

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--address",
        default=os.environ.get("YEELIGHT_BLE_ADDRESS"),
        required="YEELIGHT_BLE_ADDRESS" not in os.environ,
    )
    args = parser.parse_args()
    device = await BleakScanner.find_device_by_address(args.address, timeout=15)

    if device is None:
        print("Device not found. Make sure the lights are powered on.")
        return

    print(f"Found: {device.name}")

    async with BleakClient(device) as client:
        print("\nConnected:", client.is_connected)

        for service in client.services:
            print(f"\nSERVICE: {service.uuid}")

            for char in service.characteristics:
                print(f"  CHARACTERISTIC: {char.uuid}")
                print(f"    Properties: {char.properties}")

                if "read" in char.properties:
                    try:
                        value = await client.read_gatt_char(char)
                        print(f"    Value: {value.hex()}")
                    except Exception as e:
                        print(f"    Read failed: {e}")

asyncio.run(main())