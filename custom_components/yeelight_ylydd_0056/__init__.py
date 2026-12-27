"""Yeelight YLYDD-0056 Bluetooth integration."""

import asyncio

from bleak.exc import BleakError

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError

from .client import YeelightBleClient
from .const import DOMAIN

PLATFORMS = [Platform.LIGHT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a configured Yeelight string light."""
    address = entry.data[CONF_ADDRESS]
    client = YeelightBleClient(hass, address)
    try:
        await client.async_connect()
    except asyncio.CancelledError:
        await client.async_close()
        raise
    except (BleakError, HomeAssistantError) as err:
        await client.async_close()
        raise ConfigEntryNotReady(
            f"Unable to connect to Yeelight {address}: {err}"
        ) from err

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = client
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        await client.async_close()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a configured Yeelight string light."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        client = hass.data[DOMAIN].pop(entry.entry_id)
        await client.async_close()
        if not hass.data[DOMAIN]:
            hass.data.pop(DOMAIN)
    return unload_ok
