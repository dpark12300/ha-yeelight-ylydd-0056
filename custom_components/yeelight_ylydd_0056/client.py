"""Persistent BLE client for Yeelight YLYDD-0056."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID

from bleak import BleakClient
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.service import BleakGATTServiceCollection
from bleak.exc import BleakError
from bleak_retry_connector import (
    clear_cache,
    close_stale_connections,
    establish_connection,
    wait_for_device_to_reappear,
)

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import NOTIFY_CHARACTERISTIC, WRITE_CHARACTERISTIC
from .protocol import COMMAND_ID, parse_notification, parse_state_update

_LOGGER = logging.getLogger(__name__)

SERVICE_DISCOVERY_TIMEOUT = 5
SERVICE_DISCOVERY_NOT_READY = "Service Discovery has not been performed yet"
RECONNECT_DELAYS = (1, 2, 4, 8, 16)


class YeelightBleClient:
    """Keep one BLE connection open for the config entry's lifetime."""

    def __init__(self, hass: HomeAssistant, address: str) -> None:
        """Initialize the client manager."""
        self._hass = hass
        self._address = address
        self._client: BleakClient | None = None
        self._write_characteristic: BleakGATTCharacteristic | None = None
        self._write_response = True
        self._pending_reply: asyncio.Future[None] | None = None
        self._lock = asyncio.Lock()
        self._cleanup_tasks: dict[BleakClient, asyncio.Task[None]] = {}
        self._reconnect_task: asyncio.Task[None] | None = None
        self._closed = False
        self._notification_buffer = bytearray()
        self._state_listeners: set[Callable[[dict[str, Any]], None]] = set()

    def async_add_state_listener(
        self, listener: Callable[[dict[str, Any]], None]
    ) -> Callable[[], None]:
        """Add a state-change listener and return a remover."""
        self._state_listeners.add(listener)

        def remove_listener() -> None:
            self._state_listeners.discard(listener)

        return remove_listener

    def _async_notify_state(self, state: dict[str, Any]) -> None:
        """Notify all listeners of a state update."""
        for listener in tuple(self._state_listeners):
            listener(state)

    async def async_connect(self) -> None:
        """Connect and prepare GATT characteristics and notifications."""
        async with self._lock:
            await self._async_ensure_connected()

    async def async_send(self, commands: list[bytes]) -> None:
        """Send commands over the persistent connection and await each reply."""
        async with self._lock:
            client = await self._async_ensure_connected()
            characteristic = self._write_characteristic
            if characteristic is None:
                raise HomeAssistantError(
                    "Yeelight command characteristic is unavailable"
                )

            loop = asyncio.get_running_loop()
            try:
                for command in commands:
                    reply: asyncio.Future[None] = loop.create_future()
                    self._pending_reply = reply
                    try:
                        await client.write_gatt_char(
                            characteristic, command, response=self._write_response
                        )
                        await asyncio.wait_for(reply, timeout=5)
                    except TimeoutError as err:
                        raise HomeAssistantError(
                            "Timed out waiting for a Yeelight command response"
                        ) from err
                    finally:
                        self._pending_reply = None
            except BleakError as err:
                _LOGGER.debug(
                    "Bleak operation failed for Yeelight %s: %s",
                    self._address,
                    err,
                    exc_info=True,
                )
                await self._async_disconnect(client)
                raise HomeAssistantError(
                    f"Unable to send a command to Yeelight {self._address}: {err}"
                ) from err

    async def async_close(self) -> None:
        """Disconnect and prevent the client from reconnecting."""
        self._closed = True
        if self._reconnect_task is not None:
            self._reconnect_task.cancel()
            await asyncio.gather(self._reconnect_task, return_exceptions=True)
        async with self._lock:
            if self._client is not None:
                await self._async_disconnect(self._client)
        await self._async_wait_for_cleanup()

    async def _async_ensure_connected(
        self, *, cache_retry: bool = True
    ) -> BleakClient:
        """Return the connected client, reconnecting and preparing GATT as needed."""
        if self._closed:
            raise HomeAssistantError("The Yeelight Bluetooth client is closed")
        if (
            self._client is not None
            and self._client.is_connected
            and self._write_characteristic is not None
        ):
            return self._client
        if self._client is not None:
            await self._async_disconnect(self._client)

        device = bluetooth.async_ble_device_from_address(
            self._hass, self._address, connectable=True
        )
        if device is None:
            raise HomeAssistantError(
                f"Yeelight {self._address} is not reachable over Bluetooth"
            )

        await close_stale_connections(device)
        client = await establish_connection(
            BleakClient,
            device,
            f"Yeelight YLYDD-0056 ({self._address})",
            disconnected_callback=self._on_disconnect,
            max_attempts=3,
            timeout=15,
        )
        keep_client = False
        try:
            loop = asyncio.get_running_loop()
            deadline = loop.time() + SERVICE_DISCOVERY_TIMEOUT
            service_collection: BleakGATTServiceCollection | None = None
            service_discovery_error: BleakError | None = None
            characteristic: BleakGATTCharacteristic | None = None
            while True:
                try:
                    service_collection = client.services
                except BleakError as err:
                    if SERVICE_DISCOVERY_NOT_READY not in str(err):
                        raise
                    service_discovery_error = err
                else:
                    service_discovery_error = None
                    characteristic = service_collection.get_characteristic(
                        UUID(WRITE_CHARACTERISTIC)
                    )

                if characteristic is not None or loop.time() >= deadline:
                    break
                await asyncio.sleep(0.1)

            services = (
                [
                    (service.uuid, [char.uuid for char in service.characteristics])
                    for service in service_collection
                ]
                if service_collection is not None
                else []
            )
            _LOGGER.debug(
                "Connected to Yeelight %s; discovered GATT services and "
                "characteristics: %s",
                self._address,
                services,
            )
            if characteristic is None:
                if cache_retry and (service_collection is None or not services):
                    await self._async_disconnect(client)
                    if not await clear_cache(self._address):
                        raise HomeAssistantError(
                            "Yeelight GATT services are empty and the BlueZ "
                            "service cache could not be cleared"
                        )
                    if not await wait_for_device_to_reappear(
                        device, SERVICE_DISCOVERY_TIMEOUT
                    ):
                        raise HomeAssistantError(
                            "Yeelight disappeared from BlueZ after clearing its "
                            "service cache"
                        )
                    _LOGGER.debug(
                        "Cleared the BlueZ service cache for Yeelight %s; "
                        "retrying GATT discovery once",
                        self._address,
                    )
                    return await self._async_ensure_connected(cache_retry=False)

                if service_collection is None and service_discovery_error is not None:
                    raise HomeAssistantError(
                        "Yeelight GATT service discovery did not complete: "
                        f"{service_discovery_error}"
                    ) from service_discovery_error
                discovered = sorted(
                    {
                        str(char.uuid)
                        for service in service_collection
                        for char in service.characteristics
                    }
                ) if service_collection is not None else []
                found = ", ".join(discovered) if discovered else "none"
                raise HomeAssistantError(
                    "Yeelight command characteristic "
                    f"{WRITE_CHARACTERISTIC} was not found "
                    "after GATT service discovery "
                    f"(discovered characteristics: {found})"
                )

            if "write-without-response" in characteristic.properties:
                response = False
            elif "write" in characteristic.properties:
                response = True
            else:
                raise HomeAssistantError(
                    "Yeelight command characteristic is not writable"
                )

            self._client = client
            self._write_characteristic = characteristic
            self._write_response = response
            await client.start_notify(
                NOTIFY_CHARACTERISTIC, self._handle_notification
            )
            if not client.is_connected:
                raise HomeAssistantError(
                    f"Yeelight {self._address} disconnected during setup"
                )
            keep_client = True
            return client
        finally:
            if not keep_client:
                await self._async_disconnect(client)

    def _on_disconnect(self, client: BleakClient) -> None:
        """Move Bleak disconnect callbacks onto Home Assistant's event loop."""
        self._hass.loop.call_soon_threadsafe(self._handle_disconnect, client)

    def _handle_disconnect(self, client: BleakClient) -> None:
        """Clean up a disconnected client and reconnect if it was current."""
        if self._client is not client:
            self._schedule_disconnect(client)
            return

        self._client = None
        self._write_characteristic = None
        if self._pending_reply is not None and not self._pending_reply.done():
            self._pending_reply.set_exception(
                HomeAssistantError(f"Yeelight {self._address} disconnected")
            )
        cleanup_task = self._schedule_disconnect(client)
        if not self._closed and (
            self._reconnect_task is None or self._reconnect_task.done()
        ):
            self._reconnect_task = self._hass.async_create_task(
                self._async_reconnect(cleanup_task)
            )

    async def _async_reconnect(self, cleanup_task: asyncio.Task[None]) -> None:
        """Attempt to restore the persistent connection after a disconnect."""
        try:
            await asyncio.shield(cleanup_task)
            delay_index = 0
            while not self._closed:
                delay = RECONNECT_DELAYS[
                    min(delay_index, len(RECONNECT_DELAYS) - 1)
                ]
                if self._closed:
                    return
                try:
                    async with self._lock:
                        await self._async_ensure_connected()
                    _LOGGER.info(
                        "Reconnected to Yeelight %s", self._address
                    )
                    return
                except (BleakError, HomeAssistantError) as err:
                    _LOGGER.warning(
                        "Unable to reconnect to Yeelight %s: %s",
                        self._address,
                        err,
                    )
                await asyncio.sleep(delay)
                delay_index += 1
        except (BleakError, HomeAssistantError) as err:
            _LOGGER.warning(
                "Unable to reconnect to Yeelight %s: %s", self._address, err
            )
        finally:
            if self._reconnect_task is asyncio.current_task():
                self._reconnect_task = None

    def _schedule_disconnect(self, client: BleakClient) -> asyncio.Task[None]:
        """Retain backend cleanup independently from its caller's cancellation."""
        if task := self._cleanup_tasks.get(client):
            return task

        async def cleanup() -> None:
            try:
                await client.disconnect()
            except (BleakError, TimeoutError, RuntimeError) as err:
                _LOGGER.debug(
                    "BLE cleanup failed for Yeelight %s: %s", self._address, err
                )

        task = self._hass.async_create_task(cleanup())
        self._cleanup_tasks[client] = task

        def cleanup_finished(finished: asyncio.Task[None]) -> None:
            if self._cleanup_tasks.get(client) is finished:
                self._cleanup_tasks.pop(client)

        task.add_done_callback(cleanup_finished)
        if task.done():
            cleanup_finished(task)
        return task

    async def _async_wait_for_cleanup(self) -> None:
        """Wait for all owned BLE backend cleanup tasks to finish."""
        while self._cleanup_tasks:
            for client, task in tuple(self._cleanup_tasks.items()):
                if task.done():
                    self._cleanup_tasks.pop(client, None)
            if self._cleanup_tasks:
                await asyncio.shield(
                    asyncio.gather(*tuple(self._cleanup_tasks.values()))
                )

    def _handle_notification(self, sender: Any, data: bytearray) -> None:
        """Resolve the current command from its Yeelight JSON-RPC response."""
        del sender
        self._notification_buffer.extend(data)
        while b"\r\n" in self._notification_buffer:
            frame, _, remainder = self._notification_buffer.partition(b"\r\n")
            self._notification_buffer = bytearray(remainder)
            if not frame.strip():
                continue
            self._handle_notification_frame(bytes(frame))

        # Some platforms deliver already-terminated or newline-free JSON
        # notifications. Parse one complete document once the framing is
        # unambiguous by trying it as a standalone frame.
        if self._notification_buffer:
            frame = bytes(self._notification_buffer).strip()
            try:
                message = parse_notification(frame)
            except (UnicodeDecodeError, json.JSONDecodeError):
                message = None
            if message is not None:
                self._notification_buffer.clear()
                self._handle_notification_frame(frame)

    def _handle_notification_frame(self, frame: bytes) -> None:
        """Process one complete notification frame."""
        message = parse_notification(frame)
        if message is None:
            return

        state = parse_state_update(message)
        if state:
            self._async_notify_state(state)

        reply = self._pending_reply
        if reply is None or reply.done() or message.get("id") != COMMAND_ID:
            return
        error = message.get("error")
        if isinstance(error, dict):
            reply.set_exception(
                HomeAssistantError(
                    str(error.get("message", "Yeelight rejected the command"))
                )
            )
        elif message.get("result") == ["ok"]:
            reply.set_result(None)
        else:
            reply.set_exception(
                HomeAssistantError("Unexpected response from Yeelight")
            )

    async def _async_disconnect(self, client: BleakClient) -> None:
        """Clear ownership and await backend cleanup for this client."""
        if self._client is client:
            self._client = None
            self._write_characteristic = None
        await asyncio.shield(self._schedule_disconnect(client))
