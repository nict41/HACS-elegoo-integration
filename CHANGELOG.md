# Changelog

All notable changes to this fork are listed here, newest first. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions up
to 2.12.2 are upstream's; `2.12.2.x` and `2.12.3.x` are this fork's.

## [Unreleased]

### Changed

- The notification blueprint is now upstream's v9 (it was v6), and the README imports it from this fork. Progress notifications are set by frequency, such as every 10%, instead of a list of percentages, and can be turned off. **If you set your own list of percentages, choose a frequency after you re-import it.**

### Fixed

- The notification blueprint no longer misses the print complete notification when the status changes again straight away.

## [2.12.3.9] - 2026-12-28

### Added

- The spool tracker now fires an `elegoo_printer_spool_empty_report` event (`tray`, `count`) each time the feeding tray briefly reads empty mid-print, and the `Remaining` sensors have an `empty_reports` attribute with the count for the current print. Repeated reports can mean the filament is snagging.

## [2.12.3.8] - 2026-12-28

### Fixed

- The spool tracker no longer resets a tray to a new spool when the printer briefly reports it empty mid-print. The CC2 can report the feeding tray empty for about 30 seconds while it keeps printing from it, and each time the tray was set to 0 g and then to a full spool. A feeding tray now counts as run out only when the printer pauses, switches to another tray, or keeps reporting it empty for 3 minutes.

## [2.12.3.7] - 2026-12-21

### Fixed

- During a print, the `A1`-`A4 Color` and `Name` sensors took the print file's filament list ahead of the Canvas, but that list is numbered by the slicer's filament, not by tray. A print whose filament 0 was black relabelled a loaded yellow tray A1 as black "PLA" until the next print. A loaded Canvas tray now always reports its own colour and name; the file's list is only used for slots without a loaded tray.

## [2.12.3.6] - 2026-12-21

### Fixed

- A Canvas tray that is feeding filament reports status 2, which was read as empty. Its `enabled` attribute showed false while printing, and the spool tracker took the start of each print as that tray running out (setting it to 0 g) and the end of each print as a new spool being loaded. Status 2 now counts as loaded.

## [2.12.3.5] - 2026-12-21

### Added

- Estimated filament remaining per Canvas tray, with no Spoolman or G-code proxy needed: `A1`-`A4 Remaining` sensors (grams), `A1`-`A4 New Spool` buttons, a `New Spool Weight` setting (default 1000 g) and a `Filament Usage Factor` setting. Each print is billed as it runs: the file's grams times the rise in percent complete, charged to the tray feeding at that moment. That covers stopped prints, auto-refill switching trays mid-print, and prints sent from any slicer. A tray that empties mid-print is set to 0 (and the grams it gave are kept as `used_at_last_runout`, for checking the usage factor). A tray that goes from empty to loaded is assumed to be a new spool and a notification says so. The new `elegoo_printer.set_spool_remaining` action sets a tray from a weighed spool. Data is saved in `.storage` and survives restarts. See [docs/SPOOL_TRACKING.md](docs/SPOOL_TRACKING.md).

## [2.12.3.4] - 2026-10-19

### Fixed

- CC2 print status no longer shows `printing` on an idle printer after homing or leveling outside a print. The printer keeps reporting the last homing/leveling sub-status once it returns to idle, and those sub-states were mapped to `printing`/`leveling` regardless of the machine status, so the sensor stayed stuck until the next real print and blocked automations waiting for idle (auto power-off). They now only count while the machine status is printing.

## [2.12.3.3] - 2026-10-14

### Fixed

- Reloading the integration could fail on a CC2 because the printer still held the previous registration. "Already registered" now counts as success.
- When a CC2 refuses registration, the error shows the printer's own reason instead of suggesting that the access code is wrong.

## [2.12.3.2] - 2026-10-14

### Fixed

- A CC2 camera connection that never delivers a complete frame is closed after 15 seconds, instead of holding the printer's only camera slot.
- A live viewer that has received no frame for 30 seconds is released, so a client that vanished without disconnecting no longer keeps the camera busy.

## [2.12.3.1] - 2026-10-14

- Documentation only.

## [2.12.3.0] - 2026-10-14

### Fixed

