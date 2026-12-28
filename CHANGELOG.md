# Changelog

## 0.1.3

No functional change.

- Translations: README, `strings.json` and `translations/en.json` / `de.json` are complete and have identical keys; the repository is public and carries an MIT license.
- Package metadata (manifest links) points to the public repository.

## 0.1.2

No functional change. The integration is now named "Amaran Video Lights" (German: "Amaran Videolichter") in the manifest, the setup dialog and the README. Domain, entities and device names are unchanged.

## 0.1.1

No functional change. First version installed from this repository by the package manager (install and rollback verified).

## 0.1.0

First release.

- Local, cloud-free control of amaran Bluetooth-mesh video lights over Home Assistant's own Bluetooth adapters or proxies.
- One `light` entity per configured light plus an "All" group light: on/off, brightness and white color temperature.
- Pure-Python Bluetooth Mesh core (key derivation, encryption, proxy PDUs); persistent mesh sequence number.
- State is assumed (no return channel). Config flow with network key, application key and light list.
