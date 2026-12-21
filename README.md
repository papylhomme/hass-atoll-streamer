<!-- ha-marketplace:exclude-start -->

# Atoll Streamer

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

![Project Maintenance][maintenance-shield]
[![Checks][checks-shield]][checks]

<!-- ha-marketplace:exclude-end -->

<!-- blueprint-origin:start -->
<!-- Optional: move or delete this block. If you keep the seals, leave them unchanged; the sentence is yours.
     The release notes get them from .github/release-notes/footer.md. -->
<a href="https://github.com/jpawlowski/ha-integration-blueprint/blob/main/docs/blueprint/BUILT_ON.md#cared-for">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jpawlowski/ha-integration-blueprint/main/docs/blueprint/assets/cared-for-dark.svg">
    <img src="https://raw.githubusercontent.com/jpawlowski/ha-integration-blueprint/main/docs/blueprint/assets/cared-for-light.svg" alt="Cared for by a person" width="120" height="120" align="right">
  </picture>
</a>
<a href="https://github.com/jpawlowski/ha-integration-blueprint/blob/main/docs/blueprint/BUILT_ON.md#built-to-last">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jpawlowski/ha-integration-blueprint/main/docs/blueprint/assets/built-to-last-dark.svg">
    <img src="https://raw.githubusercontent.com/jpawlowski/ha-integration-blueprint/main/docs/blueprint/assets/built-to-last-light.svg" alt="Built to last, HA Blueprint" width="120" height="120" align="right">
  </picture>
</a>

AI tools help build this. Deciding what goes in and keeping it working still takes a person's time.
<!-- blueprint-origin:end -->

Home Assistant custom integration for **ATOLL Electronique Signature streamers** (SDA200, ST200, ST300, SDA300, MS120)
over their local StreamSDK HTTP API.

## ✨ Features

- **Local Control**: Communicates directly with your streamer on the local network — no cloud account or credentials
  required.
- **Auto-Discovery**: Automatically discovers ATOLL streamers on your network via SSDP/UPnP.
- **Power & Inputs**: Turn the streamer on/off (network standby) and switch between physical inputs (Optical, Coaxial,
  Line, etc.) — capabilities not exposed by generic DLNA.
- **Volume & Transport**: Control volume, mute, play/pause, stop, and next/previous track, and view now-playing
  metadata.
- **Media Browsing**: Browse and play Internet Radio, Airable streaming services, local playlists, USB storage, and
  UPnP servers directly from Home Assistant's Media Browser.
- **Reconfigurable**: Update the host or port anytime without removing the integration.
- **Diagnostics**: Download redacted device and coordinator diagnostics for troubleshooting.

**This integration sets up the following platforms:**

| Platform       | Description                                                                                     |
| -------------- | ----------------------------------------------------------------------------------------------- |
| `media_player` | Power, volume, mute, physical input selection, transport control, and media browsing            |
| `number`       | Hardware maximum volume limit (`0..100`) and audio balance (`-9..9`)                            |
| `sensor`       | Diagnostic audio stream format sensors (codec, sample rate, bit depth, bit rate; disabled def.) |
| `switch`       | Digital output volume control (`softvol`) and per-input enable/disable toggles                  |

> [!NOTE]
> Streaming playback via DLNA / Music Assistant continues to work alongside this integration through Home Assistant's
> built-in DLNA Digital Media Renderer integration.

<!-- ha-marketplace:exclude-start -->

## 🚀 Quick Start

### Step 1: Install the Integration

**Prerequisites:** Home Assistant 2026.12 or newer, which has the Marketplace built in (**Settings** → **Marketplace**).

In the Marketplace, open this repository and select **Download**. It loads right away, without a restart.

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=papylhomme&repository=hass-atoll-streamer&category=integration)

<details>
<summary><strong>Manual Installation (Advanced)</strong></summary>

1. Download `atoll_streamer.zip` from the [latest release][releases]
2. Unpack it into `custom_components/atoll_streamer/` in your Home Assistant configuration directory
3. Restart Home Assistant

</details>

### Step 2: Add and Configure the Integration

#### Option 1: Automatic Discovery (SSDP)

If your ATOLL streamer is on the same network as Home Assistant, it will appear automatically under
**Settings** → **Devices & services** → **Discovered**. Click **Configure** and confirm.

#### Option 2: Manual Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=atoll_streamer)

1. Go to **Settings** → **Devices & services** → **+ Add Integration**
2. Search for **Atoll Streamer**
3. Enter the streamer's IP address or hostname and HTTP API port (default `80`)

## 📖 Documentation

- [Getting Started](docs/user/GETTING_STARTED.md)
- [Configuration](docs/user/CONFIGURATION.md)
- [Examples](docs/user/EXAMPLES.md)
- [Roadmap](docs/development/ROADMAP.md)

<!-- ha-marketplace:exclude-end -->

---

## 🤖 AI-Assisted Development

> [!NOTE]
> **Transparency Notice:** This integration was developed with assistance from AI coding agents. See
> [`AI_POLICY.md`](AI_POLICY.md) for guidance.
>
> - **AI assistance:** substantial
> - **Human review:** maintainer-directed design and live-device verification
> - **Automated tests:** mocked unit and integration tests for config flow, coordinator, device registry, media player,
>   and translations
> - **Real-device testing:** verified on an ATOLL SDA200 Signature over local network (SSDP discovery and live
>   `media_player` entity)
> - **Known limitations:** polling runs every 5 seconds; Airable services that require login must be authenticated in
>   the ATOLL companion app.
>
> If you encounter unexpected behavior, please [open an issue](../../issues) on GitHub.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

<!-- ha-marketplace:exclude-start -->

---

**Made with ❤️ by [@papylhomme][user_profile]**

<!-- ha-marketplace:exclude-end -->

---

[checks]: https://github.com/papylhomme/hass-atoll-streamer/actions/workflows/lint.yml
[checks-shield]: https://img.shields.io/github/actions/workflow/status/papylhomme/hass-atoll-streamer/lint.yml?branch=main&label=checks&style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/papylhomme/hass-atoll-streamer.svg?style=for-the-badge
[commits]: https://github.com/papylhomme/hass-atoll-streamer/commits/main
[license-shield]: https://img.shields.io/github/license/papylhomme/hass-atoll-streamer.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40papylhomme-blue.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/papylhomme/hass-atoll-streamer.svg?style=for-the-badge
[releases]: https://github.com/papylhomme/hass-atoll-streamer/releases
[user_profile]: https://github.com/papylhomme