- CC2 chamber camera: the printer now only ever sees one camera connection. A new frame hub holds a single MJPEG connection and serves every snapshot and every live viewer from it, instead of each consumer opening its own. A live view running next to a snapshot poll had crashed the printer's camera server, which only a printer restart recovered. The hub starts on demand, stops after 60 s without viewers or snapshots, never serves a frame older than 5 s, and reconnects with exponential backoff (2 s doubling to 120 s, one video enable per step). Live viewers can cap their frame rate with `?fps=` (1-20). The CC2 camera no longer offers a stream source, so Home Assistant's stream worker and go2rtc cannot open a second connection.

## [2.12.2.5] - 2026-09-21

### Changed

- The CC2 MQTT client ID is derived from the printer's serial number, so restarts and reloads reuse one registration on the printer instead of adding a new one each time.

## [2.12.2.4] - 2026-09-21

### Added

- A watchdog that logs when the CC2 camera port stops or starts listening.

### Fixed

- Camera passive mode used the wrong camera address on a CC2, so every snapshot failed. It also no longer sends a video command at startup, and stays on when the options are saved again.

## [2.12.2.3] - 2026-09-21

### Added

- Every CC2 camera log line carries the `CC2CAM` marker, with one summary line per snapshot.

## [2.12.2.2] - 2026-09-21

First release of this fork, based on upstream 2.12.2.

### Added

- Camera passive mode for the CC2, which reads the stream without sending any video commands.
- CC2 camera telemetry in the log.

### Fixed

- `camera.snapshot` works on the CC2 chamber camera.
- CC2 video slots are released after use, so they no longer run out.

## [2.12.2] and earlier (upstream)

These changes come from the upstream project. Its
[releases](https://github.com/danielcherubini/elegoo-homeassistant/releases)
have the full history.

### Added

- Canvas (AMS) support for the Centauri Carbon (CC1): per-slot filament sensors, active tray, and filament colors, matching the existing CC2 support. Canvas presence is auto-detected during setup and stored per printer.
- Per-slot filament usage sensors for the CC1 via the gcode capture proxy. The proxy URL is now configured in the WebSocket printer options, and works with or without a Canvas installed.
- New FDM print states reported verbatim from the printer — auto leveling, resonance testing, preheating/homing/leveling completed, auto feeding, and filament unload states — with an explicit `unrecognized` fallback so unknown codes can no longer freeze the status sensor.
- New `update_ip` service: change a printer's IP address from the Developer Tools UI or an automation (e.g. an external IP-detection script) without deleting and re-adding the integration; the config entry reloads with the new address and the service reports whether the printer is reachable at it.

### Changed

- FDM print status codes now map 1:1 from the printer's own status table instead of being approximated through resin states; mid-print milestones no longer surface as misleading states like "leveling".
- Config entries migrate automatically (v4 → v5) to record the per-printer Canvas flag; no action is needed.

### Fixed

- WebSocket discovery now recognizes hostnames by their resolved IPv4 address, and options updates validate the newly submitted address.
- CC1 print status no longer sticks on a stale state for the remainder of a job when the printer holds an unmapped milestone code.
- The Canvas auto-detection step in setup is bounded by a timeout, so a device that accepts connections but never answers can no longer hang the config flow.

### Breaking changes

- The unique ID format for entities has changed to include the machine ID. This may cause Home Assistant to create new entities. The integration will attempt to migrate existing entities to the new format, but this may not be successful in all cases. If you experience issues, you may need to remove and re-add the integration.

[Unreleased]: https://github.com/nict41/HACS-elegoo-integration/compare/v2.12.3.9...main
[2.12.3.9]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.9
[2.12.3.8]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.8
[2.12.3.7]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.7
[2.12.3.6]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.6
[2.12.3.5]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.5
[2.12.3.4]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.4
[2.12.3.3]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.3
[2.12.3.2]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.2
[2.12.3.1]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.1
[2.12.3.0]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.3.0
[2.12.2.5]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.2.5
[2.12.2.4]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.2.4
[2.12.2.3]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.2.3
[2.12.2.2]: https://github.com/nict41/HACS-elegoo-integration/releases/tag/v2.12.2.2
[2.12.2]: https://github.com/danielcherubini/elegoo-homeassistant/releases/tag/v2.12.2
