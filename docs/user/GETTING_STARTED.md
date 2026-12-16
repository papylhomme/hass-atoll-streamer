# Getting Started with Atoll Streamer

## Supported Devices

ATOLL Electronique Signature streamers running the StreamUnlimited StreamSDK local HTTP API, including:

- SDA200 Signature / SDA300 Signature
- ST200 Signature / ST300 Signature
- MS120

## Setup

### Automatic Discovery

When your ATOLL streamer is connected to the same LAN as Home Assistant, it broadcasts its presence via SSDP/UPnP.
Home Assistant will detect it automatically under **Settings** → **Devices & services** → **Discovered**. Click
**Configure** to add it.

### Manual Setup

1. Open **Settings** → **Devices & services** → **+ Add Integration**.
2. Search for **Atoll Streamer**.
3. Enter the streamer's IP address (or hostname) and HTTP port (default: `80`).
4. Submit to create the device and `media_player` entity.

## Notes on Power and Inputs

- Turning the streamer **off** puts it into **network standby**, so it remains reachable on the network and can be woken
  again from Home Assistant.
- When waking from standby, ATOLL streamers do not restore the previous input automatically. Calling `select_source`
  while the streamer is off wakes it up and switches directly to that input.
