"""Bluetooth Mesh core for amaran lights (pure Python, no Home Assistant dependency, testable).

Bluetooth Mesh Profile 1.0: key derivation k2/k3/k4, network and application layer encryption,
proxy PDUs for the GATT proxy (service 0x1828). The lights (Telink) only react to the vendor
command 0x26 with a 10 byte payload (layout measured by the amcli community).
"""
from __future__ import annotations

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.cmac import CMAC
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

PROXY_SERVICE = "00001828-0000-1000-8000-00805f9b34fb"
PROXY_DATA_IN = "00002add-0000-1000-8000-00805f9b34fb"
PROXY_DATA_OUT = "00002ade-0000-1000-8000-00805f9b34fb"
TELINK_COMPANY = 0x0211

PROXY_NETWORK = 0x00
PROXY_BEACON = 0x01
PROXY_CONFIG = 0x02

OP_TELINK = 0x26
GROUP_ALL = 0xC000


# --- Cryptography -------------------------------------------------------------------------
def _cmac(key: bytes, data: bytes) -> bytes:
    c = CMAC(algorithms.AES(key))
    c.update(data)
    return c.finalize()


def _ecb(key: bytes, block: bytes) -> bytes:
    enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return enc.update(block) + enc.finalize()


def s1(m: bytes) -> bytes:
    return _cmac(bytes(16), m)


def k2(net_key: bytes) -> tuple[int, bytes, bytes]:
    """-> (NID, encryption key, privacy key)."""
    t = _cmac(s1(b"smk2"), net_key)
    t1 = _cmac(t, b"\x00" + b"\x01")
    t2 = _cmac(t, t1 + b"\x00" + b"\x02")
    t3 = _cmac(t, t2 + b"\x00" + b"\x03")
    return t1[15] & 0x7F, t2, t3


def k3(net_key: bytes) -> bytes:
    """Network ID (8 bytes), as shown by the proxy in its advertisement."""
    t = _cmac(s1(b"smk3"), net_key)
    return _cmac(t, b"id64" + b"\x01")[8:]


def k4(app_key: bytes) -> int:
    t = _cmac(s1(b"smk4"), app_key)
    return _cmac(t, b"id6" + b"\x01")[15] & 0x3F


def _network_nonce(ctl: int, ttl: int, seq: int, src: int, iv: int) -> bytes:
    return bytes([0x00, (ctl << 7) | (ttl & 0x7F)]) + seq.to_bytes(3, "big") + src.to_bytes(2, "big") + b"\x00\x00" + iv.to_bytes(4, "big")


def _app_nonce(seq: int, src: int, dst: int, iv: int) -> bytes:
    return bytes([0x01, 0x00]) + seq.to_bytes(3, "big") + src.to_bytes(2, "big") + dst.to_bytes(2, "big") + iv.to_bytes(4, "big")


def _proxy_nonce(seq: int, src: int, iv: int) -> bytes:
    return bytes([0x03, 0x00]) + seq.to_bytes(3, "big") + src.to_bytes(2, "big") + b"\x00\x00" + iv.to_bytes(4, "big")


class MeshNetwork:
    """Keys of a mesh network and construction of ready-to-send proxy PDUs."""

    def __init__(self, net_key: bytes, app_key: bytes) -> None:
        self.nid, self.enc_key, self.privacy_key = k2(net_key)
        self.network_id = k3(net_key)
        self.aid = k4(app_key)
        self.app_key = app_key

    def _network_pdu(self, ctl: int, ttl: int, seq: int, src: int, dst: int, transport: bytes, iv: int, nonce: bytes) -> bytes:
        mic = 8 if ctl else 4
        encrypted = AESCCM(self.enc_key, tag_length=mic).encrypt(nonce, dst.to_bytes(2, "big") + transport, None)
        pecb = _ecb(self.privacy_key, bytes(5) + iv.to_bytes(4, "big") + encrypted[:7])
        header = bytes([(ctl << 7) | (ttl & 0x7F)]) + seq.to_bytes(3, "big") + src.to_bytes(2, "big")
        obscured = bytes(a ^ b for a, b in zip(header, pecb[:6]))
        return bytes([((iv & 1) << 7) | self.nid]) + obscured + encrypted

    def access(self, seq: int, src: int, dst: int, opcode: int, parameter: bytes, iv: int, ttl: int = 10) -> bytes:
        """Proxy PDU (network) carrying an unsegmented access message."""
        access = _opcode(opcode) + parameter
        if len(access) > 11:
            raise ValueError("access message too long for an unsegmented PDU")
        upper = AESCCM(self.app_key, tag_length=4).encrypt(_app_nonce(seq, src, dst, iv), access, None)
        lower = bytes([0x40 | self.aid]) + upper
        return bytes([PROXY_NETWORK]) + self._network_pdu(0, ttl, seq, src, dst, lower, iv, _network_nonce(0, ttl, seq, src, iv))

    def proxy_config(self, seq: int, src: int, opcode: int, parameter: bytes, iv: int) -> bytes:
        """Proxy configuration (e.g. filter) - CTL=1, TTL=0, destination 0x0000."""
        return bytes([PROXY_CONFIG]) + self._network_pdu(1, 0, seq, src, 0x0000, bytes([opcode]) + parameter, iv, _proxy_nonce(seq, src, iv))

    def iv_from_beacon(self, pdu: bytes) -> int | None:
        """IV index from a Secure Network Beacon (proxy type 0x01), only for our network."""
        if len(pdu) < 23 or (pdu[0] & 0x3F) != PROXY_BEACON or pdu[1] != 0x01:
            return None
        if pdu[3:11] != self.network_id:
            return None
        return int.from_bytes(pdu[11:15], "big")


def _opcode(op: int) -> bytes:
    if op < 0x80:
        return bytes([op])
    if op < 0x10000:
        return op.to_bytes(2, "big")
    return op.to_bytes(3, "big")


# --- Telink commands of the amaran lights ---------------------------------------------------
def _finish(p: list[int]) -> bytes:
    p[0] = sum(p[1:10]) & 0xFF
    return bytes(p)


def cmd_power(on: bool) -> bytes:
    p = [0] * 10
    p[8] = 1 if on else 0
    p[9] = 0x8C
    return _finish(p)


def cmd_brightness(permille: int) -> bytes:
    v = max(0, min(1000, int(permille)))
    p = [0] * 10
    p[7] = (v & 3) << 6
    p[8] = (v >> 2) & 0xFF
    p[9] = 0x8F
    return _finish(p)


def cmd_white(permille: int, kelvin: int, gm: int = 0) -> bytes:
    v = max(0, min(1000, int(permille)))
    t = max(80, min(2000, (int(kelvin) + 5) // 10))
    g = max(0, min(20, round(gm) + 10))
    low = (v & 3) << 62 | (g & 0x7F) << 45
    if t < 1001:
        low |= (t & 0x3FF) << 52
    else:
        low |= ((t + 0x18) & 0x3FF) << 52 | 1 << 42
    high = 0x8200 | ((v >> 2) & 0xFF)
    p = [(low >> (8 * i)) & 0xFF for i in range(8)] + [high & 0xFF, (high >> 8) & 0xFF]
    return _finish(p)


def cmd_status() -> bytes:
    p = [0] * 10
    p[9] = 0x0E
    return _finish(p)
