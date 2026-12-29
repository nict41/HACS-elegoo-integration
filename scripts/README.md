# Development scripts

Tools for collecting data from a real printer, and simulated printers for testing
without one. Set up the project first: see the [development guide](../DEVELOPMENT.md).

| Script | Run with | What it does |
|---|---|---|
| `cc2_mqtt_debug.py` | `uv run python scripts/cc2_mqtt_debug.py <ip>` | [Collects data from a Centauri Carbon 2](#centauri-carbon-2) |
| `extract_cc2_data.py` | `make extract` | [Collects data from a printer that uses SDCP over a WebSocket](#sdcp-printers) |
| `test_server.py` | `make test-server` | Simulates a WebSocket (SDCP) printer |
| `test_mqtt_printer.py` | `make test-mqtt-printer` | Simulates an MQTT (SDCP) printer |
| `test_cc2_printer.py` | `make test-cc2-printer` | Simulates a Centauri Carbon 2 |
| `test_embedded_mqtt_broker.py` | `make test-mqtt-broker` | Runs the integration's built-in MQTT broker on its own |

## Collecting data from a printer

The raw messages from a printer are the most useful thing to attach to a bug report about
missing or wrong values. Which script to use depends on the printer.

### Centauri Carbon 2

The Centauri Carbon 2 (CC2) talks over MQTT, so use `cc2_mqtt_debug.py`. The printer must be in
LAN-only mode.

```bash
uv run python scripts/cc2_mqtt_debug.py 192.168.1.100          # no access code set
uv run python scripts/cc2_mqtt_debug.py 192.168.1.100 MYCODE   # your access code
```

If the first form can't connect, try `123456`, the printer's default password, in place
of `MYCODE`.

The script finds the printer, asks for its details and status, and records every
message for about 40 seconds. It writes `cc2_debug_<timestamp>.json` to the current folder.

> [!WARNING]
> The script turns the camera stream on and doesn't turn it off again. The CC2 allows one
> camera viewer at a time, so close other viewers first and don't run it during a print you
> care about.

### SDCP printers

`extract_cc2_data.py` works with printers that use SDCP over a WebSocket on port 3030, such
as the Centauri Carbon. Despite its name, it can't reach a CC2 on stock firmware, which keeps that
port closed.

```bash
make extract                            # find printers and choose one
make extract PRINTER_IP=192.168.1.100   # go straight to one printer
```

Each run writes `cc2_extractions/cc2_raw_extraction_<timestamp>.jsonl`, with one JSON
object per line:

| Field | Meaning |
|---|---|
| `timestamp` | When the message was sent or received |
| `direction` | `discovery`, `send` (to the printer) or `recv` (from it) |
| `message` | The complete message, for `send` and `recv` |
| `raw_response`, `source_address` | The reply and its sender, for `discovery` |

It asks for the printer's status, attributes, print history and Canvas slots. It also switches
the video stream and time-lapse on and then off, so **turn time-lapse back on afterwards
if you use it**. It doesn't move the printer, change files, or start or stop prints.

## Sharing the data

1. Read through the file first. It contains the printer's IP address, name and serial number
   or mainboard ID, and the names of files you have printed. Replace anything you want to
   keep private.
2. [Open an issue](https://github.com/nict41/HACS-elegoo-integration/issues/new/choose) and
   attach the file, with the printer's exact model and firmware version.

## Troubleshooting

- **No printer found:** check that the printer is on and on the same network as your
  computer, then give its IP address.
- **Connection failed:** a firewall may be blocking the port (1883 for a CC2, 3030 for
  SDCP printers), or the printer may have no free connections. Close the slicer and the
  Elegoo app and try again.
- **`extract_cc2_data.py` stops part-way:** what it had collected is already in the file.
