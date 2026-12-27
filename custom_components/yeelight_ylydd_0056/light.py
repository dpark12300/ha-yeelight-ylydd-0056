"""Light entity for Yeelight YLYDD-0056."""

from __future__ import annotations

from typing import Any

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection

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

from .const import DOMAIN, EFFECT_IDS, WRITE_CHARACTERISTIC
from .protocol import encode_effect, encode_props


class YeelightYlyddLight(LightEntity):
    """Representation of a Yeelight YLYDD-0056 string light."""

    _attr_has_entity_name = True
    _attr_name = "String lights"
    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = [f"Effect {effect_id}" for effect_id in EFFECT_IDS]

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the light entity."""
        self._hass = hass
        self._address = entry.data[CONF_ADDRESS]
        self._attr_unique_id = self._address
        self._attr_is_on = None
        self._attr_color_mode = None
        self._attr_effect: str | None = None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._address)},
            manufacturer="Yeelight",
            model="YLYDD-0056",
            name="Yeelight YLYDD-0056",
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the light, optionally selecting a captured effect."""
        effect_name = kwargs.get("effect")
        commands = [encode_props({"power": "on"})]
        if effect_name is not None:
            try:
                effect_id = int(effect_name.removeprefix("Effect "))
            except (AttributeError, ValueError) as err:
                raise HomeAssistantError(
                    f"Unsupported Yeelight effect: {effect_name}"
                ) from err
            if effect_name != f"Effect {effect_id}" or effect_id not in EFFECT_IDS:
                raise HomeAssistantError(
                    f"Unsupported Yeelight effect: {effect_name}"
                )
            commands.append(encode_effect(effect_id))

        await self._async_send(commands)
        self._attr_is_on = True
        self._attr_color_mode = ColorMode.ONOFF
        if effect_name is not None:
            self._attr_effect = effect_name
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        await self._async_send([encode_props({"power": "off"})])
        self._attr_is_on = False
        self._attr_color_mode = None
        self.async_write_ha_state()

    async def _async_send(self, commands: list[bytes]) -> None:
        """Connect through Home Assistant Bluetooth and send commands."""
        device = bluetooth.async_ble_device_from_address(
            self._hass, self._address, connectable=True
        )
        if device is None:
            raise HomeAssistantError(
                f"Yeelight {self._address} is not reachable over Bluetooth"
            )

        client = await establish_connection(
            BleakClient,
            device,
            f"Yeelight YLYDD-0056 ({self._address})",
            max_attempts=3,
            timeout=15,
        )
        try:
            characteristic = client.services.get_characteristic(
                WRITE_CHARACTERISTIC
            )
            if characteristic is None:
                raise HomeAssistantError(
                    "Yeelight command characteristic was not found"
                )
            if "write" in characteristic.properties:
                response = True
            elif "write-without-response" in characteristic.properties:
                response = False
            else:
                raise HomeAssistantError(
                    "Yeelight command characteristic is not writable"
                )

            for command in commands:
                await client.write_gatt_char(
                    characteristic, command, response=response
                )
        except BleakError as err:
            raise HomeAssistantError(
                f"Unable to send a command to Yeelight {self._address}"
            ) from err
        finally:
            await client.disconnect()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Yeelight light entity."""
    async_add_entities([YeelightYlyddLight(hass, entry)])
