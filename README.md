# Whirlpool FFB 8248 BV IL Smart Module & WINDY I²C Reverse Engineering

### See It in Action

*Control your washing machine remotely with zero cloud — tune wash cycles, track real-time phases, sump temperature, and fault alerts, trigger safety-confirmed Child Lock, and play custom piezo buzzer melodies right from Home Assistant ([see all 3 walkthroughs below](#live-compact-mode-walkthroughs-home-assistant-dark)).*

![Live Home Assistant Whirlpool washer card demonstrating remote option control, mid-wash pause, and Key Lock](./photos/readme/14-ha-remote-control.gif)

Non-invasive, 100% local ESP32 + ESPHome smart module and clean-room **Whirlpool / Indesit WINDY** I²C protocol reverse-engineering project for the **Whirlpool `FFB 8248 BV IL`** (8 kg Inverter, `FreshCare+ Big Digit`) washing machine.

By tapping the internal `~47 kHz` UI-to-ACU I²C bus passively and interfacing cleanly with the front-panel switches and piezo buzzer, a $5 ESP32 turns an offline appliance into a full Home Assistant controller — with zero cloud dependencies, zero protocol transmit interference, and all factory safety interlocks untouched.

![Whirlpool FFB 8248 BV IL Front Panel](./photos/readme/01-front-panel-hero.jpg)

### What You Get

- **100% Local Home Assistant Control:** Toggle Power, `3 s` Cancel Cycle, Start/Pause, Temperature, Spin Speed, Intensive Rinse, Clean+, FreshCare+, `3 s` Child Key Lock, and Start Delay (including closed-loop Cancel Delay back to `Off`) — with zero cloud dependency.
- **Custom Whirlpool Fascia Card (`v1.1.6`):** Zero-build Lovelace card mirroring the `FFB 8248 BV IL` 14-program dial, black-glass 7-segment display, live progress (`%`), sump water temperature (`°C`), and 2-step safety confirmations.
- **Built-in ESPHome Web UI (`web_server` v3):** Works out of the box at `http://<washer-ip>` with 6 grouped entity views even without Home Assistant, plus live GPIO sensing on all 8 physical front-panel buttons.
- **Actionable Alerts & Fault Decoding:** Real-time detection for wash end, door closed/locked, `h2o` (no water), timer-hold/unbalance sensing, and live `Fxx` ACU fault codes with `S[5]` sub-codes.
- **Custom Piezo Buzzer Melodies:** Hardware-PWM (`LEDC`) melody player on `GPIO13` (pure High-Z idle) with 6 selectable tracks, plus a CLI toolkit to compile custom `.melody` / `.rtttl` / `.mid` files into C++17 tables and audition piezo-modeled `.wav` previews.
- **Complete Open Hardware & Protocol Docs:** KiCad schematic + BOM, annotated PCB wiring walkthrough, printable SolidWorks 3D enclosure (`STL`), and documented **Whirlpool/Indesit WINDY `0x48` I²C protocol specification**.

> [!CAUTION]
> **NON-ISOLATED MAINS-REFERENCED GROUND — READ BEFORE WIRING OR FLASHING:**  
> The Whirlpool `FFB 8248 BV IL` ACU and UI PCBs derive their low-voltage `+12.7 V` and logic rails from a **non-isolated mains-referenced supply**. The low-voltage `GND` shared by the smart module is **live relative to Earth/Neutral** depending on plug orientation.  
> 1. **ALWAYS unplug the washing machine from AC mains** before opening panels, probing, soldering, or mounting hardware.  
> 2. **NEVER plug a USB cable into the ESP32 while the module is connected to the washer** (even when "turned off" at the front panel). Flash initially via USB on the bench, then use **ESPHome OTA** exclusively once installed.  
> 3. Keep all factory door interlocks, thermistor wiring, and triac/relay stages unmodified.

---

## Table of Contents

1. [Overview & System Architecture](#1-overview--system-architecture)
2. [Use Cases](#2-use-cases)
3. [Tested Appliance Model, Part Numbers & BOM](#3-tested-appliance-model-part-numbers--bom)
4. [Schematic & Step-by-Step Wiring Walkthrough](#4-schematic--step-by-step-wiring-walkthrough)
5. [Reverse Engineering Overview & Methodology](#5-reverse-engineering-overview--methodology)
6. [ESPHome Firmware Architecture](#6-esphome-firmware-architecture)
7. [Home Assistant Integration & Custom Fascia Card](#7-home-assistant-integration--custom-fascia-card)
8. [What We Achieved & What Works Today](#8-what-we-achieved--what-works-today)
9. [What Is Still Open](#9-what-is-still-open)
10. [Known Limitations](#10-known-limitations)
11. [Quick Start, Tools & Validation](#11-quick-start-tools--validation)
12. [Repository Structure](#12-repository-structure)

---

## 1. Overview & System Architecture

Whirlpool/Indesit **WINDY** platform washers run a two-board split architecture:
- The **UI Display Board** (I²C Master, ColdFire `MCF51AG96`) scans the rotary dial, capacitive/tactile buttons, 7-segment display, and passive piezo buzzer.
- The **Main ACU Board** (I²C Slave @ `0x48`, Renesas `RX130` + motor DSP) runs water valves, drain pump, heater, door lock, NTC thermistor, pressure sensor, and 3-phase inverter motor.

Instead of replacing the OEM brain or cutting into AC loads, the ESP32 sits alongside the OEM boards as a **listen-only I²C observer + open-drain button / High-Z buzzer tap**:

```mermaid
flowchart LR
    ACU["Main ACU Board (RX130, Slave 0x48)"] <-->|"~47 kHz I2C Bus (SCL / SDA) + Always-On +12.7V (C46 '+')"| UI["UI Display Board (MCF51AG96, Master)"]
    UI -.->|"2.2k + 15pF Passive Tap (GPIO34 / GPIO35, Input-Only)"| ESP["ESP32 Smart Module (DOIT DevKit V1 + Mini560 5V)"]
    ACU -->|"C46 '+' -> 10R + LC -> 5V Buck (VIN)"| ESP
    ESP -->|"Open-Drain + 150R / 2N3904 + 1N4148 Button Taps"| UI
    ESP <-->|"150R High-Z Sense / LEDC PWM Melody (GPIO13)"| UI
    ESP <-->|"Wi-Fi / Native API / OTA"| HA["Home Assistant + Custom Fascia Card"]
```

---

## 2. Use Cases

- **Full Live Cycle Telemetry:** Remaining time (`H:MM`), actual runtime (`HH:MM:SS`), cycle progress (`0–100%` tracking 64-bit `STEP_MASK`), current washing phase, sump water temperature (`°C`), active `6th Sense` time jumps, timer-hold / unbalance sensing, FreshCare+ tumbling, door closed/locked state, and physical button activity.
- **Actionable Alerts:** Instant notifications for **Wash Complete (`End`)**, **Door Unlocked**, recoverable **`h2o` (No Water)** warnings, and live ACU fault codes (`Fxx` / `F05` filter clogged).
- **Remote Panel Control & Scheduled Starts:** Toggle Power, `3 s` Cancel Cycle, `Start / Pause`, `Temperature`, `Spin Speed`, `Intensive Rinse`, `Clean+`, `3 s` Child Key Lock, `FreshCare+`, `Start Delay`, and closed-loop **`Cancel Start Delay`** (`cancel_start_delay_script` automatically sweeps Idle Start Delay to `Off` or steps Active/Paused Start Delay down to `0`).
- **Home Assistant Lovelace Fascia Card:** Custom zero-dependency ES module (`whirlpool-washer-panel-card.js` `v1.1.6`) replicating the Whirlpool `FFB 8248 BV IL` 14-program dial, black-glass 7-segment display, safety confirmations, and live telemetry.
- **Custom Piezo Buzzer Melodies:** Hardware PWM (`LEDC`) on `GPIO13` plays 6 selectable Eminem riffs (*The Real Slim Shady* and *Stan*, balance-tuned for the ~4 kHz SMD piezo behind plastic) directly from the washer's front panel — while returning to pure High-Z whenever idle.
- **Passive Protocol Anomaly Recorder:** Automatically latches never-before-seen bus bits/bytes/opcodes into `Protocol Anomaly Latch` so rare events (`Fxx` faults, `S[1]` edge bits) are captured in real household washes without log spam.

---

## 3. Tested Appliance Model, Part Numbers & BOM

### 3.1 Host Appliance & OEM Electronics

| Component | Model / Platform | Part Numbers | Observed Firmware | Bus Role |
|---|---|---|---|---|
| **Washing Machine** | **Whirlpool `FFB 8248 BV IL`** (8 kg Inverter, `FreshCare+`) | `Ind.C. 7599 9158 7112`<br>`Prod.N. 859991587110` (`12NC 859991587112`) | — | Host WINDY appliance ([Quick Guide (EN)](./docs/reference/whirlpool-ffb-8248-bv-il-quick-guide-en.pdf) · [Product Fiche](./docs/reference/whirlpool-ffb-8248-bv-il-product-fiche-en.pdf)) |
| **UI Display Board** | `FRESHCARE.BDGT.AG96` (`MCF51AG96` ColdFire V1 MCU) | `Code 21027490501` / `W11022536`<br>`Bitron Code 30414496` | `FW1: 04.00.15` | I²C Master (initiates every frame & scans buttons/dial/display) |
| **Main ACU Board** | `HeT` Inverter ACU (`Renesas RX130` + motor DSP) | `IND VAR.SUP. 21501415401`<br>`WHR Var.Sup. W11513130B`<br>PCB `HT-PCB-249-A16006A-PC-V04` | `FW1: 8.3.13` (motor DSP)<br>`FW2: 35.01.10` (main MCU) | I²C Slave `0x48` (reports `FW2` in `Cmd 0x49`) |

> [!NOTE]
> **Platform Compatibility:** The WINDY I²C wire protocol is shared across Whirlpool / Indesit / Hotpoint `MCF51AG96` + `RX130` machines (verified directly against sister-model dumps `BWSA 61051` `33.00.20`/`33.01.00`, `XWDE 861480X` `03.10.13`, and `21026218901 Extreme Big DGT Rapid` `03.10.14`). Exact button-to-pin tap locations vary by UI PCB revision.

### 3.2 Smart Module Bill of Materials ([BOM CSV](./schematics/whirlpool-ffb-8248-bv-il-smart-module-bom.csv))

| Refs | Part / Value | Qty | Role |
|---|---|---:|---|
| `U2` | `DOIT ESP32 DevKit V1` (30-pin) | 1 | Main Wi-Fi MCU (`ESP-IDF` Core-1 ISR sniffer + LEDC + ESPHome) |
| `U1` | `Mini560 5V` synchronous buck converter | 1 | Steps always-on `+12.7 V–13.5 V` ACU rail down to regulated `5 V` (`VIN`) |
| `C1`, `C2` | `470 µF / 25 V`, `220 µF / 10 V` electrolytic | 1 + 1 | Input surge & `5 V` output bulk buffering (handles ESP32 Wi-Fi TX peaks) |
| `C3`, `C4` | `100 nF` ceramic | 2 | High-frequency decoupling at buck input and `5 V` output |
| `C5`, `C6` | `15 pF` ceramic | 2 | Low-pass RF/glitch shunt on `GPIO34` (`SCL`) and `GPIO35` (`SDA`) |
| `R1` | `10 Ω` resistor | 1 | Input inrush & surge limiting before `C1` / `U1` |
| `R2`, `R3` | `4.7 kΩ`, `10 kΩ` resistors | 1 + 1 | `GPIO16` base drive + pull-down for `Q1` (`Power` active-high trigger) |
| `R4`, `R5` | `2.2 kΩ` resistors | 2 | Series isolation & RC damping on passive I²C taps (`SCL` / `SDA`) |
| `R6–R13` | `150 Ω` resistors | 8 | Series current limiting on open-drain buttons (`R6–R12`) and piezo (`R13`) |
| `Q1` | `2N3904` NPN transistor | 1 | Drives `Pin 1 Power` tap without interfering with physical press sensing |
| `D1` | `1N4148` diode | 1 | Isolates `GPIO18` (`INPUT_PULLUP`) from `Pin 1` when driving/unpowered |
| `J1`, `J2` | `2-pin` power + `12-pin` control headers | 1 + 1 | Removable harnesses to ACU (`+12.7 V`) and UI (`GND`, I²C, buttons, buzzer) |
| Enclosure | Vented 2-part 3D print (`PETG`/`ABS`) | 1 | SolidWorks CAD & STLs ([base](./enclosure/stl/smart-module-enclosure-base.STL), [vented lid](./enclosure/stl/smart-module-enclosure-vented-lid.STL)) |

---

## 4. Schematic & Step-by-Step Wiring Walkthrough

### 4.1 KiCad Schematic

Full schematic files live in [`schematics/`](./schematics/whirlpool-ffb-8248-bv-il-smart-module.pdf) ([`.kicad_sch`](./schematics/whirlpool-ffb-8248-bv-il-smart-module.kicad_sch)).

![Whirlpool FFB 8248 BV IL Smart UI Controller Schematic](./schematics/whirlpool-ffb-8248-bv-il-smart-module.jpg)

### 4.2 Annotated PCB Tap Map & ESP32 Pinout

![Annotated UI PCB tap map (1–11 buttons/buzzer/I2C, G GND, legacy V)](./photos/readme/04-ui-board-tap-map.jpg)

Yellow callouts **`1–8`** mark button taps, **`9`** marks the piezo buzzer (`PTF4`), **`10–11`** mark passive I²C (`SCL`/`SDA`), and white **`G`** marks shared `GND` (`CN1 Pin 3`). **Ignore the yellow `V` on `CN1`:** always-on `+12.7 V–13.5 V` comes from Main ACU **`C46 '+'`** in [Step 4](#step-4--tap-always-on-127-v-c46--on-the-main-acu-board) instead.

| Photo Marker | Function | Board Tap Point | Smart Module Connector | Series / Interface Network | ESP32 Pin | Firmware Mode |
|---:|---|---|---|---|---|---|
| **`1`** | Power (`ON/OFF`, `3 s` Cancel) | UI `SW` (`Power` node) | `J2 Pin 11` (`11_PIN1_PWR`) | `D1` (`1N4148`) sense + `Q1` (`2N3904`, `R2 4.7k` / `R3 10k`) drive | `GPIO18` (sense) / `GPIO16` (drive) | `INPUT_PULLUP` / `OUTPUT` |
| **`2`** | `Start / Pause` | UI `SW` (`Start/Pause`) | `J2 Pin 4` (`4_SW_START_PAUSE`) | `R6` (`150 Ω`) | `GPIO32` | Open-drain I/O (`INPUT` idle) |
| **`3`** | `Temperature` | UI `SW` (`Left 1`) | `J2 Pin 7` (`7_SW_TEMP_LEFT1`) | `R9` (`150 Ω`) | `GPIO26` | Open-drain I/O (`INPUT` idle) |
| **`4`** | `Spin Speed` | UI `SW` (`Left 2`) | `J2 Pin 8` (`8_SW_SPIN_LEFT2`) | `R10` (`150 Ω`) | `GPIO27` | Open-drain I/O (`INPUT` idle) |
| **`5`** | `Intensive Rinse` | UI `SW` (`Left 3`) | `J2 Pin 9` (`9_SW_RINSE_LEFT3`) | `R11` (`150 Ω`) | `GPIO14` | Open-drain I/O (`INPUT` idle) |
| **`6`** | `FreshCare+` | UI `SW` (`Right 1`) | `J2 Pin 5` (`5_SW_FRESHCARE`) | `R7` (`150 Ω`) | `GPIO33` | Open-drain I/O (`INPUT` idle) |
| **`7`** | `Start Delay` | UI `SW` (`Right 2`) | `J2 Pin 1` (`1_SW_START_DELAY`) | `R12` (`150 Ω`) | `GPIO23` | Open-drain I/O (`INPUT` idle) |
| **`8`** | `Clean+` / `Key Lock (3s)` | UI `SW` (`Right 3`) | `J2 Pin 6` (`6_SW_CLEAN_LOCK`) | `R8` (`150 Ω`) | `GPIO25` | Open-drain I/O (`INPUT` idle) |
| **`9`** | Piezo Buzzer (`PTF4` trace) | UI `MCF51AG96` buzzer trace | `J2 Pin 10` (`10_PIEZO_BUZZER_DRV`) | `R13` (`150 Ω`) | `GPIO13` | Pure High-Z `INPUT` idle / `LEDC` PWM |
| **`10`** | `I²C SCL` (`~47 kHz`) | UI `PTC0` resistor pad | `J2 Pin 2` (`2_UI_SCL_PAD`) | `R4` (`2.2 kΩ`) + `C5` (`15 pF` to `GND`) | `GPIO34` | Hardware input-only passive sniffer |
| **`11`** | `I²C SDA` (`0x48` R/W) | UI `PTC1` resistor pad | `J2 Pin 3` (`3_UI_SDA_PAD`) | `R5` (`2.2 kΩ`) + `C6` (`15 pF` to `GND`) | `GPIO35` | Hardware input-only passive sniffer |
| **`G`** | Shared `GND` | UI edge connector `CN1 Pin 3` | `J1 Pin 2` (`2_GND_CN1_PIN3`) | Common low-voltage reference | `GND` | Shared ground |
| **`V`** | Always-On `+12.7 V–13.5 V` | **Main ACU `C46 '+'`** *(back PCB)* | `J1 Pin 1` (`1_+12V_MAIN_BOARD`) | `R1` (`10 Ω`) + `C1`/`C4` → `U1` (`Mini560 5V`) → `C2`/`C3` | `VIN` | Continuous `5 V` rail |

> [!IMPORTANT]
> **Why `V` (+12.7 V) comes from Main ACU `C46 '+'` instead of the UI `CN1` `V` pad:**  
> Early bench probing marked `V` on the UI `CN1` connector, but that feed cannot sustain ESP32 Wi-Fi TX current spikes cleanly (and/or drops when the UI sleeps). Tapping **`C46 '+'`** on the back of the **Main ACU board** gives a continuous `+12.7 V–13.5 V` DC supply right across AC mains standby, keeping the ESP32 online 24/7 so you can wake and power on the washer remotely.

---

### 4.3 Illustrated Hardware Build Steps

#### Step 1 — Assemble the ESP32 Smart Module Perfboard
Build the `Mini560 5V` buck stage, `R1–R13`, `Q1`, `D1`, `C1–C6`, and `J1`/`J2` headers around the `DOIT ESP32 DevKit V1` (`firmware` flashed over USB **on the bench before connecting to the washer**).

![Completed ESP32 smart module perfboard](./photos/readme/02-esp32-module-perfboard.jpg)

#### Step 2 — Identify UI Board Tap Points (`FRESHCARE.BDGT.AG96`)
Remove the front plastic fascia to expose the UI PCB (`MCF51AG96` bottom-left of the rotary encoder, SMD passive piezo buzzer bottom-left, `PTC0`/`PTC1` I²C series pads, `CN1 Pin 3` GND, and the 8 tactile/capacitive switch nodes) — see [Section 4.2](#42-annotated-pcb-tap-map--esp32-pinout) for the full numbered overlay and pinout table:

![Bare Whirlpool UI PCB front](./photos/readme/03-ui-board-bare.jpg)

#### Step 3 — Solder UI Harness & Route into the 3D-Printed Enclosure
Print [`smart-module-enclosure-base.STL`](./enclosure/stl/smart-module-enclosure-base.STL) and [`smart-module-enclosure-vented-lid.STL`](./enclosure/stl/smart-module-enclosure-vented-lid.STL) in `PETG` or `ABS` (recommended over PLA for warmth near the top rail; SolidWorks `.SLDPRT`/`.SLDASM` sources live in [`enclosure/`](./enclosure/)). Use thin Kynar/silicone wire (`30–28 AWG`) with Kapton tape strain relief on every soldered pad/test via, bundle into `J2`, and seat the perfboard inside the vented enclosure:

![UI PCB with Kapton-relieved tap wires](./photos/readme/05-ui-board-soldered-wires.jpg)

![UI harness routed into orange vented 3D-printed enclosure](./photos/readme/06-ui-harness-enclosure.jpg)

#### Step 4 — Tap Always-On `+12.7 V` (`C46 '+'`) on the Main ACU Board
Unplug the machine, remove the lower-rear ACU housing (`HeT` Inverter ACU `HT-PCB-249-A16006A-PC-V04`), locate `V` (`C46 '+'`) on the back of the PCB, solder the `+12 V` lead to `J1 Pin 1`, and insulate thoroughly with Kapton tape.

| Main ACU Front | Main ACU Back |
|---|---|
| ![Main ACU front](./photos/readme/07-acu-board-front.jpg) | ![Main ACU back](./photos/readme/08-acu-board-back.jpg) |

| Annotated `C46 '+'` (`V`) Tap Point | Soldered & Kapton-Insulated `+12 V` Lead |
|---|---|
| ![Annotated ACU C46 +12.7V tap map](./photos/readme/09-acu-board-12v-tap-map.jpg) | ![ACU back with soldered C46 tap wire](./photos/readme/10-acu-board-12v-soldered.jpg) |

#### Step 5 — Mount Inside the Front Upper Chassis Rail
Zip-tie the vented enclosure neatly to the front upper sheet-metal rail right behind the fascia — completely clear of the concrete counterweight and suspended drum, and preserving all door-lock wiring.

![Smart module enclosure zip-tied to upper front chassis rail](./photos/readme/11-chassis-mounted-enclosure.jpg)

---

## 5. Reverse Engineering Overview & Methodology

No OEM protocol documentation exists publicly for the **Whirlpool / Indesit WINDY** `0x48` I²C bus. We reverse-engineered the wire protocol from scratch and documented the verified register map in [**Protocol Specification (`docs/whirlpool-windy-i2c-protocol.md`)**](./docs/whirlpool-windy-i2c-protocol.md).

### 5.1 Passive I²C Capture Architecture
We use a **START-triggered Core-1 IRAM Level-3 burst-polling ISR** with a continuous **`2.00 µs` (`480`-cycle) `SCL` glitch filter** (`GPIO34`/`GPIO35`, `2048`-entry atomic ring buffer) rather than per-edge GPIO interrupts. Because FreeRTOS critical sections introduce `8–20+ µs` interrupt masking, ESP32 `[GPIO-3.14]` edge-latch behavior can drop simultaneous bank edges, and `~23–32%` of falling `SCL` transitions show brief (`0.34–1.50 µs`) ringing, arming only on `START` and tight-polling `GPIO_IN1_REG` across the `~6–9 ms` transaction captures the `~47 kHz` bus with `100%` CRC-OK (`0` bad CRCs, `0` overflows even across `87-minute` `1700 W` heating and high-speed spin cycles).

### 5.2 Wire-Level I²C Frame Envelope & Checksums ([Protocol Spec §2](./docs/whirlpool-windy-i2c-protocol.md#2-wire-level-i²c-transaction-formats--frame-envelopes))
Every transfer on the `~47 kHz` bus is initiated by the UI board (`Master`) addressing the ACU (`Slave @ 0x48`: `0x90` write / `0x91` read). ACU read replies always begin with an application ACK byte `0x5A`:

```text
Write-Then-Read (0x60 / 0x62 / 0x3F):
  [S] 0x48(W)+ A5 EE NODE CMD LEN PAYLOAD CRC_HI CRC_LO [Sr] 0x48(R)+ 5A A5 EE NODE CMD LEN REPLY CRC_HI CRC_LO ! [P]

Write-With-ACK (0x61 / 0x20 / 0x5F):
  [S] 0x48(W)+ A5 EE 01 CMD LEN PAYLOAD CRC_HI CRC_LO [Sr] 0x48(R)+ 5A ! [P]
```

| Byte Offset | Field | Format / Value | Description |
|---:|---|---|---|
| `0..1` | `SYNC[1:0]` | `0xA5 0xEE` | Fixed frame header (follows `0x5A` ACK byte on reads) |
| `2` | `NODE` | `0x00` / `0x01` | `0x00` = boot `SUM8` channel (`Cmd 0x49`); `0x01` = active `CRC-16` channel |
| `3` | `CMD` | `uint8` | Opcode (`0x49`, `0x60`, `0x61`, `0x62`, `0x3F`, `0x20`, `0x5F`) |
| `4` | `LEN` | `uint8` | Payload length in bytes (`0..N-1`) |
| `5..5+L-1` | `PAYLOAD` | `LEN` bytes | Command parameters or response register block |
| Tail | `CRC-16` / `SUM8` | `uint16 BE` / `uint8` | `CRC-16/CCITT-FALSE` (`poly=0x1021, init=0xFFFF`) for `Node 0x01`; `sum & 0xFF` for `Node 0x00` |

### 5.3 How the UI Talks to the ACU ([Protocol Spec §5.1](./docs/whirlpool-windy-i2c-protocol.md#51-how-the-ui-talks-to-the-acu-and-vice-versa))
The **UI board** owns the remaining-time display (`max(1, nominal - elapsed)`) and `~60.76 s` elapsed-minute tick, while the **ACU** executes actuators, sub-phase transitions (`S[3]`), completed-step bitmasks (`STEP_MASK`), and live Start Delay countdowns (`S[4..5]`):

```mermaid
sequenceDiagram
    participant UI as UI Board (I2C Master / Display)
    participant ACU as ACU Main Board (I2C Slave 0x48)

    Note over UI,ACU: 1. Power-On Handshake & Setup
    UI->>ACU: Cmd 0x49 (Node 0x00, sum8): Identify (2x)
    UI->>ACU: Cmd 0x3F: Read SF/CRC pointers (0x6012, 0x93D0, 0x2F1A, 0x2F94)
    UI->>ACU: Cmd 0x61 (W): Program, Temp, Spin, Options (B[10]=0x02)
    UI->>ACU: Cmd 0x20 (W): Reset elapsed RAM 0x2F9E = 0
    UI->>ACU: Cmd 0x61 (W): Start trigger (B[7]=0x02)
    ACU-->>UI: Cmd 0x60 (R): Door Locked (S[1] bit 4=1), S[2]=prog, S[3]=0x00

    Note over UI,ACU: 2. Regular Polling & Elapsed-Minute Countdown
    loop Every ~0.64 s poll / ~60.76 s UI tick
        ACU-->>UI: Cmd 0x60 / 0x62 (R): Flags S[0..6], sump NTC, echoed B[0..10]
        UI->>ACU: Cmd 0x20 (W): 9E 2F 00 [elapsed] (suppressed if S[1] bits 7 or 5 set)
    end

    Note over UI,ACU: 3. Adaptive Time Jump (on S[3] phase change)
    ACU-->>UI: Cmd 0x60 (R): S[3] advances to new phase
    UI->>ACU: Cmd 0x3F (W): Read progress block 0x2F94..9F (STEP_MASK)
    UI->>ACU: +3..44 ms -> Cmd 0x20 (W): Write adjusted elapsed minute

    Note over UI,ACU: 4. Completion, Door Unlock & Unlock-Gated Sleep
    ACU-->>UI: Cmd 0x60 (R): S[2]=0x1F (End) -> door unlocks (S[1] bit 4=0)
    UI->>ACU: Cmd 0x61 (W): Power Off (B[7]=0x03, B[10]=0x01)
    Note over UI,ACU: ~30.8 s unlock-gated cooldown
    UI->>ACU: Cmd 0x5F (W): 01 06 (final bus sleep)
```

### 5.4 Protocol Scope & Fault Catalog
Registers, checksums (`ch=0x00 SUM8` vs. `ch=0x01 CRC-16/CCITT-FALSE`), and state transitions were verified using hardware bus captures paired with panel observation across complete dry/wet cycles (`50,000+` frames) and cross-checked against sister-model WINDY firmware images (`BWSA 61051` `RX130`, `XWDE 861480X` `MCF51AG96`, and `21026218901`). The specification also documents the **official Arcadia & WINDY Fault Reference (`F01–F31` + `S[5]` sub-codes)** ([§4.7](./docs/whirlpool-windy-i2c-protocol.md#47-official-arcadia--windy-fault-reference)), **Nominal Program Durations (`14/14` programs)** ([§5.2](./docs/whirlpool-windy-i2c-protocol.md#52-nominal-program-durations-reference-ffb-8248-bv-il)), `Start Delay` (`35` steps `0:30–24h`), `Demo Mode` (`S[2]=0x1D`), `h2o` (`S[1] bit 2`), and **Service Autotest** (`S[2]=0x1C`, `0x3194` fault recall).

### 5.5 Decoded I²C Command Map (Slave Address `0x48`)

| Node | Cmd | Req / Rsp `LEN` | Checksum | Role |
|---|---|---|---|---|
| `0x00` | `0x49` | `0x01` / `0x28` (`40 B`) | `SUM8` | Boot handshake (`2×`): ACU `FW2` (`+03..+05`), Setting File base (`0x6000`), Lookup Table (`0x2ECA`), Fault History (`0x3194`), Active Fault (`0x27F0`) |
| `0x01` | `0x60` | `0x01` / `0x07` (`7 B`) | `CRC-16` | Polled every `~0.64 s`: status flags (`S[0..1]`), active mode/program (`S[2]`), sub-phase (`S[3]`), Start Delay min (`S[4..5]`), sump NTC °C (`S[6]`) |
| `0x01` | `0x61` / `0x62` | `0x0B` (`11 B`) | `CRC-16` | UI config write (`0x61`) & ACU loopback (`0x62`): Temp (`B[0]`), Spin (`B[1]`), Rinse (`B[2]`), Clean+ (`B[3]`), FreshCare+ (`B[4]`), Start Delay (`B[5]`), `ACU_SLOT` (`B[6]`, nominal `B[9]+1` or option-remapped `0x13..0x16`/`0x18..0x1A`), Action (`B[7]`), Key Lock (`B[8]`), Dial (`B[9]`), Power (`B[10]`) |
| `0x01` | `0x3F` | `0x04` / `1..12 B` | `CRC-16` | Logical RAM/Flash read: boot Setting File CRC (`0x93D0`), `12 B` progress block (`0x2F94` / `STEP_MASK`), Autotest fault recall (`0x3194`, `0x27F0`) |
| `0x01` | `0x20` | `0x04` (`4 B`) | `CRC-16` | UI writes elapsed minutes to `0x2F9E` (`~60.76 s` cadence + adaptive `6th Sense` jumps) |
| `0x01` | `0x5F` | `0x02` (`2 B`) | `CRC-16` | `01 04` Autotest service signal; `01 06` unlock-gated cold sleep (`~30.8 s` post-unlock); `01 07` warm wake |

---

## 6. ESPHome Firmware Architecture

[`firmware/washer-smart-module.yaml`](./firmware/washer-smart-module.yaml) is a self-contained **ESP-IDF** (`ESP32`) configuration designed for reliability and zero bus contention:

- **Dedicated Core-1 I²C Sniffer (`on_boot` ISR + `10 ms` Ring Drain):** Captures `0x49`, `0x60`, `0x61`, `0x62`, `0x3F`, `0x20`, and `0x5F` frames with per-segment `0..8`-bit delayed-`START` recovery and dynamic `Cmd 0x49` pointer tracking (`acu_lookup_table_addr`, `acu_fault_history_addr`, `acu_active_fault_addr`).
- **Built-in ESPHome Web UI (`web_server` v3) & Tuned Wi-Fi:** Exposes ESPHome's built-in local `web_server` dashboard at `http://<washer-ip>` (grouped into `Cycle Status`, `Selected Options`, `Controls`, `Faults & Alerts`, `Physical Buttons (GPIO)`, and `Diagnostics & I2C`) with Wi-Fi tuned (`output_power: 14dB`, `power_save_mode: none`) for reliable operation inside the sheet-metal chassis.
- **Bidirectional Physical Button & Buzzer GPIO Sensing:** Exposes live binary sensors (`Power Button Physical` through `Start Delay Button Physical` + `Piezo Buzzer Active`) alongside `button_busy` interlocks and change-deduplicated template telemetry, letting HA automations trigger on physical panel presses.
- **Closed-Loop `Cancel Start Delay` (`cancel_start_delay_script`):** Safely steps `Start Delay` back to `Off` via live I²C feedback (`B[5]` / `S[2]` / `S[4..5]`), supporting both **Option 2 (Idle forward wrap keeping Temp/Spin/options)** and **Option 3 (Active/Paused downward step)** with Key Lock and stall guards.
- **Arcadia/WINDY Fault Decoding & `Protocol Anomaly Latch`:** Decodes live `Fault Code` (`Fxx` + `S[5]` sub-codes) and `Last Stored Fault` (`0x3194`), while latching the first unexpected bus state (`S[0]`, `S[1] & 0x43`, unseen `S[2]`, non-Autotest fault reads, unknown `0x3F`/`0x5F`/opcodes) until cleared via `Reset I2C Diagnostics`.
- **Non-Blocking 6-Melody Piezo Player (`play_melody_script` + `Buzzer Melody` select):** Shared `MelodyNote` player driving `LEDC` PWM on `GPIO13` across 6 pre-tuned Eminem arrangements (*The Real Slim Shady* Short/Long C minor & Long A minor; *Stan* Short/Long G minor & Long E minor), waiting if an OEM beep is active and restoring pure High-Z `GPIO_MODE_INPUT` (pulls disabled) between notes and on exit. [`melodies/`](./melodies/scores/) holds **13 arranged scores across 5 songs** (plus acoustic piezo-modeled WAVs and C++17 headers), compiled via [`tools/piezo_melody.py`](./tools/piezo_melody.py).
- **Tamper-Evident Build Identity:** `Firmware Identity` sensor embeds source YAML SHA-256 and ESP-IDF app SHA-256 via [`tools/firmware_identity.py`](./tools/firmware_identity.py).

---

## 7. Home Assistant Integration & Custom Fascia Card

All dashboard assets live under [`homeassistant/`](./homeassistant/README.md):

- **Custom Lovelace Card (`whirlpool-washer-panel-card.js` `v1.1.6`):** Zero-build ES module + Shadow DOM + inline SVG faithfully mirroring the Whirlpool `FFB 8248 BV IL` rotary dial, glowing 7-segment glass, status LEDs, 2-step confirmation banners (for `3 s` Cancel Cycle, `Cancel Start Delay`, `3 s` Child Lock, Demo holds, and ESP32 Restart), live progress/runtime/sump temp telemetry chips, and the **`Buzzer Melody`** dropdown + `Play / Stop` bar.
- **Offline Browser Preview & Simulator ([`homeassistant/preview.html`](./homeassistant/preview.html)):** Interactive HTML simulator with 1-click presets for every verified washer state (`Off`, `Idle`, `Entrapment`, `Main Wash`, `FreshCare+`, `Start Delay`, `Demo Mode`, `h2o`, `Autotest 18:88 / F20 / At`, `Fault F05/F06`), light/dark HA themes, and responsive widths (`375px–820px`).
- **Automations:** Ready-to-use dashboard snippets ([`dashboard-example.yaml`](./homeassistant/dashboard-example.yaml)), Scheduled-Start Delay-Clear guard ([`homeassistant/README.md`](./homeassistant/README.md#scheduled-start-safety-automation-home-assistant)), and persistent snapshot alert automation for `Protocol Anomaly Latch` ([`anomaly-automation-example.yaml`](./homeassistant/anomaly-automation-example.yaml)).

![Home Assistant Whirlpool FFB 8248 BV IL Fascia Card](./photos/readme/12-home-assistant-card.png)

### Live Compact-Mode Walkthroughs (Home Assistant Dark)

In narrower dashboard columns (`< 640 px` or `show_dial: never`), the card compacts the rotary dial into a header bar while keeping full touch controls, live telemetry chips, and melody playback:

#### 1. Full Wash Lifecycle (`Door Open` → `Main Wash` → `FreshCare+` → `End`)
Starts a `Mixed 40°C` wash after the door closes, tracks `Entrapment / Startup`, `Washing / Main Wash` heating (`20°C → 40°C`), `Rinsing`, `Spinning / Drain`, and `FreshCare+ Tumbling`, then unlocks on `Complete (End)`.

![Home Assistant compact dark card showing a full wash lifecycle from door open through FreshCare+ and End](./photos/readme/13-ha-wash-lifecycle.gif)

#### 2. Everyday Remote Control, Mid-Wash Pause & Child Key Lock
Adjusts `Synthetics` options (`Clean+ Light`, `Intensive Rinse +1` dropping duration `3:07 → 1:10`, `FreshCare+ ON`, `Spin 800`), pauses mid-wash to unlock and open the door, resumes, and engages `3 s` Key Lock via the safety confirmation bar.

![Home Assistant compact dark card showing option tuning, mid-wash pause and door open, and 3-second Key Lock](./photos/readme/14-ha-remote-control.gif)

#### 3. Smart Alerts (`h2o` / `F05`), Service Autotest (`18:88` / `F20`) & Piezo Buzzer
Shows blinking `h2o` (no water) and `F05` (water filter clogged) alerts, steps through `Autotest` (`18:88` lamp test → stored `F20`), and switches `Buzzer Melody` to `Stan (Long, G minor)` before pressing `Play / Stop`.

![Home Assistant compact dark card showing h2o, F05 fault, Autotest 18:88 and F20, and custom Buzzer Melody playback](./photos/readme/15-ha-alerts-and-buzzer.gif)

---

## 8. What We Achieved & What Works Today

| Capability | Status | Verification Evidence |
|---|---|---|
| **Passive I²C Sniffing (`~47 kHz`)** | **Verified & Stable** | `100%` CRC-OK (`50,000+` frames, `0` overflows, `0` bad CRCs across full `87 min` hot/spin cycle) |
| **Programs (`14/14`) & Options (`B[0..4]`)** | **Verified Live** | Temp (`Cold..90°C`), Spin (`0..1200`), Rinse (`+1..+3`), Clean+ (`Fast..Intensive`), FreshCare+ |
| **Live Cycle State, `S[3]` Phases & Progress %** | **Verified Live** | Boot, Idle, Entrapment, Heating/Main Wash, Rinse, Spin, Coast Down, FreshCare+, `End`, Standby (`Cmd 0x5F`) |
| **Live Sump Temperature (`°C`) & `6th Sense` Jumps** | **Verified Live** | Real-time `S[6]` NTC (`23→40+ °C`) + bidirectional `Cmd 0x3F` / `Cmd 0x20` remaining-time adaptation |
| **Timer-Hold / Unbalance Rebalancing** | **Verified Live** | `S[1] bit 7` (`0x80`) tracked live (`4 min 55 s` rebalance hold + `Cmd 0x20` freeze) |
| **Start Delay (`35/35` steps) + Closed-Loop Cancel** | **Verified Live + Automated** | All `0:30–24h` `B[5]` steps, `S[4..5]` countdown, Option 2/3 closed-loop sweep & C++17 tests |
| **Child Key Lock (`B[8]`), Door Closed/Locked (`S[1]` bits `3/4`)** | **Verified Live** | Verified including `~12.1 s` post-abort cooldown & unlock-gated `Cmd 0x5F 01 06` sleep |
| **No Water (`h2o`), Demo Mode & Autotest (`F20`)** | **Verified Live** | `S[1] bit 2` `h2o`, `S[2]=0x1D` Demo (`dOn`), `S[2]=0x1C` Autotest + `0x3194` Last Fault recall |
| **Remote Button Control, Physical Sensors & ESPHome Web UI** | **Verified Live** | All 8 buttons wired with `button_busy`, live GPIO press binary sensors, built-in `web_server` v3 & 2-step HA confirms |
| **6-Melody Piezo Player + HA Card Selector** | **Verified Live** | Single shared `LEDC` player on `GPIO13` (High-Z idle restore), unit/HA card parity tests & live washer OTA verification |

---

## 9. What Is Still Open

- **Unseen Mid-Cycle Live Faults (*Unverified live on `FFB 8248 BV IL`*):**
  - Live `S[0] bit 6` (`0x40`) + `0x27F0` active fault codes (`F01–F19`, `F05` Water Filter Clogged) are wired into `Fault Code`, `Protocol Anomaly Latch`, and `Unverified Alert Flag`, awaiting first natural live occurrence.
  - **`S[1] bit 1` (`0x02`, Door Open / Lock Warning):** Open-door idle `Start-Pause` presses chirp locally (`~0.84 s`) with `S[1] = 0x00` and emit no `Cmd 0x61`; bit `0x02` is gated behind a closed-door `Start` actuator failure and remains uncaptured live on `FFB 8248 BV IL`.
  - **`S[1] bit 0` (`0x01`, Reduced Spin)** and **`S[1] bit 6` (`0x40`, Safety Recovery):** Never observed non-zero live yet (`Unverified Alert Flag` watches bitmask `0x43`).
- **Remaining Sub-Phase Details:** Pre-start duration tables and `B[6]` `ACU_SLOT` mappings (nominal plus `White Clean+` `0x13..0x15`, `ECO <= 40°C` `0x16`, and `Synthetics Clean+` `0x18..0x1A`) are verified across all **`14/14` programs**; remaining items are `S[3]` sub-phase ladders beyond `Mixed`, `Spin & Drain`, `Rinse & Spin`, `Autotest`, and `Demo`.
- **Optional Next Features:** Automatic event-triggered jingles (e.g., Wash Complete / Door Unlock), and `LookupTable[53]` (`6th Sense` load-sensing struct) live decode once observed on `Cmd 0x3F`.

---

## 10. Known Limitations

- **Physical Rotary Dial Is Read-Only:** Turning between the 14 wash programs requires rotating the physical selector knob on the machine (all option buttons, Power, Start/Pause, Delay, and Lock work remotely).
- **OEM Beeps Are Shared on `PTF4`:** Because wire `9` taps the `MCF51AG96` buzzer trace directly before its onboard base resistor, OEM button/end beeps still play (the ESP32 melody player waits for `piezo_buzzer` to go quiet before playing).
- **Passive Bus Listening Only:** By design, the ESP32 never transmits on the `0x48` I²C bus — controls actuate via panel switch lines while telemetry is sniffed passively, preserving OEM timing and fail-safes.

---

## 11. Quick Start, Tools & Validation

### 11.1 Included Companion Tools (`tools/`)

| Tool | Purpose |
|---|---|
| [`tools/firmware_identity.py`](./tools/firmware_identity.py) | Stamps source YAML SHA-256 into OTA build manifests (`prepare`) and verifies flashed source/app SHA-256 over HTTP (`verify`) |
| [`tools/piezo_melody.py`](./tools/piezo_melody.py) | Compiles `.melody` DSL, `.json`, `.rtttl`, and `.mid` (MIDI) files (`build`, `rtttl`, `inspect-yaml`, `inspect-midi`, `bundle`) into C++17 `kMelodyCatalog[]` tables, lints ~4 kHz piezo notes, and renders piezo-modeled `.wav` previews |
| [`tools/test_firmware_identity.py`](./tools/test_firmware_identity.py) | Tests YAML SHA-256 stamping and HTTP OTA verification helpers |
| [`tools/test_piezo_melody.py`](./tools/test_piezo_melody.py) | Tests melody parser, MIDI/RTTTL conversion, piezo linter, C++17 codegen, and WAV export |
| [`tools/test_ha_panel_parity.py`](./tools/test_ha_panel_parity.py) | Validates Home Assistant card (`whirlpool-washer-panel-card.js`) & `preview.html` parity with firmware entities and options |
| [`tools/test_schematic_parity.py`](./tools/test_schematic_parity.py) | Checks firmware GPIO extraction, KiCad BOM CSV, and `kicad-cli` schematic netlist/ERC parity *(requires `kicad-cli` + synced symbol libraries)* |

### 11.2 Build, Flash & Test Steps

1. **Create secrets (never commit `secrets.yaml`):**
   Copy [`firmware/secrets.example.yaml`](./firmware/secrets.example.yaml) to `firmware/secrets.yaml` and fill in your Wi-Fi SSID/password, OTA password, fallback AP password, and a random 32-byte Base64 API encryption key.

2. **First-time bench flash (ESP32 DISCONNECTED from the washing machine):**
   ```powershell
   esphome run firmware/washer-smart-module.yaml
   ```

3. **Prepare stamped OTA builds (after hardware installation — NEVER plug in USB when AC-connected):**
   ```powershell
   python tools/firmware_identity.py prepare
   ```
   Paste the generated `tmp/firmware-builds/<timestamp>-<hash>/washing-machine.yaml` into ESPHome Dashboard to compile and upload over **OTA**, then confirm source/app identity:
   ```powershell
   python tools/firmware_identity.py verify --device http://<washer-ip> --yaml tmp/firmware-builds/<timestamp>-<hash>/washing-machine.yaml
   ```

4. **Install Home Assistant Card:**
   Copy [`homeassistant/whirlpool-washer-panel-card.js`](./homeassistant/whirlpool-washer-panel-card.js) to `/config/www/whirlpool-washer-panel-card.js` and add Lovelace Resource `/local/whirlpool-washer-panel-card.js?v=1.1.6` (`JavaScript Module`). See [`homeassistant/dashboard-example.yaml`](./homeassistant/dashboard-example.yaml).

5. **Run Local Validation & Tests (PowerShell):**
   ```powershell
   esphome config firmware/washer-smart-module.yaml; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
   python -m unittest discover -s tools -p "test_firmware_identity.py"; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
   python -m unittest discover -s tools -p "test_piezo_melody.py"; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
   python -m unittest discover -s tools -p "test_ha_panel_parity.py"
   ```

---

## 12. Repository Structure

```text
.
├── docs/
│   ├── whirlpool-windy-i2c-protocol.md            # Verified wire-level WINDY I2C & fault specification
│   └── reference/                                 # Appliance Quick Guide, Product Fiche & wiring docs
├── enclosure/                                     # SolidWorks CAD (.SLDPRT/.SLDASM) + printable STL exports
│   └── stl/
├── firmware/
│   ├── washer-smart-module.yaml                   # ESPHome ESP-IDF firmware (ISR sniffer, buttons, web UI, LEDC melody player)
│   └── secrets.example.yaml                       # Credentials template
├── homeassistant/
│   ├── whirlpool-washer-panel-card.js             # Custom Lovelace card (Zero-dependency ES module + SVG fascia)
│   ├── preview.html                               # Offline browser simulator & state preset studio
│   ├── dashboard-example.yaml                     # Lovelace YAML card snippets
│   ├── anomaly-automation-example.yaml            # Passive Protocol Anomaly Latch notification automation
│   └── README.md                                  # Card install, config options & HA safety automations
├── melodies/                                      # 13 arranged .melody scores (5 songs), piezo/raw WAVs & C++17 tables
├── photos/
│   └── readme/                                    # Build walkthrough images, UI preview & live HA dashboard GIFs
├── schematics/                                    # KiCad 10 schematic, JPEG export & BOM CSV
└── tools/
    ├── firmware_identity.py                       # Stamped YAML builder & OTA SHA-256 verification
    ├── piezo_melody.py                            # DSL / RTTTL / MIDI -> LEDC C++17 & piezo-modeled WAV toolkit
    └── test_*.py                                  # Identity, melody, HA panel parity & KiCad schematic parity tests
```
