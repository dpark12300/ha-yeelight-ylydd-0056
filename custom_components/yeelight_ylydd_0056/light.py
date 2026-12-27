"""Light entity for Yeelight YLYDD-0056."""

from __future__ import annotations

from typing import Any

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

from .client import YeelightBleClient
from .const import DOMAIN, EFFECTS
from .protocol import encode_effect, encode_power


class YeelightYlyddLight(LightEntity):
    """Representation of a Yeelight YLYDD-0056 string light."""

    _attr_has_entity_name = True
    _attr_name = "String lights"
    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = list(EFFECTS)

    def __init__(self, entry: ConfigEntry, client: YeelightBleClient) -> None:
        """Initialize the light entity."""
        self._client = client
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

        commands = [encode_power(True)]
        if effect is not None:
            commands.append(encode_effect(*effect))
        await self._client.async_send(commands)
        self._attr_is_on = True
        self._attr_color_mode = ColorMode.ONOFF
        if effect_name is not None:
            self._attr_effect = effect_name
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        await self._client.async_send([encode_power(False)])
        self._attr_is_on = False
        self._attr_color_mode = None
        self.async_write_ha_state()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Yeelight light entity."""
    async_add_entities(
        [YeelightYlyddLight(entry, hass.data[DOMAIN][entry.entry_id])]
    )
