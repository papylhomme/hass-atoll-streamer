# Configuration

Atoll Streamer is configured exclusively through the Home Assistant UI — no YAML configuration is needed.

## Connection Parameters

| Field | Required | Default | Description                                        |
| ----- | -------- | ------- | -------------------------------------------------- |
| Host  | Yes      | —       | IP address or hostname of the streamer on your LAN |
| Port  | Yes      | `80`    | Local StreamSDK HTTP API port                      |

## Reconfiguring an Existing Entry

If your streamer's IP address changes and SSDP does not update it automatically:

1. Go to **Settings** → **Devices & services** → **Atoll Streamer**.
2. Open the device's menu (`⋮`) and select **Reconfigure**.
3. Enter the updated host or port and submit.

Home Assistant verifies that the device at the new address has the same serial number before applying the change.

## Polling

The integration polls the streamer locally every 5 seconds for power, playback state, volume, mute, and now-playing
metadata. The list of enabled physical inputs is refreshed every 10 minutes while the streamer is online.
