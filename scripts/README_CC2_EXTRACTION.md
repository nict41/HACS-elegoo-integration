# Centauri Carbon 2 Data Extraction Tool

This script helps gather diagnostic data from Centauri Carbon 2 printers to improve compatibility with this Home Assistant integration.

## Purpose

The `extract_cc2_data.py` script connects to your Centauri Carbon 2 printer and captures **raw WebSocket data** by running various SDCP commands.

**What it captures:**
- UDP discovery response (raw printer advertisement data)
- Printer capabilities and attributes
- Current status
- Print history
- AMS (Automatic Material System) configuration
- Video stream capabilities
- File management features
- Time-lapse features

**Important:** This script captures the **raw JSON messages** sent and received over WebSocket, without parsing them. Fields that the integration does not know about yet are therefore kept.

All data is saved to a **JSONL (JSON Lines) file** that can be shared with developers to improve support.

## Requirements

- Python 3.11+
- Network access to your Centauri Carbon 2 printer
- The printer must be powered on and connected to your network

## Installation

1. Clone this repository:

   ```bash
   git clone https://github.com/nict41/HACS-elegoo-integration.git
   cd HACS-elegoo-integration
   ```

2. Set up the development environment. This installs `uv` if it is missing,
   then the dependencies:

   ```bash
   make setup
   ```

## Usage

### Option 1: Interactive selection (recommended)

```bash
make extract
```

The script will:
1. Search your network for Elegoo printers
2. Display all discovered printers
3. **Ask you to select which printer to test** (if multiple are found)
4. Run all diagnostic commands on the selected printer

### Option 2: Specify your printer's IP address (skip selection)

```bash
make extract PRINTER_IP=192.168.1.100
```

This skips the interactive selection and goes straight to the specified printer.

## Output

The script creates a timestamped **JSONL (JSON Lines) file** in the `cc2_extractions/` directory:

```text
cc2_extractions/cc2_raw_extraction_20250102_143052.jsonl
```

### JSONL Format

Each line is a complete JSON object. There are two types of entries:

**Discovery entries:**

```json
{"timestamp": "2025-01-02T14:30:50.000000", "direction": "discovery", "source_address": "192.168.1.100:3000", "raw_response": "..."}
```

**WebSocket message entries:**

```jsonc
{"timestamp": "2025-01-02T14:30:52.123456", "direction": "send", "message": {...}}
{"timestamp": "2025-01-02T14:30:52.456789", "direction": "recv", "message": {...}}
{"timestamp": "2025-01-02T14:30:53.789012", "direction": "recv", "message": {...}}
```

**Fields:**
- `timestamp`: When the message/discovery occurred
- `direction`: Either `"discovery"` (UDP discovery response), `"send"` (we sent to printer), or `"recv"` (printer sent to us)
- `message`: The complete raw JSON WebSocket message (for send/recv entries)
- `raw_response`: The raw UDP discovery response string (for discovery entries)
- `source_address`: IP:port of discovery response (for discovery entries)

**Benefits of JSONL:**
- Easy to parse line-by-line
- Won't break if one message is malformed
- Can grep/filter for specific commands
- Preserves exact send/receive order
- No data is lost or transformed by models

## Sharing Data

To help improve Centauri Carbon 2 support:

1. Run the extraction script on your printer
2. Locate the **JSONL file** in `cc2_extractions/`
3. [Open an issue](https://github.com/nict41/HACS-elegoo-integration/issues)
4. Attach the JSONL file to the issue
5. Include any additional context about your printer:
   - Exact model name
   - Firmware version
   - Any accessories (AMS, enclosure, etc.)
   - Any issues you've encountered

**Privacy Note:** The JSONL file contains printer information like IP address, printer name, and file names. You may want to review it before sharing if you have sensitive file names.

## Safety

Apart from briefly switching the video stream and time-lapse on and off (see
below), the script only reads from the printer. It does not:
- Move printer axes (skips XYZ move/home commands)
- Delete files (skips file delete commands)
- Modify printer settings (skips rename/modify commands)
- Start, stop, or pause prints (skips print control)
- Delete print history (skips history delete)
- Load/unload filament (skips AMS loading commands)

All commands are safe to run on a printer that is idle or actively printing.

**What it does send:**
- Status requests (read current state)
- Attribute requests (read printer info)
- File list requests (read available files)
- History requests (read print history)
- AMS slot/mapping info requests (read multi-material config)
- Video and time-lapse on, then off (time-lapse is left off, so turn it back on if you use it)

## Troubleshooting

### "No printer found"
- Ensure your printer is powered on
- Check that the printer is connected to your network
- Verify you can ping the printer's IP address
- Try specifying the IP address manually

### "Failed to connect"
- Ensure port 3030 is accessible on your network
- Check if your firewall is blocking the connection
- Verify the printer's web interface is accessible

### Script crashes or hangs
- The script saves data after each command, so partial data is preserved
- Check the JSON file for any errors that were captured
- Try running again with a specific IP address

## Advanced Usage

### Running directly with uv (without Makefile)

```bash
uv run scripts/extract_cc2_data.py
# Or with specific IP:
uv run scripts/extract_cc2_data.py 192.168.1.100
```

### Collecting data from multiple printers

Run the script multiple times, once for each printer. Each run creates a separate timestamped file:

```bash
make extract PRINTER_IP=192.168.1.100
make extract PRINTER_IP=192.168.1.101
make extract PRINTER_IP=192.168.1.102
```

## Support

If the script itself fails, check its console output and the JSONL file for
errors, then [open an issue](https://github.com/nict41/HACS-elegoo-integration/issues)
with the details.
