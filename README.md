# Elegoo Printers for Home Assistant

[![HACS custom repository](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Latest release](https://img.shields.io/github/v/release/nict41/HACS-elegoo-integration)](https://github.com/nict41/HACS-elegoo-integration/releases)
[![License: MIT](https://img.shields.io/github/license/nict41/HACS-elegoo-integration)](LICENSE)

Monitor and control Elegoo resin and FDM 3D printers from Home Assistant: live
status, camera, print thumbnails, temperatures, speeds and print controls.

> [!NOTE]
> This is a fork of [danielcherubini/elegoo-homeassistant](https://github.com/danielcherubini/elegoo-homeassistant),
> and almost all of the work is by Daniel Cherubini and its contributors. It adds
> a more reliable Centauri Carbon 2 camera and Canvas spool tracking. If you
> don't need those, use the original. See [About this fork](#about-this-fork).

<img width="1000" src="https://github.com/user-attachments/assets/d2010a5d-d9f2-473c-8c6c-60e64bb43f97" alt="A Home Assistant dashboard for a Centauri Carbon, with the chamber camera, print progress, temperatures, fans and print controls">

## Contents

- [Features](#features)
- [Supported printers](#supported-printers)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Entities](#entities)
- [Actions](#actions)
- [Optional features](#optional-features)
- [Troubleshooting](#troubleshooting)
- [Updating and removing](#updating-and-removing)
- [About this fork](#about-this-fork)
- [Support and contributing](#support-and-contributing)

## Features

- **Sensors** for status, progress, layers, times, temperatures and fans
- **Live camera** and a thumbnail of the current print
- **Controls** to pause, resume and stop prints, and to set temperatures and speeds
- **Canvas spool tracking** that estimates the filament left in each tray (this
  fork; a Centauri Carbon also needs the [G-code proxy](#filament-use-per-slot-and-spoolman))
- **Local proxy server**, optional, for printers that limit connections
- **Automation blueprint** for print progress notifications

## Supported printers

New models appear often, so look for the protocol your printer uses rather than
its exact name. If yours isn't listed but uses SDCP, as most networked Elegoo
printers do, it will probably work.

| Printers | Protocol | Support |
|---|---|---|
| Mars 5 and 5 Ultra, Saturn 4 and 4 Ultra, Centauri Carbon | SDCP over WebSocket | Full |
| Mars 3 and 4 Ultra, Saturn 2 and 3 Ultra, Jupiter | SDCP over MQTT | Beta: `Begin Time`, `End Time` and `Cover Image` show as unknown |
| Centauri Carbon 2 (CC2) | MQTT broker on the printer | Local network only; see below |

### Centauri Carbon 2

The integration talks to the printer directly, so the printer must be in LAN-only
mode. Elegoo's cloud mode is not supported.

1. On the printer, open **Settings → Network → LAN Only Mode** and turn it on.
2. Save, and restart the printer if it asks.
3. Check that Home Assistant can reach the printer on port 1883. Both should be on
   the same network or subnet. In Docker or Kubernetes, use host networking or a
   suitable bridge.

[CC2 protocol documentation](docs/CC2_PROTOCOL.md) has the technical details.

## Requirements

- Home Assistant 2024.12 or later
- [HACS](https://hacs.xyz/) 2.0.1 or later
- A supported printer on a network Home Assistant can reach

## Installation

This fork is not in the HACS default store, so add it to HACS as a custom repository:

[![Open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nict41&repository=HACS-elegoo-integration&category=Integration)

1. Click the button above, or in HACS open the **⋮** menu, choose **Custom
   repositories** and add `https://github.com/nict41/HACS-elegoo-integration`
   with type **Integration**.
2. Find **Elegoo Printer** in the list and click **Download**.
3. Restart Home Assistant.

> [!IMPORTANT]
> The fork and the original use the same integration domain and folder, so only
> one can be installed. If you have the original, remove its download from HACS
> first.

## Configuration

1. Go to **Settings → Devices & services** and click **Add integration**.
2. Search for **Elegoo Printer**.
3. Choose your printer if it is discovered. Otherwise select **Configure
   manually** and enter its IP address or hostname.

### Options

To change these later, open the integration and click **Configure** on the printer.
Only the options that apply to your printer are shown.

| Option | Printers | What it does |
|---|---|---|
| **Printer IP Address** | All | Where to reach the printer. |
| **Enable the proxy server** | Mars 5, Saturn 4, Centauri Carbon | Sends commands and video through one connection. See [Local proxy server](#local-proxy-server). |
| **Canvas/AMS installed** | Centauri Carbon | Adds the filament slot and spool entities. |
| **GCode proxy URL** | Centauri Carbon and CC2 | Address of [elegoo-printer-proxy](#filament-use-per-slot-and-spoolman). Leave blank if you don't use it. |
| **Access Code** | CC2 | Only needed if you set one on the printer, under **Settings → Network → Access Code**. |
| **Camera passive mode** | CC2 | Reads the camera without sending video commands. Try it if the camera stops responding after Home Assistant has been running for a while. |
| **External Address** | All except CC2 | The address other devices use to reach Home Assistant. Only needed with Docker, Kubernetes or a reverse proxy. |
| **External MQTT Broker Host** and **Port** | Mars 3 and 4, Saturn 2 and 3, Jupiter | Use your own MQTT broker instead of the built-in one. The port defaults to 1883. |

If the printer is on a different network, see the upstream guide to
[connecting across networks](https://github.com/danielcherubini/elegoo-homeassistant/wiki/Connecting-Elegoo-Printers-to-Home-Assistant-Across-Different-Networks).

## Entities

The entities depend on the printer. They include the camera, the print thumbnail,
buttons to pause, resume and stop, and sensors for progress, temperatures, layers
and height.

**Filament slots (Centauri Carbon and CC2).** The Canvas A1–A4 sensors stay
available between prints and report `unknown` when there is no job, so a finished
print doesn't disrupt automations or history.

**Spool tracking (printers with a Canvas).** Each A1–A4 tray has a remaining-filament
sensor and a **New Spool** button, with settings for the weight of a new spool and
a usage correction. See [Canvas spool tracking](docs/SPOOL_TRACKING.md).

## Actions

### `elegoo_printer.update_ip`

Changes a printer's IP address without removing and adding it again, for example
after your router gives it a new one. Run it from **Developer tools → Actions**,
or from an automation:

```yaml
action: elegoo_printer.update_ip
data:
  entry_id: <config entry UUID>
  ip_address: "192.168.1.3"
```

The integration reloads with the new address, and the response says whether the
printer answered. Check it before assuming the change worked: if the printer can't
be reached there, the integration stays in an error or retry state. Changing the
address of a printer that is still connected may reload it twice.

### `elegoo_printer.set_spool_remaining`

Sets how many grams are left on the spool in a Canvas tray, for example after
weighing it. See
[Setting a spool from its weight](docs/SPOOL_TRACKING.md#setting-a-spool-from-its-weight).

## Optional features

### Local proxy server

Many Elegoo printers accept only four connections at once, and the video stream
uses one of them. The built-in proxy sends all commands and video through a single
connection. The [upstream discussion](https://github.com/danielcherubini/elegoo-homeassistant/discussions/95)
has more detail.

### Filament use per slot, and Spoolman

Printers report at most the total filament a print uses. The amount from each
Canvas slot exists only in the G-code file, which this integration doesn't read.

[elegoo-printer-proxy](https://github.com/lantern-eight/elegoo-printer-proxy) sits
between ElegooSlicer and the printer and reads each file as it is uploaded. Enter
its URL in the integration's options to add sensors for the weight, volume, length
and colour used per slot, plus cost and filament changes where the slicer provides
them. It works with the Centauri Carbon and the CC2.

[SPOOLMAN.md](SPOOLMAN.md) explains how to send this to
[Spoolman](https://github.com/Disane87/spoolman-homeassistant), with alternatives
for a Centauri Carbon without the proxy.

### Notification blueprint

[Import the blueprint](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/nict41/HACS-elegoo-integration/blob/main/blueprints/automation/elegoo_printer/elegoo_printer_progress.yaml)
to get print progress notifications on your phone.

To update a blueprint you already have, open **Settings > Automations & scenes >
Blueprints**, then choose **Re-import blueprint** from its **⋮** menu.

## Troubleshooting

**The printer isn't discovered.** Add it by IP address. For a CC2, also check that
LAN-only mode is on.

**The camera or connection drops out.** The printer may have run out of
connections. Close other viewers, such as the Elegoo app or slicer, or turn on the
proxy server.

**Lights and temperatures can't be changed during a print.** This is a bug in
Elegoo firmware v1.1.29. Version 1.1.25 does not have it, if it is available for
your model.

## Updating and removing

HACS shows new versions under **Settings**. After an update, restart Home Assistant.

To remove the integration:

1. Go to **Settings → Devices & services → Elegoo Printer** and delete each printer.
2. In HACS, open **Elegoo Printer** and choose **⋮ → Remove**.
3. Restart Home Assistant.

## About this fork

The fork is based on upstream **v2.12.2** (commit `67b2b59`) and keeps its full
history. Its releases are numbered `2.12.3.x`, and [CHANGELOG.md](CHANGELOG.md)
lists what changed in each.

### CC2 chamber camera

The CC2 allows one camera viewer at a time, and competing viewers can crash its
camera server until the printer is restarted. This fork:

- shares one printer connection between every viewer and snapshot
- opens the camera only when needed, and closes it after 60 seconds without viewers
- makes `camera.snapshot` work on the CC2
- releases the video slot after use and when Home Assistant stops
- adds a passive mode that never sends video commands to the printer
- keeps one stable MQTT identity across restarts

Live viewers can limit their frame rate by adding `?fps=` (1–20) to the stream
address. Camera log lines are marked `CC2CAM`. Other printers behave as they do
upstream.

### Canvas spool tracking

Estimates the grams left on each spool with any slicer, including after stopped
prints and automatic refills. It doesn't need Spoolman. The CC2 works on its own; a
Centauri Carbon also needs the G-code proxy, as it doesn't report a file's weight. See
[Canvas spool tracking](docs/SPOOL_TRACKING.md).

## Support and contributing

| For | Go to |
|---|---|
| A problem with this fork | [Issues here](https://github.com/nict41/HACS-elegoo-integration/issues) |
| A problem that also happens with the original | [Upstream issues](https://github.com/danielcherubini/elegoo-homeassistant/issues) |
| Support for a new printer model | [Upstream project](https://github.com/danielcherubini/elegoo-homeassistant), so everyone benefits |
| Development setup and debugging | [Development guide](DEVELOPMENT.md) and [CONTRIBUTING.md](CONTRIBUTING.md) |

## License

[MIT](LICENSE), © 2019–2026 Daniel Cherubini. This fork is maintained by
[@nict41](https://github.com/nict41).
