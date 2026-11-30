# Home Assistant Lovelace Card — Whirlpool FFB 8248 BV IL

Zero-dependency Home Assistant Lovelace custom card (`whirlpool-washer-panel-card`) mirroring the physical **Whirlpool FFB 8248 BV IL** (FreshCare+ Big Digit / WINDY) front fascia, backed by [firmware/washer-smart-module.yaml](../firmware/washer-smart-module.yaml).

## Features

- **Hybrid Smart Fascia (`show_dial: auto | always | never`):**
  - **Wide (`>= 640px`, desktop / wall tablet):** Renders the full brushed-silver 14-program read-only rotary dial with elbow leader lines and flanking `ON/OFF` (`⏻`) and white-backlit `Start / Pause` (`▶‖`) buttons beside the chrome-trimmed glossy jet-black display bezel.
  - **Compact (`< 640px`, mobile / 1-column HA card):** Collapses the read-only dial into a clean top Program Pill + `⏻` / `▶‖` bar over the full-width 3-left / 3-right black bezel.
- **Authentic 3-Left / 3-Right Glossy Black Bezel (Verified Against `18:88` Lamp Test):**
  - **Left 3 buttons:** `Temperature`, `Spin Speed`, `Intensive Rinse` — showing live decoded values right on each button (`40°C`, `1000`, `+1..+3`).
  - **Center black LED glass:** Inline SVG 7-segment display (`H:MM`, `End`, `dOn`, `h2o`, `18:88`, `F20`, `At`, `----`), physical lamp-test LED layout (far-left red `Call Service` wrench & inert `Water Filter` grid, top `Wash` / `Rinse` / `Spin` / red `Door Locked` / red `No Water` / `FreshCare+`, right-side `Key Lock` & `Start Delay`).
  - **Right 3 buttons:** `FreshCare+`, `Start Delay`, and `Clean+ / Key Lock (3 sec)` (with dedicated `🔑 3 sec` sub-trigger).
- **Automatic Prefix Detection & Missing-Entity Feedback:**
  - If your Home Assistant device was renamed (for example, `Main Bathroom Washing Machine` → `main_bathroom_washing_machine_`), omitting `entity_prefix`, setting `entity_prefix: auto`, or leaving the default `washing_machine_` automatically detects a unique `sensor.<prefix>cycle_state` / `button.<prefix>power_toggle` prefix.
  - If no entities match a configured prefix (or a button entity is missing from `hass.states`), the card shows a clear inline warning instead of silently appearing powered off.
- **HA Theme-Adaptive Outer Card:** Inherits Home Assistant Light and Dark Mode CSS variables (`--ha-card-background`, `--primary-text-color`, `--divider-color`, etc.) while keeping the authentic glossy black display glass.
- **Hardware-Safe Interlocks:**
  - Inline 2-step confirmation (4 s auto-expire) + visual ESP32 GPIO hold progress bar before triggering `Cancel Cycle (3s Power Hold)`, `Child Lock Toggle (3s Hold)`, `Demo Mode` holds, or `Restart Controller`.
  - Brief client-side cooldown (`400 ms` on taps, `3.5 s` on 3 s holds) mirroring the firmware's `button_busy` interlock.
- **Smart Telemetry Bar & Collapsible Diagnostics Drawer:**
  - Progress bar (`0–100%`), `Program Runtime`, live sump `Water Temperature`, `Timer Hold / Rebalancing`, `Door Open`, `Door Lock Cooldown`, `Piezo Buzzer`, and `Unverified Bus Alert` chips.
  - Optional collapsible Diagnostics drawer (`ACU FW`, `I2C Bus Active`, `Last Stored Fault`, `Unverified Alert Flag`, `I2C Sniffer Diagnostics`, `ACU Step Bitmask`, `Remaining Time Source`, Wi-Fi/Uptime, and diagnostic actions).

---

## Installation in Home Assistant

1. Copy [`whirlpool-washer-panel-card.js`](./whirlpool-washer-panel-card.js) to your Home Assistant `www` folder:
   ```text
   /config/www/whirlpool-washer-panel-card.js
   ```
2. Register the Lovelace resource in Home Assistant:
   - Go to **Settings → Dashboards → (⋮ menu) → Resources → Add Resource**
   - **URL:** `/local/whirlpool-washer-panel-card.js`
   - **Resource type:** `JavaScript Module`
3. Reload the browser cache (`Ctrl+Shift+R`) and add the card via YAML or the card picker (`Whirlpool Washer Panel (FFB 8248 BV IL)`). See [`dashboard-example.yaml`](./dashboard-example.yaml) for ready-to-paste examples.

---

## Configuration Options

| Option | Type | Default | Description |
|---|---|---|---|
| `entity_prefix` | `string` | `"washing_machine_"` *(auto-detects if unmatched)* | Prefix matching your HA device entity slug (e.g. `main_bathroom_washing_machine_`). Use `"auto"` or omit to auto-detect a single washer device. |
| `show_dial` | `"auto" \| "always" \| "never"` | `"auto"` | Controls the read-only brushed-silver 14-program rotary dial (`auto` switches at `640px` card width via `ResizeObserver`). |
| `show_telemetry_bar` | `boolean` | `true` | Shows/hides the bottom progress bar and smart telemetry chips (Runtime, Water Temp, Rebalancing, Door alerts). |
| `show_diagnostics` | `boolean` | `false` | Enables the collapsible Diagnostics accordion (ACU FW, I2C counters, Demo Mode holds, Restart ESP32). |
| `title` | `string` | `""` | Optional card header title + live cycle state badge. |
| `entities` | `object` | `{}` | Optional per-key entity ID overrides (keys match `ENTITY_DEFINITIONS` in `whirlpool-washer-panel-card.js`). |

### Minimal YAML Example

```yaml
type: custom:whirlpool-washer-panel-card
entity_prefix: washing_machine_
show_dial: auto
show_telemetry_bar: true
show_diagnostics: false
```

---

## Offline Browser Preview & Simulator

You can test every firmware state, HA Light/Dark theme, responsive width (`820px` / `660px` / `480px` / `375px`), and interactive mock button calls offline without a Home Assistant server:

```powershell
cd homeassistant
python -m http.server 8125
```

Then open `http://localhost:8123/preview.html` in any modern browser.
