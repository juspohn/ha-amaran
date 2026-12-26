# Changelog

## 0.1.1

No functional change. First version installed from this repository by the package manager (install and rollback verified).

## 0.1.0

First release.

- Local, cloud-free control of amaran Bluetooth-mesh video lights over Home Assistant's own Bluetooth adapters or proxies.
- One `light` entity per configured light plus an "All" group light: on/off, brightness and white color temperature.
- Pure-Python Bluetooth Mesh core (key derivation, encryption, proxy PDUs); persistent mesh sequence number.
- State is assumed (no return channel). Config flow with network key, application key and light list.
