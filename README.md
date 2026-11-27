# ZTE Router Icons for Home Assistant

Shows the same status icons as the ZTE router's login page (`https://192.168.1.1/pub/login.htm`):
signal, LTE/LTE+, WAN traffic, SIM, Ethernet WAN, Wi-Fi, VoLTE/VoIP and SMS. No router login needed.
It reads the same unauthenticated XML endpoint the login page polls.

## Install

### With HACS (recommended)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=szupi-ipuzs&repository=ha_zte_router_icons&category=integration)

Click the button above, or do it by hand:

1. In HACS, open the **⋮** menu → **Custom repositories**.
2. Add `https://github.com/szupi-ipuzs/ha_zte_router_icons` with type **Integration**.
3. Find **ZTE Router Icons** in HACS, click **Download**, then restart Home Assistant.

### Manually

Copy `custom_components/zte_router_icons` to `/config/custom_components/zte_router_icons`, then restart Home Assistant.

### Set up

1. **Settings → Devices & services → Add integration → "ZTE Router Icons"**, host `192.168.1.1`.
2. Add the card to a dashboard (it is loaded automatically, no resource setup needed):

```yaml
type: custom:zte-router-icons-card
# optional:
# align: right          # left | center | right
# background: "#3A4252" # the router's header colour (icons are white)
# show_hidden: false    # also show icons the router currently hides
```

Hover over an icon to see the router's tooltip text. Click it to open the entity.

## Entities

There is one sensor per icon (`sensor.zte_router_signal`, `sensor.zte_router_sms`, ...). Each has:

- **state**: the router's tooltip text (e.g. `New Message`, `Ready`, `2.4GHz: OFF, 5GHz: ON`). For the signal sensor it is the bar level (0–4).
- **entity_picture**: the router's own icon image for the current state.
- **attributes**: `visible` (whether the login page shows it right now) plus details such as `unread`, `rssi`, `roaming`, `download_rate`/`upload_rate`, `wifi_2_4ghz`/`wifi_5ghz`.

You can use these in automations, for example to get notified when `sensor.zte_router_sms` becomes `New Message`.

## Notes

- The router's HTTPS uses a self-signed certificate and old ciphers only (`AES256-GCM-SHA384`). The integration accepts both, for this router only.
- It polls every 10 s (the login page polls every 3 s).
- The icon images in `icons/` were downloaded from the router (`/pub/images/`).
- The integration logo in `brand/` is the ZTE logo from the router's login page (`/pub/images/login-zte.png`), trimmed and scaled. Recent Home Assistant versions (checked on 2026.10) show it automatically; older ones show a placeholder.

## Releasing a new version

1. Bump `version` in `custom_components/zte_router_icons/manifest.json`.
2. Commit, then create a GitHub release with a matching tag (e.g. `v1.0.1`).

HACS offers the update to everyone who installed it.
