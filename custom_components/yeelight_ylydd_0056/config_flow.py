"""Config flow for Yeelight YLYDD-0056."""

import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_ADDRESS
from homeassistant.data_entry_flow import FlowResult

from .const import DOMAIN

_ADDRESS_PATTERN = re.compile(
    r"^(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$"
)


def normalize_address(address: str) -> str | None:
    """Normalize a Bluetooth address to uppercase colon notation."""
    address = address.strip().replace("-", ":").upper()
    if not _ADDRESS_PATTERN.fullmatch(address):
        return None
    return address


class YeelightYlyddConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Yeelight YLYDD-0056."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask for the light's Bluetooth address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            address = normalize_address(user_input[CONF_ADDRESS])
            if address is None:
                errors["base"] = "invalid_address"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Yeelight YLYDD-0056",
                    data={CONF_ADDRESS: address},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_ADDRESS): str}
            ),
            errors=errors,
        )

    async def async_step_bluetooth(
        self, discovery_info: Any
    ) -> FlowResult:
        """Handle Bluetooth discovery."""
        address = normalize_address(discovery_info.address)
        if address is None:
            return self.async_abort(reason="invalid_address")

        await self.async_set_unique_id(address)
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = {
            "name": "Yeelight YLYDD-0056",
        }
        return self.async_create_entry(
            title="Yeelight YLYDD-0056",
            data={CONF_ADDRESS: address},
        )
