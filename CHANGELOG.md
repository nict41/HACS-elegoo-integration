# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added

- Estimated filament remaining per Canvas tray, with no Spoolman or G-code proxy needed: `A1`-`A4 Remaining` sensors (grams), `A1`-`A4 New Spool` buttons, a `New Spool Weight` setting (default 1000 g) and a `Filament Usage Factor` setting. Each print is billed as it runs: the file's grams times the rise in percent complete, charged to the tray feeding at that moment. That covers stopped prints, auto-refill switching trays mid-print, and prints sent from any slicer. A tray that empties mid-print is set to 0 (and the grams it gave are kept as `used_at_last_runout`, for checking the usage factor). A tray that goes from empty to loaded is assumed to be a new spool and a notification says so. The new `elegoo_printer.set_spool_remaining` action sets a tray from a weighed spool. Data is saved in `.storage` and survives restarts. See [docs/SPOOL_TRACKING.md](docs/SPOOL_TRACKING.md).

- The spool tracker now fires an `elegoo_printer_spool_empty_report` event (`tray`, `count`) each time the feeding tray briefly reads empty mid-print, and the `Remaining` sensors have an `empty_reports` attribute with the count for the current print. Repeated reports can mean the filament is snagging.

- Canvas (AMS) support for the Centauri Carbon (CC1): per-slot filament sensors, active tray, and filament colors, matching the existing CC2 support. Canvas presence is auto-detected during setup and stored per printer.
- Per-slot filament usage sensors for the CC1 via the gcode capture proxy. The proxy URL is now configured in the WebSocket printer options, and works with or without a Canvas installed.
- New FDM print states reported verbatim from the printer — auto leveling, resonance testing, preheating/homing/leveling completed, auto feeding, and filament unload states — with an explicit `unrecognized` fallback so unknown codes can no longer freeze the status sensor.
- New `update_ip` service: change a printer's IP address from the Developer Tools UI or an automation (e.g. an external IP-detection script) without deleting and re-adding the integration; the config entry reloads with the new address and the service reports whether the printer is reachable at it.

### Changed

- FDM print status codes now map 1:1 from the printer's own status table instead of being approximated through resin states; mid-print milestones no longer surface as misleading states like "leveling".
- Config entries migrate automatically (v4 → v5) to record the per-printer Canvas flag; no action is needed.

### Fixed

- The spool tracker no longer resets a tray to a new spool when the printer briefly reports it empty mid-print. The CC2 can report the feeding tray empty for about 30 seconds while it keeps printing from it, and each time the tray was set to 0 g and then to a full spool. A feeding tray now counts as run out only when the printer pauses, switches to another tray, or keeps reporting it empty for 3 minutes.

- During a print, the `A1`-`A4 Color` and `Name` sensors took the print file's filament list ahead of the Canvas, but that list is numbered by the slicer's filament, not by tray. A print whose filament 0 was black relabelled a loaded yellow tray A1 as black "PLA" until the next print. A loaded Canvas tray now always reports its own colour and name; the file's list is only used for slots without a loaded tray.

- A Canvas tray that is feeding filament reports status 2, which was read as empty. Its `enabled` attribute showed false while printing, and the spool tracker took the start of each print as that tray running out (setting it to 0 g) and the end of each print as a new spool being loaded. Status 2 now counts as loaded.

- CC2 print status no longer shows `printing` on an idle printer after homing or leveling outside a print. The printer keeps reporting the last homing/leveling sub-status once it returns to idle, and those sub-states were mapped to `printing`/`leveling` regardless of the machine status, so the sensor stayed stuck until the next real print and blocked automations waiting for idle (auto power-off). They now only count while the machine status is printing.
- CC2 chamber camera: the printer now only ever sees one camera connection. A new frame hub holds a single MJPEG connection and serves every snapshot and every live viewer from it, instead of each consumer opening its own. A live view running next to a snapshot poll had crashed the printer's camera server, which only a printer restart recovered. The hub starts on demand, stops after 60 s without viewers or snapshots, never serves a frame older than 5 s, and reconnects with exponential backoff (2 s doubling to 120 s, one video enable per step). Live viewers can cap their frame rate with `?fps=` (1-20). The CC2 camera no longer offers a stream source, so Home Assistant's stream worker and go2rtc cannot open a second connection.
- WebSocket discovery now recognizes hostnames by their resolved IPv4 address, and options updates validate the newly submitted address.
- CC1 print status no longer sticks on a stale state for the remainder of a job when the printer holds an unmapped milestone code.
- The Canvas auto-detection step in setup is bounded by a timeout, so a device that accepts connections but never answers can no longer hang the config flow.

### Breaking Changes

- The unique ID format for entities has changed to include the machine ID. This may cause Home Assistant to create new entities. The integration will attempt to migrate existing entities to the new format, but this may not be successful in all cases. If you experience issues, you may need to remove and re-add the integration.
