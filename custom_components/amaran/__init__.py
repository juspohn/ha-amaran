"""Amaran Video Lights over Home Assistant's Bluetooth (mesh proxy, local)."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .connection import Connection
from .const import CONF_APP_KEY, CONF_LIGHTS, CONF_NET_KEY

PLATFORMS = [Platform.LIGHT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    conn = Connection(hass, bytes.fromhex(entry.data[CONF_NET_KEY]), bytes.fromhex(entry.data[CONF_APP_KEY]),
                      [light["mac"] for light in entry.data[CONF_LIGHTS]], entry.entry_id)
    await conn.load()
    entry.runtime_data = conn
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.disconnect()
    return ok
