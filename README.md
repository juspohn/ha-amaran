# Amaran Video Lights (ha-amaran)

Home Assistant custom integration `amaran` (version 0.1.3): control amaran (Aputure) Bluetooth-mesh video lights locally, over the Bluetooth adapters Home Assistant already has.

## What it is

A local, cloud-free integration that talks to amaran lights through the Bluetooth Mesh GATT proxy. It re-implements the needed parts of Bluetooth Mesh (key derivation, network/application encryption, proxy PDUs) in pure Python and sends the vendor-specific Telink command the lights react to. It reuses the mesh keys of the lights that were set up with the official amaran app; it does not pair or provision lights.

## What it does

- Exposes each configured light as a Home Assistant `light` entity.
- Adds one extra "All" light entity (mesh group `0xC000`) when more than one light is configured.
- Sends commands over a short-lived GATT connection to whichever configured light has the best signal; the connection is dropped after 45 seconds without a command.
- Keeps its own mesh sequence number persistent (stored in Home Assistant storage, reserved in blocks) so messages are not rejected as replays after a restart.

## Supported in the current version (0.1.3)

- On / off.
- Brightness (1-255 mapped to the light's 0.1 % steps).
- White color temperature in Kelvin, clamped to a per-light range (`min_k` / `max_k`, default 3200-6500 K).
- Group "All" that also updates the assumed state of the single lights.
- State is **assumed** (`assumed_state`): the integration has no return channel and restores the last known state after a restart.
- Developed and used with two models (Verge, Halo 60x). Other amaran mesh lights may work but are untested.
- Not supported: RGB / HSI / effects / presets, reading real state, adding or removing lights from Home Assistant (do that in the amaran app).

## Based on / extends

- Home Assistant core has no amaran/Aputure integration. As far as I could find, the existing community approach is an ESPHome-based bridge (amble-home) that joins your mesh as an extra node and reads state back; it needs an additional ESP32 board but supports color and state read-back. This integration needs no extra hardware: it uses Home Assistant's own Bluetooth stack (local adapter or a connectable Bluetooth proxy), at the price of assumed state and white-only control.
- Similar mesh integrations exist for other brands (for example Godox BLE Mesh, Haefele Connect Mesh); they do not speak the amaran command set.
- The mesh core (`mesh.py`) has no Home Assistant dependency and is unit-tested against the Bluetooth Mesh Profile 1.0 sample data.

## Requirements

- A recent Home Assistant (developed on 2026.x; uses `ConfigEntry.runtime_data`, so 2024.4 or newer).
- The built-in `bluetooth` integration with a *connectable* adapter or proxy within range of at least one light.
- Python package `cryptography` (already part of Home Assistant); `bleak-retry-connector` (part of the Bluetooth integration).
- The lights must already be set up in the official amaran app. You need the mesh **network key** and **application key** (32 hex characters each) and for every light its mesh unicast address, Bluetooth MAC address and name. These are stored in the amaran desktop app's database; extracting them is up to you.

## Installation

Via HACS (custom repository):

1. In HACS open the menu -> Custom repositories, add `https://github.com/juspohn/ha-amaran` with type "Integration".
2. Install it from HACS and restart Home Assistant.

Manual: copy the folder `custom_components/amaran` of this repository into the `custom_components` folder of your Home Assistant configuration and restart Home Assistant.

## Setup

1. Settings -> Devices & services -> Add integration -> "Amaran Video Lights" (a configuration dialog; there is no YAML).
2. Enter the network key, the application key and the lights as JSON, for example:
   `[{"name": "Verge #1", "adresse": 3, "mac": "AA:BB:CC:DD:EE:FF", "min_k": 2700, "max_k": 6500}]`
   (keys `adresse` = mesh unicast address as a number, `mac`, `name` are required; `min_k` / `max_k` are optional).

There are no options after setup. The values above are stored in the config entry. Only one entry (`unique_id` `amaran_mesh`) is allowed.

## Known limits

- Assumed state only; if you change a light with the amaran app or a remote, Home Assistant does not notice.
- The amaran app may hold the Bluetooth connection of a light; close it if connecting fails.
- Only the Telink white-temperature command is implemented.
- No options flow, no reconfigure flow, no automated discovery.
- Translations: English (base) and German.

## Credentials

This repository contains no credentials. The Bluetooth mesh network key and application key are not part of the code or of this repository: you enter them once in the setup dialog in Home Assistant (config flow, Settings -> Devices & services). They are stored only in the config entry inside your own Home Assistant configuration (`.storage`), never in this repository. There is no YAML configuration and no options flow.

## Update

Install a newer release: replace the whole folder `custom_components/amaran` with the one from the release tag (delete files that no longer exist) and restart Home Assistant. Read `CHANGELOG.md` first.

## Rollback

Install an older release tag the same way (replace the whole folder, restart). Take a backup of your Home Assistant configuration before updating; if a newer version changed stored data, restore that backup.

## Removal

Delete the integration entry under Settings -> Devices & services, delete the folder `custom_components/amaran` and restart Home Assistant. The stored mesh sequence number (a file `amaran.<entry id>.seq` in the `.storage` folder) remains and can be deleted by hand.

## License

MIT License. See the [LICENSE](LICENSE) file.
