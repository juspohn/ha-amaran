"""Setup: network key and lights taken once from the amaran app."""
from __future__ import annotations

import json

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow

from .const import CONF_APP_KEY, CONF_LIGHTS, CONF_NET_KEY, DOMAIN


def _hex16(value: str) -> str:
    value = (value or "").strip().lower()
    if len(value) != 32:
        raise ValueError
    bytes.fromhex(value)
    return value


class AmaranFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                net_key, app_key = _hex16(user_input[CONF_NET_KEY]), _hex16(user_input[CONF_APP_KEY])
                lights = json.loads(user_input[CONF_LIGHTS])
                for light in lights:
                    int(light["adresse"]); str(light["mac"]); str(light["name"])
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid"
            else:
                await self.async_set_unique_id("amaran_mesh")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="amaran video lights",
                                               data={CONF_NET_KEY: net_key, CONF_APP_KEY: app_key, CONF_LIGHTS: lights})
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required(CONF_NET_KEY): str, vol.Required(CONF_APP_KEY): str,
            vol.Required(CONF_LIGHTS, default="[]"): str}))
