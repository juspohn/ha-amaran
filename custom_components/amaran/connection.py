"""GATT connection to the mesh proxy of one of the lights (over Home Assistant's Bluetooth adapters)."""
from __future__ import annotations

import asyncio
import logging

from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from . import mesh
from .const import DOMAIN, OWN_ADDRESS

_LOG = logging.getLogger(__name__)
IDLE_SECONDS = 45  # seconds without a command, then disconnect
SEQ_RESERVE = 200


class Connection:
    def __init__(self, hass: HomeAssistant, net_key: bytes, app_key: bytes, macs: list[str], entry_id: str) -> None:
        self.hass = hass
        self.network = mesh.MeshNetwork(net_key, app_key)
        self.macs = macs
        self._store = Store(hass, 1, f"{DOMAIN}.{entry_id}.seq")
        self._seq = 0
        self._seq_reserved = 0
        self.iv = 0
        self._client = None
        self._lock = asyncio.Lock()
        self._idle_handle = None
        self._beacon = asyncio.Event()

    async def load(self) -> None:
        d = await self._store.async_load() or {}
        self._seq = int(d.get("seq", 1))
        self.iv = int(d.get("iv", 0))
        await self._reserve()

    async def _reserve(self) -> None:
        self._seq_reserved = self._seq + SEQ_RESERVE
        await self._store.async_save({"seq": self._seq_reserved, "iv": self.iv})

    async def _next_seq(self) -> int:
        self._seq += 1
        if self._seq >= self._seq_reserved:
            await self._reserve()
        return self._seq

    def _best_device(self):
        best = None
        for mac in self.macs:
            dev = bluetooth.async_ble_device_from_address(self.hass, mac, connectable=True)
            if dev is None:
                continue
            info = bluetooth.async_last_service_info(self.hass, mac, connectable=True)
            rssi = info.rssi if info else -127
            if best is None or rssi > best[0]:
                best = (rssi, dev)
        return best[1] if best else None

    def _on_notify(self, _char, daten: bytearray) -> None:
        iv = self.network.iv_from_beacon(bytes(daten))
        if iv is not None:
            if iv != self.iv:
                _LOG.debug("IV-Index %s", iv)
            self.iv = iv
            self._beacon.set()

    async def _connect(self) -> None:
        if self._client is not None and self._client.is_connected:
            return
        dev = self._best_device()
        if dev is None:
            raise HomeAssistantError("No amaran light within Bluetooth range")
        self._beacon.clear()
        self._client = await establish_connection(BleakClientWithServiceCache, dev, dev.name or dev.address,
                                                  max_attempts=3)
        await self._client.start_notify(mesh.PROXY_DATA_OUT, self._on_notify)
        try:
            await asyncio.wait_for(self._beacon.wait(), 2.0)
        except asyncio.TimeoutError:
            _LOG.debug("no beacon, using IV %s", self.iv)
        # proxy filter: set filter type 0x00 (accept list), then add our own address
        await self._write(self.network.proxy_config(await self._next_seq(), OWN_ADDRESS, 0x00, b"\x00", self.iv))
        await self._write(self.network.proxy_config(await self._next_seq(), OWN_ADDRESS, 0x01,
                                                     OWN_ADDRESS.to_bytes(2, "big"), self.iv))
        _LOG.debug("connected to %s", dev.address)

    async def _write(self, pdu: bytes) -> None:
        await self._client.write_gatt_char(mesh.PROXY_DATA_IN, pdu, response=False)

    async def send(self, target: int, payload: bytes, repeats: int = 2) -> None:
        async with self._lock:
            try:
                await self._connect()
                for i in range(repeats):
                    pdu = self.network.access(await self._next_seq(), OWN_ADDRESS, target, mesh.OP_TELINK, payload, self.iv)
                    await self._write(pdu)
                    if i + 1 < repeats:
                        await asyncio.sleep(0.08)
            except HomeAssistantError:
                raise
            except Exception as err:  # Bluetooth error: drop the connection so the next call reconnects
                await self.disconnect()
                raise HomeAssistantError(f"amaran: sending failed ({err})") from err
            self._schedule_disconnect()

    def _schedule_disconnect(self) -> None:
        if self._idle_handle:
            self._idle_handle.cancel()
        self._idle_handle = self.hass.loop.call_later(IDLE_SECONDS, lambda: self.hass.async_create_task(self.disconnect()))

    async def disconnect(self) -> None:
        if self._idle_handle:
            self._idle_handle.cancel()
            self._idle_handle = None
        c, self._client = self._client, None
        if c is not None:
            try:
                await c.disconnect()
            except Exception:  # noqa: BLE001
                pass
        await self._store.async_save({"seq": self._seq_reserved, "iv": self.iv})
