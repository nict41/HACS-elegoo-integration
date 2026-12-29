# Canvas spool tracking

Estimates how much filament is left on the spool in each Canvas tray.

## Contents

- [Requirements](#requirements)
- [Entities](#entities)
- [How usage is worked out](#how-usage-is-worked-out)
- [Spool changes](#spool-changes)
- [Setting a spool from its weight](#setting-a-spool-from-its-weight)
- [Calibrating the usage factor](#calibrating-the-usage-factor)
- [Events](#events)
- [Troubleshooting](#troubleshooting)
- [Data](#data)

## Requirements

| Printer | What it needs |
|---|---|
| Centauri Carbon 2 | Nothing more. The printer reports each file's planned weight. |
| Centauri Carbon | **Canvas/AMS installed** turned on in the integration's options, and [elegoo-printer-proxy](https://github.com/lantern-eight/elegoo-printer-proxy) set as the **GCode proxy URL**. This printer doesn't report a file's weight, so without the proxy the entities appear but no usage is subtracted. |

## Entities

| Entity | What it is |
|---|---|
| `sensor.<printer>_a1_remaining` … `a4_remaining` | Grams left on the spool. `unknown` until the spool is set or a new spool is loaded. |
| `button.<printer>_a1_new_spool` … `a4_new_spool` | Resets the tray to the New Spool Weight. |
| `number.<printer>_new_spool_weight` | Grams assumed for a new spool (100–5000, default 1000). |
| `number.<printer>_filament_usage_factor` | Scales the slicer's grams (0.50–1.50, default 1.00). |

## How usage is worked out

The printer does not report spool weight, so the remaining amount is the
starting amount minus what each print uses. While a print runs, the tracker
takes the file's planned grams (from the printer's file details, or from the
proxy on a Centauri Carbon) times the rise
in percent complete, and charges it to the tray that is feeding at that moment.

- **Completed print:** charged its full planned grams.
- **Stopped print:** charged only for how far it got.
- **Auto-refill:** when a tray runs out and the printer switches trays, each
  tray pays for its own share.
- **Any slicer:** on a Centauri Carbon 2 the grams come from the printer, so it
  doesn't matter which slicer sent the file.
- **Home Assistant not running:** progress made while it was off is charged to the
  tray feeding when it comes back. A print that starts and finishes while it is off
  isn't counted.

The printer's percent complete follows the G-code's extrusion closely: checked
against the G-code at three run-out points, it was within one percent each
time. The active tray is read every 30 seconds, so a tray switch can bill a few
seconds of printing to the old tray.

## Spool changes

- **Empty tray loaded:** assumed to be a new spool of New Spool Weight, and a
  notification says so. If it is a part-used spool, set its weight (below).
- **Tray empties mid-print:** the spool ran out, so the tray is set to 0. The
  tray that is feeding only counts as empty once the printer pauses, switches
  tray, or keeps reporting it empty for 3 minutes, because the printer can
  report it empty for a few seconds while still printing from it. The
  grams it gave since it was loaded are kept in the `used_at_last_runout`
  attribute.
- **Spool taken out between prints:** the remaining amount is kept.
- **Spool swapped without the tray reading empty, or moved between trays:**
  the printer cannot see this. Press New Spool or set the weight yourself.

## Setting a spool from its weight

Weigh the spool, subtract the empty spool's weight, then call:

```yaml
action: elegoo_printer.set_spool_remaining
target:
  entity_id: sensor.centauri_carbon_2_a3_remaining
data:
  remaining: 650        # grams of filament left
  spool_weight: 1000    # optional: grams when new
```

## Calibrating the usage factor

When a spool that started at a known weight runs out, compare
`used_at_last_runout` with that weight. For example, a 1000 g spool that ran
out at 1100 g used means the slicer's grams run about 10% high: set the usage
factor to 1000 / 1100 = 0.91.

## Events

Use these in automations. `tray` is 1–4, for A1–A4.

| Event | Data | Fires when |
|---|---|---|
| `elegoo_printer_spool_loaded` | `tray`, `assumed_grams` | A spool goes into an empty tray |
| `elegoo_printer_spool_ran_out` | `tray`, `estimated_used` | A tray empties during a print |
| `elegoo_printer_spool_empty_report` | `tray`, `count` | The feeding tray briefly reads empty mid-print. `count` is for the current print, and is also the `empty_reports` attribute. |

For example, to be told on your phone when a spool runs out:

```yaml
alias: Spool ran out
triggers:
  - trigger: event
    event_type: elegoo_printer_spool_ran_out
actions:
  - action: notify.notify
    data:
      message: "Canvas tray A{{ trigger.event.data.tray }} has run out."
```

## Troubleshooting

- **Remaining shows `unknown`:** the tracker doesn't know what is on the spool yet.
  Press **New Spool**, or [set its weight](#setting-a-spool-from-its-weight).
- **The amount never goes down:** on a Centauri Carbon, check that the proxy is set up
  and that the slicer uploads through it. The `last_print_used` attribute shows what the
  last print was charged.
- **A part-used spool shows as full:** a spool put into an empty tray is assumed to be
  new. Set its weight.
- **`empty_reports` keeps rising:** the filament may be snagging on its way to the
  printer.

## Data

Saved in Home Assistant's `.storage/elegoo_printer.<entry_id>.spools`, so it survives
restarts and is part of Home Assistant backups.
