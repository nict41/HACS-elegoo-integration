# Canvas spool tracking

Estimates how much filament is left on the spool in each Canvas tray. Printers
with a Canvas get these entities automatically:

| Entity | What it is |
|---|---|
| `sensor.<printer>_a1_remaining` … `a4_remaining` | Grams left on the spool. `unknown` until the spool is set or a new spool is loaded. |
| `button.<printer>_a1_new_spool` … `a4_new_spool` | Resets the tray to the New Spool Weight. |
| `number.<printer>_new_spool_weight` | Grams assumed for a new spool (default 1000). |
| `number.<printer>_filament_usage_factor` | Scales the slicer's grams (default 1.00). |

## How usage is worked out

The printer does not report spool weight, so the remaining amount is the
starting amount minus what each print uses. While a print runs, the tracker
takes the file's planned grams (from the printer's file details) times the rise
in percent complete, and charges it to the tray that is feeding at that moment.

- **Completed print:** charged its full planned grams.
- **Stopped print:** charged only for how far it got.
- **Auto-refill:** when a tray runs out and the printer switches trays, each
  tray pays for its own share.
- **Any slicer:** the grams come from the printer, not from the slicer that
  sent the file.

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

## Data

Saved in `.storage/elegoo_printer.<entry_id>.spools`, so it survives restarts.
The `elegoo_printer_spool_loaded` and
`elegoo_printer_spool_ran_out` events fire on those changes, for automations.
`elegoo_printer_spool_empty_report` (`tray`, `count`) fires when the feeding tray
briefly reads empty mid-print. The count is for the current print and is also the
`empty_reports` attribute.
