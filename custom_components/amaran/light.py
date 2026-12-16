"""Lights: one light per lamp plus "All" (mesh group). State is assumed (no return channel)."""
from __future__ import annotations

from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_COLOR_TEMP_KELVIN, ColorMode, LightEntity
from homeassistant.const import STATE_ON
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity

from . import mesh
from .const import CONF_LIGHTS, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    conn = entry.runtime_data
    lights = entry.data[CONF_LIGHTS]
    ents = [AmaranLight(conn, l["name"], int(l["adresse"]), l["mac"], int(l.get("min_k", 3200)), int(l.get("max_k", 6500)))
            for l in lights]
    if len(lights) > 1:
        ents.append(AmaranLight(conn, None, mesh.GROUP_ALL, None,
                                max(int(l.get("min_k", 3200)) for l in lights), min(int(l.get("max_k", 6500)) for l in lights)))
    for e in ents:
        e._siblings = ents
    async_add_entities(ents)


class AmaranLight(LightEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_assumed_state = True
    _attr_supported_color_modes = {ColorMode.COLOR_TEMP}
    _attr_color_mode = ColorMode.COLOR_TEMP

    def __init__(self, conn, name, address, mac, min_k, max_k) -> None:
        self._conn = conn
        self._address = address
        self._attr_min_color_temp_kelvin = min_k
        self._attr_max_color_temp_kelvin = max_k
        self._attr_is_on = False
        self._attr_brightness = 128
        self._attr_color_temp_kelvin = 5600
        self._siblings: list[AmaranLight] = []
        if mac:
            self._attr_unique_id = f"amaran_{mac.replace(':', '').lower()}"
            self._attr_name = None
            self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, mac.upper())}, name=name.replace(" #1", ""),
                                                manufacturer="amaran", model=name.split(" #")[0])
        else:
            # identifiers below keep their original spelling so existing installations keep their entities
            self._attr_unique_id = "amaran_gruppe_alle"
            self._attr_translation_key = "all"
            self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, "gruppe_alle")}, name="amaran video lights",
                                                manufacturer="amaran", model="Group")

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        if last:
            self._attr_is_on = last.state == STATE_ON
            self._attr_brightness = last.attributes.get(ATTR_BRIGHTNESS) or self._attr_brightness
            self._attr_color_temp_kelvin = last.attributes.get(ATTR_COLOR_TEMP_KELVIN) or self._attr_color_temp_kelvin

    async def async_turn_on(self, **kwargs) -> None:
        brightness = kwargs.get(ATTR_BRIGHTNESS, self._attr_brightness) or 128
        kelvin = kwargs.get(ATTR_COLOR_TEMP_KELVIN, self._attr_color_temp_kelvin)
        kelvin = max(self._attr_min_color_temp_kelvin, min(self._attr_max_color_temp_kelvin, int(kelvin)))
        permille = max(1, round(brightness / 255 * 1000))
        await self._conn.send(self._address, mesh.cmd_power(True))  # always: the state is only assumed
        await self._conn.send(self._address, mesh.cmd_white(permille, kelvin))
        self._apply(True, brightness, kelvin)

    async def async_turn_off(self, **kwargs) -> None:
        await self._conn.send(self._address, mesh.cmd_power(False))
        self._apply(False)

    def _apply(self, on: bool, brightness: int | None = None, kelvin: int | None = None) -> None:
        """Set the assumed state; the "All" group carries the single lights along."""
        targets = [self]
        if self._address == mesh.GROUP_ALL:
            targets += [e for e in self._siblings if e is not self]
        for e in targets:
            e._attr_is_on = on
            if brightness is not None:
                e._attr_brightness = brightness
            if kelvin is not None:
                e._attr_color_temp_kelvin = max(e._attr_min_color_temp_kelvin, min(e._attr_max_color_temp_kelvin, kelvin))
            if e.hass is not None:
                e.async_write_ha_state()
        if self._address != mesh.GROUP_ALL:
            groups = [e for e in self._siblings if e._address == mesh.GROUP_ALL]
            singles = [e for e in self._siblings if e._address != mesh.GROUP_ALL]
            for g in groups:
                g._attr_is_on = any(e._attr_is_on for e in singles)
                g.async_write_ha_state()
