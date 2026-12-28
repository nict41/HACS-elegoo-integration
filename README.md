# Elegoo Printers for Home Assistant

> ## Credits: this is a personal fork, not the original project
>
> **Almost all of the work here is by [Daniel Cherubini (@danielcherubini)](https://github.com/danielcherubini)
> and the contributors to [danielcherubini/elegoo-homeassistant](https://github.com/danielcherubini/elegoo-homeassistant).**
> That is the upstream project, and the one most people should star, watch
> and install.
>
> This repository is a fork of upstream **v2.12.2**, maintained by
> [@nict41](https://github.com/nict41), with the full upstream git history
> preserved. It adds changes for the Centauri Carbon 2 (CC2) chamber camera
> and [filament tracking for each Canvas tray](#local-changes-canvas-spool-tracking).
>
> Licensed under the MIT License, © 2019–2026 Daniel Cherubini
> (see [LICENSE](LICENSE)). The upstream `LICENSE` and copyright notice are
> retained unchanged, as the licence requires.
>
> | | |
> |---|---|
> | Upstream project | <https://github.com/danielcherubini/elegoo-homeassistant> |
> | Forked at | `v2.12.2` (commit `67b2b59`) |
> | Fork versions | `2.12.3.x`, listed under [Releases](https://github.com/nict41/HACS-elegoo-integration/releases) |
> | Maintained by | [@nict41](https://github.com/nict41) (this fork only) |
> | Problems with this fork | [Open an issue here](https://github.com/nict41/HACS-elegoo-integration/issues) |
> | Problems that also happen on upstream | [Report them upstream](https://github.com/danielcherubini/elegoo-homeassistant/issues) |
>
> ### Local changes: CC2 chamber camera
>
> The CC2 serves its camera as MJPEG on `:8080` and allows exactly **one**
> concurrent viewer. Its camera server is fragile: two consumers competing
> for that slot have crashed it, and only a printer restart brought it back.
> Every change here is scoped to `TransportType.CC2_MQTT`, so SDCP, resin and
> CC1 printers behave exactly as upstream.
>
> - **One connection, however many viewers (2.12.3.0).** A frame hub
>   (`cc2/frame_hub.py`) holds a single MJPEG connection to the printer and
>   serves every snapshot and every live viewer from it, including
>   `/api/camera_proxy` and `/api/camera_proxy_stream`. It starts on demand
>   and stops after 60 s without viewers or snapshots. It never serves a
>   frame older than 5 s, and it reconnects with exponential backoff (2 s
>   doubling to 120 s), sending at most one video enable per step. Live
>   viewers can cap their frame rate with `?fps=` (1–20). The camera offers
>   no stream source, so Home Assistant's stream worker and go2rtc cannot
>   open a second connection.
> - **Snapshots work.** `camera.snapshot` on a CC2 used to always fail; it
>   now returns a frame from the camera at `:8080/?action=stream`.
> - **No leaked video slots.** The disable after use is debounced, an
>   unconditional slot-releasing disable is sent at startup, and video is
>   disabled when Home Assistant shuts down.
> - **Camera passive mode.** An option in the printer's settings reads the
>   stream without ever sending video enable/disable commands (method 1042).
> - **Stable MQTT client identity.** The client id is derived from the
>   printer serial, so restarts and reloads reuse one registration on the
>   printer instead of adding a new one each time.
> - **Diagnostics.** Every camera log line carries the `CC2CAM` marker. A
>   periodic activity summary shows video slot usage, the MQTT session and
>   the frame hub. A port watchdog records when `:8080` stops or starts
>   listening.
>
> See `custom_components/elegoo_printer/camera.py`,
> `custom_components/elegoo_printer/cc2/frame_hub.py` and
> [CHANGELOG.md](CHANGELOG.md).
>
> ### Local changes: Canvas spool tracking
>
> Estimates the grams of filament left on the spool in each Canvas tray, with
> no Spoolman or G-code proxy needed. It covers stopped prints and auto-refill
> switching trays mid-print, and works with any slicer. See
> [docs/SPOOL_TRACKING.md](docs/SPOOL_TRACKING.md).

[![HACS custom repository](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Latest release](https://img.shields.io/github/v/release/nict41/HACS-elegoo-integration)](https://github.com/nict41/HACS-elegoo-integration/releases)
[![Licence](https://img.shields.io/github/license/nict41/HACS-elegoo-integration)](LICENSE)

Bring your Elegoo 3D printers into Home Assistant! This integration allows you to monitor status, view live print thumbnails, and control your printers directly from your smart home dashboard.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nict41&repository=HACS-elegoo-integration&category=Integration)

<img width="1000" height="auto" alt="image" src="https://github.com/user-attachments/assets/d2010a5d-d9f2-473c-8c6c-60e64bb43f97" />

## Index

- [Features](#-features)
- [Local Proxy Server](#️-local-proxy-server)
- [Supported Printers](#️-supported-printers)
- [Installation](#️-installation)
- [Configuration](#-configuration)
- [Services](#️-services)
- [Entities](#-entities)
- [Automation Blueprints](#-automation-blueprints)
- [Contributing](#️-contributing)

---

## ✨ Features

- **Broad Printer Support:** Designed for the ever-expanding lineup of Elegoo resin and FDM printers.
- **Comprehensive Sensor Data:** Exposes a wide range of printer attributes and real-time status sensors.
- **Live Camera:** Monitor your print from anywhere.
- **Print Thumbnails:** See an image of what you are currently printing directly in Home Assistant.
- **Direct Printer Control:** Stop and pause prints, control temperatures, and adjust speeds.
- **Local Proxy Server:** An optional built-in proxy to bypass printer connection limits.
- **Canvas Spool Tracking (this fork):** Estimates the filament left in each Canvas tray.
- **Automation Blueprints:** Includes a ready-to-use blueprint for print progress notifications.

---

## 🛰️ Local Proxy Server

Modern Elegoo printers often have a built-in limit of 4 simultaneous connections. Since the video stream consumes one of these by itself, users can easily hit this limit. 

The optional proxy server acts as a single gateway, routing all commands and the video stream through one stable connection, effectively bypassing these limits.

➡️ **[Read more and join the discussion here](https://github.com/danielcherubini/elegoo-homeassistant/discussions/95)**

---

## 🖨️ Supported Printers

Elegoo releases new models frequently, and this integration is designed to be as "future-proof" as possible. Instead of worrying about specific version numbers, look at the **Protocol** your printer uses.

> **Don't see your specific model? Try it anyway!**
> If your printer uses the SDCP protocol (which almost all modern networked Elegoo printers do), there is a very high chance it will work perfectly. This list is **non-exhaustive** and grows with the community.

### ✅ Modern Printers (SDCP over WebSocket)
Most newer models utilize WebSockets for communication. This integration offers full support for:

* **Mars Range** (e.g., Mars 5, 5 Ultra)
* **Saturn Range** (e.g., Saturn 4, 4 Ultra)
* **Centauri Range** (e.g., Centauri Carbon)

### 🧪 Legacy Printers (SDCP over MQTT)
Older networked models typically use MQTT. These are supported in **Beta**, meaning most features work, though some metadata (like start/end times or cover images) may be missing due to the limitations of the older protocol.

* **Saturn Range** (e.g., Saturn 2, 3 Ultra)
* **Mars Range** (e.g., Mars 3, 4 Ultra)
* **Jupiter Range**

**Known Limitations for MQTT:**
* `Begin Time`, `End Time`, and `Cover Image` sensors will show "Unknown."
* Standard sensors (status, layers, temps, progress) function normally.

### 🆕 CC2 FDM Printers (LAN-Only Connection)
CC2 (Centauri Carbon 2) printers use an inverted MQTT architecture where the printer runs its own broker. **This integration supports LOCAL network connections only.**

**Supported Models:**
* Centauri Carbon 2
* Elegoo Cura (some models)

**⚠️ CRITICAL: LAN-Only Mode Required**

CC2 printers **MUST** be configured for LAN-Only mode:

1. On your printer: **Settings → Network → LAN Only Mode**
2. **Enable** LAN Only Mode
3. Save and restart if prompted
4. Ensure printer and Home Assistant are on the **same network/subnet**

**Cloud mode is NOT supported.** Cloud connectivity requires Elegoo's OAuth2 authentication and cloud relay services, which are not currently implemented. This integration connects directly to your printer over your local network only.

**Network Requirements:**
- Printer and Home Assistant must be on the same network/VLAN/subnet
- For containerized Home Assistant (Docker/Kubernetes): Use host networking or proper network bridging
- Port 1883 (MQTT) must be accessible between HA and printer

**Optional GCode capture proxy:** 

The printers report only a total filament usage value over their normal
telemetry (MQTT for CC2, SDCP for CC1) — the per-slot breakdown (how
much each Canvas spool contributed) exists only inside the G-code file,
and there is no way to retrieve a file from the printer after it has
been sent.

The [elegoo-printer-proxy](https://github.com/lantern-eight/elegoo-printer-proxy)
sits between ElegooSlicer and the printer, transparently capturing
every G-code file at upload time and parsing out per-slot filament
data. It supports both the CC2 and the CC1 (Centauri Carbon). Configure
the proxy URL in the integration options
(Settings → Integrations → Elegoo → Configure).

With the proxy configured, additional sensors are created: per-slot
A1–A4 grams, volume, length, and color, plus total filament cost
and change count when the slicer provides them. See
[SPOOLMAN.md](SPOOLMAN.md) for automations that push this data to
Spoolman for spool weight tracking.

See [CC2 Protocol Documentation](docs/CC2_PROTOCOL.md) for technical details.

---

## ⚙️ Installation

This fork is not in the HACS default store, so add it to [HACS](https://hacs.xyz/) as a custom repository:

1. In HACS, open the **⋮** menu and choose **Custom repositories**.
2. Add `https://github.com/nict41/HACS-elegoo-integration` with type **Integration**.
3. Find **Elegoo Printer** in the list, click **Download** and **restart Home Assistant**.

**Fork or upstream, not both:** they use the same integration domain (`elegoo_printer`) and the same folder, so only one can be installed at a time. If upstream is already installed through HACS, remove its download there before downloading this one.

To install the original project instead, follow the [upstream instructions](https://github.com/danielcherubini/elegoo-homeassistant#readme).

---

## 🔧 Configuration

1. Go to **Settings** > **Devices & Services**.
2. Click **"Add Integration"** and search for **"Elegoo Printers"**.
3. The integration will attempt to **auto-discover** printers on your network.
4. If no printer is found, select **"Configure manually"** and enter your printer's IP address or hostname.

**Note:** If **auto-discovery** didn't work, you may need some [advanced network setup](https://github.com/danielcherubini/elegoo-homeassistant/wiki/Connecting-Elegoo-Printers-to-Home-Assistant-Across-Different-Networks).

### ⚠️ Firmware v1.1.29 Bug Notice
Elegoo firmware **v1.1.29** contains a bug preventing remote control of lights and temperatures **while a print is in progress**. This is a firmware limitation; if you require these features during prints, consider using v1.1.25 if available for your model.

---

## 🛠️ Services

### `update_ip`
When a printer's IP changes (e.g. via DHCP), there is no need to delete and re-add the integration. The `update_ip` service updates the printer's IP address stored in a config entry and reloads that entry, so the fix takes **seconds** instead of a full re-setup.

- The `entry_id` field is a **dropdown**: pick which printer, then type the new address in the `ip_address` field.
- Two ways to invoke it:
  - **UI:** **Developer Tools** → **Actions** → `elegoo_printer.update_ip` — the config-entry dropdown and IP field appear there, and a "return response" option is available through the service response.
  - **Automation / script:** call the service with the config entry's UUID and the new address in the data:
    ```yaml
    action: elegoo_printer.update_ip
    data:
      entry_id: <config entry UUID>
      ip_address: "192.168.1.3"
    ```
- **Watcher scripts:** an external IP-detection script (or a router webhook relay) can call the service the moment the printer's new address is known — **no user intervention** required.

**Known behavior:**
- On a **still-connected (LOADED) entry** the reload effectively runs twice — once triggered by the data change and once explicitly. Home Assistant serializes both, but that means a **second full teardown/reconnect** of the printer connection. On an entry whose printer is unreachable at the old IP (the common DHCP-move case) it is exactly **one reload**.
- If the printer is **unreachable at the new address**, the entry ends in `SETUP_ERROR` / `SETUP_RETRY` and the service reports failure in its response. **Check the response (or the logs) before assuming success.**

### `set_spool_remaining`
Sets how many grams of filament are left on the spool in a Canvas tray, for example after weighing it. See [Setting a spool from its weight](docs/SPOOL_TRACKING.md#setting-a-spool-from-its-weight).

---

## 📊 Entities
The integration provides a comprehensive set of entities including **Live Camera**, **Print Thumbnails**, **Control Buttons** (Stop/Pause/Resume), and a full suite of **Sensors** (Progress, Temps, Layers, Z-Height, etc.).

**Filament / Canvas A1–A4 sensors (CC1 and CC2):** Gcode file-detail and optional proxy sensors are created at setup time (proxy extras are only added when a proxy URL is configured). They stay **available** between prints; when there is no current job data they report **unknown** rather than becoming **unavailable**, so automations and history are not disrupted each time a print ends.

**Canvas spool tracking:** printers with a Canvas also get remaining-filament sensors and New Spool buttons for each tray, plus settings for new spool weight and usage factor. See [docs/SPOOL_TRACKING.md](docs/SPOOL_TRACKING.md).

## 🤖 Automation Blueprints
Includes a blueprint for mobile notifications. [Import it here.](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/danielcherubini/elegoo-homeassistant/blob/main/blueprints/automation/elegoo_printer/elegoo_printer_progress.yaml)

## 🧵 Spoolman Integration
Compatible with
[Spoolman Home Assistant](https://github.com/Disane87/spoolman-homeassistant).
Some approaches are available depending on your printer and
firmware: automated per-slot tracking for CC2 via the gcode capture
proxy, live extrusion tracking for CC1 with OpenCentauri firmware,
or a filename-template workaround for CC1 on stock firmware. See
[SPOOLMAN.md](SPOOLMAN.md) for setup and example automations.

---

## ❤️ Contributing

If you've tested a new model not mentioned here, or if you've found a way to improve MQTT support, please [open an issue](https://github.com/danielcherubini/elegoo-homeassistant/issues) or a PR on the upstream project, so everyone benefits. For the CC2 camera and spool tracking changes, use [this fork's issues](https://github.com/nict41/HACS-elegoo-integration/issues).

### Development Setup

Want to contribute code or help debug printer protocols? See the **[Development Guide](DEVELOPMENT.md)** for detailed setup instructions covering:

- Linux/macOS setup
- Windows setup (with troubleshooting for common issues)
- Dev Container setup (VS Code + Docker)
- Running the debug script to capture printer data
