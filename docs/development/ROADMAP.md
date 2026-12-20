# Roadmap

Planned features and improvements for future releases of **Atoll Streamer**.

## Media Browsing (`browse_media` and `play_media`) — Implemented

- `AtollStreamerMediaPlayer` exposes `MediaPlayerEntityFeature.BROWSE_MEDIA` and `PLAY_MEDIA`, backed by
  `AtollClient.browse()` and `AtollClient.play()`:
  - Browse Internet Radio (`ui:/airable_radios` and `atollfavorites:/airableRadios`), Airable services (Deezer, Qobuz,
    TIDAL, Amazon, HIGHRESAUDIO), local playlists, and USB/UPnP folders.
  - Handle `BrowseNode.interactive` gracefully (services requiring login in the ATOLL companion app) with a localized
    inline notice container (keeping the Media Browser dialog open) and without submitting forms or exposing
    destructive actions.
  - Respect pagination (`BrowseNode.next_start` / `has_more`) with synthetic `"Next page"` folders so large containers
    stay responsive.

## Audio Stream Info (Diagnostic Sensors) — Implemented

- `PlayerState` parses stream metadata from `player:player/data` (`activeResource`) and exposes four diagnostic
  `sensor` entities (`EntityCategory.DIAGNOSTIC`, disabled by default):
  - `audio_codec` (string, e.g. `flac`, `mp3`, or MIME type)
  - `sample_rate` (Hz, suggested display unit `kHz`, e.g. `44.1 kHz`, `88.2 kHz`, `192.0 kHz`)
  - `bit_depth` (bit depth, e.g. `16 bit`, `24 bit`)
  - `bit_rate` (bits/s, suggested display unit `kbit/s`)

## Additional ATOLL Hardware Settings (`settings:/atoll/*`)

Discovered via `getRows ui:/settings` (model-filtered) rather than raw `settings:/atoll` (which registers the full
cross-model schema on StreamSDK 2.7.2, including silent no-ops like `audioBalance` on an SDA200 Signature):

| StreamSDK Node                          | Type   | Range / Values     | Device Label (FR)                     | Status                                                       |
| --------------------------------------- | ------ | ------------------ | ------------------------------------- | ------------------------------------------------------------ |
| `settings:/atoll/maxVolume`             | `i32_` | `0..100`, step 1   | Limite de volume                      | **Implemented** (`number`, `CONFIG`)                         |
| `settings:/atoll/audioBalance`          | `i32_` | `-9..9`, step 1    | Balance                               | **Implemented** (`number`, `CONFIG`, slider; model-filtered) |
| `settings:/atoll/softvol`               | `bool` | `true` / `false`   | Volume de la sortie numérique         | **Implemented** (`switch`, `CONFIG`)                         |
| `settings:/atoll/menuEntries/*/enabled` | `bool` | per physical input | `coaxial1/2`, `line1/2`, `optical1/2` | **Implemented** (`switch`, `CONFIG`, disabled def.)          |

- Every hardware-setting entity degrades gracefully: `get_hardware_settings()` reads `ui:/settings`, so models that do
  not expose a node (such as `audioBalance` on the SDA200, or `maxVolume` on pure streamers without a built-in
  preamp/amp) omit the entity automatically.
- **Do not expose** `settings:/atoll/deviceId` (internal hardware model selector).

## Multi-Model Verification

- Validate SSDP `manufacturer` strings, physical input lists (`ui:/localIn`), and `settings:/atoll/*` availability
  across the rest of the ATOLL Signature lineup (ST200, ST300, SDA300, MS120).
