"""Light entity for Yeelight YLYDD-0056."""

from __future__ import annotations

import asyncio
import json
import logging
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
from homeassistant.components.light import (
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, EFFECTS, NOTIFY_CHARACTERISTIC, WRITE_CHARACTERISTIC
from .protocol import COMMAND_ID, encode_effect, encode_power

_LOGGER = logging.getLogger(__name__)

SERVICE_DISCOVERY_TIMEOUT = 5
SERVICE_DISCOVERY_NOT_READY = "Service Discovery has not been performed yet"


class YeelightYlyddLight(LightEntity):
    """Representation of a Yeelight YLYDD-0056 string light."""

    _attr_has_entity_name = True
    _attr_name = "String lights"
    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = list(EFFECTS)

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the light entity."""
        self._hass = hass
        self._address = entry.data[CONF_ADDRESS]
        self._attr_unique_id = self._address
        self._attr_is_on = None
        self._attr_color_mode = None
        self._attr_effect = None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._address)},
            manufacturer="Yeelight",
            model="YLYDD-0056",
            name="Yeelight YLYDD-0056",
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the light, optionally selecting a captured effect."""
        effect_name = kwargs.get("effect")
        effect = None
        if effect_name is not None:
            if not isinstance(effect_name, str) or effect_name not in EFFECTS:
                raise HomeAssistantError(
                    f"Unsupported Yeelight effect: {effect_name}"
                )
            effect = EFFECTS[effect_name]

        await self._async_send(encode_power(True))
        if effect is not None:
            await self._async_send(encode_effect(*effect))
        self._attr_is_on = True
        self._attr_color_mode = ColorMode.ONOFF
        if effect_name is not None:
            self._attr_effect = effect_name
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        await self._async_send(encode_power(False))
        self._attr_is_on = False
        self._attr_color_mode = None
        self.async_write_ha_state()

    async def _async_send(self, command: bytes, *, _cache_retry: bool = True) -> None:
        """Connect through Home Assistant Bluetooth and wait for the reply."""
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
            max_attempts=3,
            timeout=15,
        )
        disconnected = False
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
                if _cache_retry and (service_collection is None or not services):
                    await client.disconnect()
                    disconnected = True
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
                    await self._async_send(command, _cache_retry=False)
                    return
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

            reply = loop.create_future()

            def handle_notification(sender: Any, data: bytearray) -> None:
                """Resolve the command from its Yeelight JSON-RPC response."""
                if reply.done():
                    return
                try:
                    message = json.loads(data)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return
                if not isinstance(message, dict) or message.get("id") != COMMAND_ID:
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

            await client.start_notify(
                NOTIFY_CHARACTERISTIC, handle_notification
            )
            await client.write_gatt_char(
                characteristic, command, response=response
            )
            try:
                await asyncio.wait_for(reply, timeout=5)
            except TimeoutError as err:
                raise HomeAssistantError(
                    "Timed out waiting for a Yeelight command response"
                ) from err
        except BleakError as err:
            _LOGGER.debug(
                "Bleak operation failed for Yeelight %s: %s",
                self._address,
                err,
                exc_info=True,
            )
            raise HomeAssistantError(
                f"Unable to send a command to Yeelight {self._address}: {err}"
            ) from err
        finally:
            if not disconnected:
                await client.disconnect()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Yeelight light entity."""
    async_add_entities([YeelightYlyddLight(hass, entry)])
