# Whirlpool / Indesit WINDY Platform I²C Protocol Specification

## 1. Overview & Physical Architecture

This document details the reverse-engineered I²C protocol used for inter-board communication between the **User Interface (UI) board** (I²C Master, NXP/Freescale `MCF51AG96` microcontroller) and the **Main Appliance Control Unit (ACU)** (I²C Slave at 7-bit address `0x48`, Renesas `RX130` microcontroller) on Whirlpool WINDY platform washing machines (e.g., 8 kg Inverter models such as `FFB 8248 BV IL`).

* **Bus Topology:** Single-master (`UI`) / single-slave (`ACU @ 0x48`) I²C bus tapped passively via an ESP32 (`GPIO34` = SCL, `GPIO35` = SDA, high-impedance inputs with `2.2 kΩ` series + `15 pF` shunt RC damping) powered from the main board's `C46 '+'` (`12.7 V–13.5 V`) DC rail through a Mini560 `5 V` buck converter.
* **Bus Timing & Physical Quirks:** Direct `GPIO_IN1_REG` waveform captures (sessions `20261121T182359Z-2318e2b2` and `21:01:01` `cap #1`/`#2`) show a `~47 kHz` I²C bus (`t_HI ≈ 10.84 µs` median, `t_LO ≈ 10.14 µs` median, ACU inter-byte **clock-stretching** up to `~1.89 ms`) with `~23–32%` of `SCL` falling edges exhibiting a `~0.16 µs` LOW dip followed by a `0.34–1.50 µs` HIGH bounce (`0` pulses in `1.5–4.0 µs`, `100%` of real clock pulses `> 4 µs`). Furthermore, per-edge GPIO ISRs on ESP32 fail for three proven reasons: (1) **Core-1 `portENTER_CRITICAL()` interrupt stalls of `8–20+ µs`** mask Level 1–3 interrupts (`XCHAL_EXCM_LEVEL = 3`), proven directly by `scl_min` tracking ISR debounce 1:1 (`12.2 µs` at `0.70 µs` debounce → `14.0 µs` at `2.50 µs`, sessions `c5e405eb` & `02e450a0`); (2) **ESP32 Silicon Errata `[GPIO-3.14]`** on the shared `GPIO_STATUS1_REG` bank (`GPIO34`/`GPIO35`); and (3) **falling-edge bounces** latching spurious `POSEDGE` triggers. To eliminate all three completely in software, the firmware uses a **`START`-triggered debounced burst-polling Core-1 IRAM Level-3 ISR**: while idle (`1,1`) only `GPIO35 (SDA)` is armed (`GPIO_INTR_LOW_LEVEL`, `GPIO34` disabled; powered-off `0,0` sleeps on `GPIO34 = HIGH_LEVEL`, `GPIO35 = DISABLE` with zero interrupts). Upon confirmed `START` (including a `100 µs` rescue for delayed `START` entries), the ISR disables both GPIO triggers and tight-polls `GPIO_IN1_REG` for the entire `~6–9 ms` transaction (`25 ms` IWDT safety cap, `3.0 ms` stuck-low power-off exit, `400 µs` idle exit) with a continuous `2.00 µs` (`480`-cycle) `SCL` glitch filter (dead-center in the empty `1.5–4.0 µs` gap) and `0.50 µs` (`120`-cycle) `SDA` debounce, pushing tokens into a `2048`-entry atomic ring buffer drained every `10 ms`, with per-segment `0..8`-bit alignment recovery (preserving non-`0x48` first tokens on delayed-`START` entries), change-only template-sensor publishing, and `I2C Sniffer Diagnostics` telemetry (`Reset I2C Diagnostics`). Verified at `100.00%` CRC OK across menu sweeps (`918/918` in `ec990d35`), a full 1200-RPM Spin & Drain cycle (`4,864/4,864` CRC OK, `0` bad, `0` overflows, `2,392/2,392` wire transactions decoded in `20261122T104425Z-507bf097`), and an 87-minute heated Mixed 40 °C + FreshCare+ wet wash (`32,291/32,291` CRC OK, `0` bad, `0` overflows, `16,102/16,102` wire transactions decoded under 1700 W heater + inverter + pump EMI in `20261122T165837Z-d97f602d`).

### Table 1-1. Tested Hardware & Firmware Reference

| Component | Model / Platform | Part Numbers | Firmware | Bus Role |
|---|---|---|---|---|
| **Appliance** | Whirlpool `FFB 8248 BV IL` (8 kg Inverter) | `Ind.C. 7599 9158 7112`<br>`Prod.N. 859991587110` (12NC `859991587112`) | — | Host washing machine (matches EU Reg `1061/2010` Quick Guide `11628164EN.pdf` — `Eco 40-60` `60°C/40°C @ 1200 RPM` & Entrapment cycle) |
| **UI Display Board** | `FRESHCARE.BDGT.AG96` (`MCF51AG96` MCU) | `Code 21027490501` / `W11022536`<br>`Bitron Code 30414496` | `FW1: 04.00.15` | I²C Master (initiates all polls & writes) |
| **Main ACU Board** | `HeT` Inverter ACU (`Renesas RX130` + motor DSP) | `IND VAR.SUP. 21501415401`<br>`WHR Var.Sup. W11513130B` | `FW1: 8.3.13` (motor DSP)<br>`FW2: 35.01.10` (main MCU) | I²C Slave `0x48` (reports `FW2` in `Cmd 0x49 +03..+05`) |

*(Unit serial numbers and order numbers are intentionally omitted.)*

---

## 2. Wire-Level I²C Transaction Formats & Frame Envelopes

Every WINDY exchange is initiated by the UI board (`Master`) addressing the ACU (`Slave`) at 7-bit I²C address **`0x48`** (`0x90` write / `0x91` read). Three transaction patterns appear on the wire:

### Figure 2-1. I²C Wire Transaction Diagrams

```text
1. Write-Then-Read Exchange (Node 0x01 — Cmd 0x60, 0x62, 0x3F):
   UI -> ACU (Request):
   +---+---------+---+---+---+---+------+-----+-----+----------------+--------+--------+
   | S | 0x48(W) | + | A5| EE| 01| CMD  | LEN |  +  |  PAYLOAD[0..N] | CRC_HI | CRC_LO | +
   +---+---------+---+---+---+---+------+-----+-----+----------------+--------+--------+
   ACU -> UI (Response):
   +----+---------+---+---+---+---+---+---+------+-----+----------------+--------+--------+---+---+
   | Sr | 0x48(R) | + | 5A| + | A5| EE| 01| CMD  | LEN |  PAYLOAD[0..M] | CRC_HI | CRC_LO | ! | P |
   +----+---------+---+---+---+---+---+---+------+-----+----------------+--------+--------+---+---+

2. Write-With-ACK Exchange (Node 0x01 — Cmd 0x61, 0x20, 0x5F):
   UI -> ACU (Command / Data Write):                                   ACU -> UI (ACK):
   +---+---------+---+---+---+---+------+-----+----------------+--------+--------+----+---------+---+---+---+---+
   | S | 0x48(W) | + | A5| EE| 01| CMD  | LEN |  PAYLOAD[0..N] | CRC_HI | CRC_LO | Sr | 0x48(R) | + | 5A| ! | P |
   +---+---------+---+---+---+---+------+-----+----------------+--------+--------+----+---------+---+---+---+---+

3. Startup Identification Exchange (Node 0x00 — Cmd 0x49, 1-Byte Additive Checksum):
   UI -> ACU (Request, 7 bytes):
   +---+---------+---+---+---+---+------+-----+------+------+
   | S | 0x48(W) | + | A5| EE| 00| 0x49 | 0x01| 0x30 | SUM8 | +
   +---+---------+---+---+---+---+------+-----+------+------+
   ACU -> UI (Response, 46 bytes):
   +----+---------+---+---+---+---+---+---+------+------+-----------------+------+---+---+
   | Sr | 0x48(R) | + | 5A| + | A5| EE| 00| 0x49 | 0x28 | PAYLOAD[0..39]  | SUM8 | ! | P |
   +----+---------+---+---+---+---+---+---+------+------+-----------------+------+---+---+

LEGEND: S = START; Sr = Repeated START; P = STOP; + = I2C ACK (SDA=0); ! = I2C NACK (SDA=1);
        0x48(W) = 0x90; 0x48(R) = 0x91; 0x5A = ACU Application-Layer Read ACK Prefix
```

### Figure 2-2. Application Frame Structure

```text
Node 0x01 Frame (CRC-16/CCITT-FALSE, Total = 5 + LEN + 2 bytes):
Byte   |   0   |   1   |   2   |   3   |   4   |  5 .. 5+LEN-1   | 5+LEN  | 5+LEN+1 |
-------+-------+-------+-------+-------+-------+-----------------+--------+---------+
Field  | SYNC0 | SYNC1 | NODE  |  CMD  |  LEN  | PAYLOAD[0..L-1] | CRC_HI | CRC_LO  |
Value  | 0xA5  | 0xEE  | 0x01  |  cmd  |  len  |   payload...    | crc16  |  crc16  |

Node 0x00 Frame (8-Bit Additive Checksum, Total = 5 + LEN + 1 bytes):
Byte   |   0   |   1   |   2   |   3   |   4   |  5 .. 5+LEN-1   | 5+LEN  |
-------+-------+-------+-------+-------+-------+-----------------+--------+
Field  | SYNC0 | SYNC1 | NODE  |  CMD  |  LEN  | PAYLOAD[0..L-1] |  SUM8  |
Value  | 0xA5  | 0xEE  | 0x00  | 0x49  |  len  |   payload...    |  sum8  |
```

### Table 2-1. Frame Envelope Field Descriptions

| Byte | Field | Value / Format | Description |
|---:|---|---|---|
| `0:1` | `SYNC[1:0]` | `0xA5 0xEE` | Fixed two-byte frame synchronization header on every request and response. On `0x48(R)` reads, the ACU always sends a `0x5A` ACK byte immediately before `0xA5 0xEE` (or `0x5A!` alone on write-ACK transactions). |
| `2` | `NODE` | `0x00`, `0x01` | Protocol node / channel selector.<br>`0x00` : Low-level device identification channel (uses 1-byte `SUM8` checksum).<br>`0x01` : Main appliance control & telemetry channel (uses 2-byte `CRC-16`). |
| `3` | `CMD` | `uint8` | Command / register opcode (see Table 3-1). |
| `4` | `LEN` | `uint8` | Number of bytes in `PAYLOAD[0..LEN-1]` (excludes header and checksum). |
| `5..5+L-1` | `PAYLOAD` | `LEN` bytes | Command-specific request parameters or response register bytes. |
| Tail | `CRC[15:0]` / `SUM8` | `uint16 BE` / `uint8` | **Node `0x01` (`CRC-16/CCITT-FALSE`):** `poly = 0x1021`, `init = 0xFFFF`, big-endian over bytes `0 .. 5+LEN-1` (`crc16_ccitt(full_frame) == 0`).<br>**Node `0x00` (`SUM8`):** `sum(bytes[0 .. 5+LEN-1]) & 0xFF` (verified on both 7 B request `0x0D` and 46 B reply `0x13`). |

---

## 3. Command Map Summary

### Table 3-1. WINDY I²C Command Map (Slave Address `0x48`)

| Node | Cmd | Name | Direction | Req `LEN` | Rsp `LEN` | Checksum | Cadence / Trigger | Section |
|---|---|---|---|---:|---:|---|---|---|
| `0x01` | **`0x60`** | **Live Machine State** | UI → ACU → UI (`R`) | `0x01` (`0x07`) | `0x07` | `CRC-16` | Continuous poll (`~0.64 s`) | [4.1](#41-command-0x60--live-machine-state-register-node-0x01-len--0x07) |
| `0x01` | **`0x61`** | **Configuration & Action Write** | UI → ACU (`W`) | `0x0B` | `5A!` ACK | `CRC-16` | On dial/option change, Start/Resume (`B[7]=0x02`), Power Off (`B[7]=0x03`), Pause (`B[7]=0x04`) | [4.2](#42-command-0x61--0x62--configuration--menu-register-node-0x01-len--0x0b) |
| `0x01` | **`0x62`** | **Configuration Loopback Read** | UI → ACU → UI (`R`) | `0x01` (`0x0B`) | `0x0B` | `CRC-16` | Continuous poll (`~0.64 s`, `~47 ms` after `0x60`) | [4.2](#42-command-0x61--0x62--configuration--menu-register-node-0x01-len--0x0b) |
| `0x01` | **`0x20`** | **ACU RAM Write (Elapsed Timer)** | UI → ACU (`W`) | `0x04` | `5A!` ACK | `CRC-16` | Pre-start reset (`0`), every `~60.76 s` while running (suppressed on `S[1]` bits `7`/`5`), and `~3–44 ms` after `0x3F` jumps | [4.3](#43-command-0x20--acu-ram-write--elapsed-minute-register-node-0x01-len--0x04) |
| `0x01` | **`0x3F`** | **ACU Memory Range Read** | UI → ACU → UI (`R`) | `0x04` | `END-START+1` (`1/2/4/12`) | `CRC-16` | Boot (`0x6012`, `0x93D0`, `0x2F1A`, `0x2F94`), every `S[3]` phase transition, and Autotest `S[3]=0x04` (`0x3194`, `0x27F0`) | [4.4](#44-command-0x3f--acu-memory-range-read--progress-block-node-0x01) |
| `0x00` | **`0x49`** | **Startup Identification** | UI → ACU → UI (`R`) | `0x01` (`0x30`) | `0x28` (`40 B`) | `SUM8` | Power-on handshake (`2×` back-to-back) | [4.5](#45-command-0x49--startup-identification-descriptor-node-0x00-len--0x28) |
| `0x01` | **`0x5F`** | **Power-Down, Warm-Wake & Service Signal** | UI → ACU (`W`) | `0x02` (`01 04` / `01 06` / `01 07`) | `5A!` ACK | `CRC-16` | `01 04`: Autotest `S[3]=0x04` service signal; `01 06`: `~30.8 s` after Power Off + unlock before bus silence; `01 07`: warm wake / sleep-cancel | [4.6](#46-command-0x5f--power-down-warm-wake--service-signaling-node-0x01-len--0x02) |

---

## 4. Detailed Command & Register Field Descriptions

> **LEGEND (used across all register figures and tables below):**  
> `R/W` = Read/Write (`UI` writes via `0x61` / `0x20`, reads via `0x62` / `0x3F`); `R` = Read-only (`ACU → UI`); `W` = Write-only (`UI → ACU`); `-n` = observed value after boot / idle reset; `h` = hexadecimal; `b` = binary.

---

### 4.1 Command `0x60` — Live Machine State Register (`Node 0x01`, `LEN = 0x07`)

Polled continuously by the UI board (`~0.64 s` cadence) during boot, menu navigation, running cycles, `End`, and the 30.8 s post-power-off cooldown.

* **Request (`UI → ACU`):** `A5 EE 01 60 01 07 F6 94` (requests `0x07` status bytes)
* **Response (`ACU → UI`):** `5A A5 EE 01 60 07 | S[0] S[1] S[2] S[3] S[4] S[5] S[6] | CRC_HI CRC_LO`

#### Figure 4-1. Command `0x60` Payload Layout (`S[0..6]`)

```text
Byte   |    S[0]    |     S[1]     |     S[2]     |    S[3]     |       S[4..5]       |    S[6]    |
-------+------------+--------------+--------------+-------------+---------------------+------------+
Field  |  BASE_MODE | STATE_FLAGS  |  RUN_STATE   |  SUB_PHASE  | START_DELAY_MIN[15:0]| WATER_TEMP |
Access |   R-85h    |    R-00h     |    R-00h     |   R-<prog>  |       R-0000h       |   R-18h    |
```

#### Figure 4-2. `S[1]` (`STATE_FLAGS`) Bit-Field Layout

```text
Bit    |     7      |     6    |       5          |      4      |      3      |       2      |    1    |    0    |
-------+------------+----------+------------------+-------------+-------------+--------------+---------+---------+
Field  | TIMER_HOLD | RESERVED | FRESHCARE_ACTIVE | DOOR_LOCKED | DOOR_CLOSED | NO_WATER_H2O |     RESERVED      |
Access |   R-0b     |   R-0b   |       R-0b       |    R-0b     |    R-0b     |     R-0b     |      R-00b        |
```

*LEGEND: `R` = Read-only (`ACU → UI`); `-n` = value after idle reset (door open)*

#### Table 4-1. `S[1]` (`STATE_FLAGS`) Bit Descriptions

| Bit | Field | Type | Reset | Description |
|---:|---|---|---|---|
| `7` | `TIMER_HOLD` | `R` | `0b` | **UI countdown tick suppression / sensing & rebalance hold flag** *(verified in `507bf097`, `d97f602d`, and WINDY Tech Presentation p. 21)*<br>Set by the ACU during the startup **Entrapment / Sensing Routine** (`~32.5 s`: lock, `0.5 s` motor pulse, `~6 s` unlock, relock), brief mid-rinse checks (`22.7 s` at `S[3]=0x09`), and **Final Spin load rebalancing** (`4 m 55 s` at `S[3]=0x0D` in `d97f602d`). Whenever the UI's free-running `~60.76 s` tick fires while `bit 7 == 1`, the UI **suppresses** the `Cmd 0x20` increment and holds the displayed remaining time steady (keeping its `60.76 s` phase intact).<br>`0b` : Normal countdown active<br>`1b` : Sensing / Entrapment / Rebalance active — suppress `Cmd 0x20` minute ticks |
| `6` | `RESERVED` | `R` | `0b` | Always `0b` across all verified captures (including 87-minute heated Mixed 40 °C wash `d97f602d`, `h2o` capture `3bed8f02`, and Autotest `279da929`). |
| `5` | `FRESHCARE_ACTIVE` | `R` | `0b` | **Post-wash FreshCare+ tumbling/steam active** *(verified in `d97f602d`)*<br>Asserts (`0x18 → 0x38`) once washing finishes when `FreshCare+` (`B[4]=0x02`) is enabled; display shows `0:01` with blinking FreshCare+ icon while `S[2]` stays at `<prog_id>` and `Cmd 0x20` freezes at `nominal - 1`. Clears (`0x38 → 0x18`) immediately (`~70 ms`) when the user presses the `FreshCare+` button (`B[4]: 0x02 → 0x01`), triggering a short finishing step (`S[3]=0x14`) → `End` (`S[2]=0x1F`).<br>`0b` : Not in post-wash FreshCare+ phase<br>`1b` : FreshCare+ active (suppresses `Cmd 0x20` ticks; ESPHome freezes `Program Runtime`) |
| `4` | `DOOR_LOCKED` | `R` | `0b` | **Door interlock status (red door-lock icon; electromagnetic latching IMP lock)** *(Tech Presentation pp. 35 & 41: `<= 0.1 s` solenoid pulse; stays mechanically latched across AC power loss until ACU fires an unlock pulse once `< 60 °C`, `0 rpm`, and empty)*<br>Verified `100%` against synchronized video across Spin & Drain (`507bf097`), Mixed 40 °C (`d97f602d`), Demo Mode (`13974f7d` / `32e77399`), `h2o` (`3bed8f02`), and Autotest (`279da929`), including temporarily clearing during the `~6.5 s` Entrapment unlock gap (`0x98 → 0x88`), Pause unlock (`~2.1 s` after `S[2]=0x20` in wash; `~12.1–12.5 s` after Demo Mode pause/abort — persisting across Standby/`dOF` into Idle `S[2]=0x00, S[1]=0x18`; `+7.90 s` after Synthetics abort in `279da929`, proving the `30.73 s` `Cmd 0x5F 01 06` sleep timer starts *after* unlock), `~0.74 s` post-Resume relock, and final unlock after `End` (`0x18 → 0x08`). *(Note: during Autotest `S[2]=1Ch`, the UI hides the red padlock icon on screen while `At` / `🔧 F20` is shown even though `bit 4 = 1`.)*<br>`0b` : Door unlocked (red lock icon OFF)<br>`1b` : Door physically locked / interlock engaged (does **not** imply running when `S[2] = 00h`) |
| `3` | `DOOR_CLOSED` | `R` | `0b` | **Door latch switch status**<br>`0b` : Door open (Start presses are rejected locally on the UI board with a warning beep)<br>`1b` : Door closed |
| `2` | `NO_WATER_H2O` | `R` | `0b` | **Recoverable No Water (`h2o`) warning flag (red crossed-faucet icon)** *(video- & wire-verified in `3bed8f02`)*<br>Asserts (`0x18 → 0x1C`, `xor = 0x04`) simultaneously with auto-Pause (`S[2] = 0x20`) after 3 failed fill retries (`~94 s` dry fill on `Mixed`); panel flashes `h2o` + red crossed-faucet icon and emits a `5.06 s` periodic piezo beep while `S[4..5]` remains `0000h`.<br>*Post-Cancel Latch Quirk (`3bed8f02`):* After 3 s Power Hold cancel (`B[7]=0x03, B[10]=0x01`), the panel turns `OFF` and clears the red No Water icon immediately, while the ACU keeps `S[1] = 0x1C` (`bit 2` + `bit 4`) latched across standby; decoders should gate `bit 2` on `!standby && S[2] != 0x00`.<br>`0b` : Water supply OK<br>`1b` : No Water (`h2o`) warning active |
| `1:0` | `RESERVED` | `R` | `00b` | Always `00b` across all 7 verified captures (`S[1]` combined bitwise OR = `0xBC`; in `279da929`, Autotest Last-Fault playback lit the red `Call Service` wrench locally from `Cmd 0x3F 0x3194` without setting any `S[1]` bit. Live mid-cycle `Water Filter Clogged` / `Call Service` wire flags remain Unverified / Open). |

#### Table 4-2. Command `0x60` Byte Field Descriptions (`S[0..6]`)

| Byte | Field | Type | Reset | Description |
|---:|---|---|---|---|
| `S[0]` | `BASE_MODE` | `R` | `85h` | **ACU operating mode**<br>`00h` : First boot poll (`+9.56 s`, all-zero payload)<br>`01h` : Initial boot transition (`+10.18 s`, lasts `~171–670 ms`)<br>`85h` : Powered ON / active ACU telemetry (unchanged during Autotest `S[2] = 1Ch`) |
| `S[1]` | `STATE_FLAGS` | `R` | `00h` | **Hardware interlock, No Water (`h2o`), FreshCare+ & timer-hold bitmask** — see Figure 4-2 and Table 4-1.<br>Observed values: `00h` (open), `08h` (closed), `18h` (closed + locked), `1Ch` (closed + locked + `h2o` No Water), `38h` (closed + locked + FreshCare+), `98h` (closed + locked + timer-hold), `88h` (closed + Entrapment lock-off gap). |
| `S[2]` | `RUN_STATE` | `R` | `00h` | **Active program / Autotest / Demo Mode / Start Delay / pause / cycle-complete state**<br>`00h` : Idle / Menu (or Power-Off Standby when `B[10] = 01h`; never Running even if `S[1]` bit 4 is still cooling down from an abort)<br>`01h..10h` : Running (or post-wash FreshCare+ when `S[1] bit 5 = 1`) — mirrors active program ID `B[9]` (e.g., `01h` Mixed, `09h` Spin & Drain, `0Bh` Rapid 30′, `10h` Synthetics)<br>`1Ch` : **Autotest / Service Mode (`At`)** *(verified in `279da929`)* — triggered via Big-Digit dial sequence + `Start/Pause` (`B[6] = 1Dh`, `B[7] = 02h`), locks door directly (`S[1]: 08h → 18h` in `+0.76 s`, skipping Entrapment `bit 7`), runs `18:88` all-LED lamp test, displays `At` (and stored Last Fault `🔧 Fxx` for `20.06 s` on `S[3] = 04h` via `Cmd 0x3F 0x3194`), ticks `Cmd 0x20` (`1..10`) on the `60.74 s` oscillator, and finishes into `S[2] = 1Fh, S[3] = 1Ch` (`End`)<br>`1Dh` : **Demo Mode Active (`dOn`)** *(verified in `13974f7d` & `32e77399`)* — auto-starts on 10 s `Power + Start/Pause` dual hold (`B[6] = 1Eh`, `B[7] = 02h`), locks door directly (`S[1]: 08h → 18h` in `+0.8 s`, skipping Entrapment `bit 7`), alternates `dOn` ↔ program preview (`0:10`), steps `S[3]` every `30 s` (`00h` Wash → `01h` Rinse), zero `Cmd 0x20` / `Cmd 0x3F` during execution<br>`1Eh` : **Start Delay Active** *(verified in `40b62986`, `13974f7d` & `32e77399`)* — door stays unlocked (`S[1] = 08h`), `Cmd 0x20` does not tick, and ACU decrements `S[4..5]` every `~60.0 s`<br>`1Fh` : **Cycle Complete (`End`)** — `S[3]` reverts to completed program/mode ID (`01h`, `09h`, `1Ch`, etc.), UI displays `End` and chimes 3× upon unlock<br>`20h` : **Paused** — universal pause state for running washes, Start Delay (holding `S[4..5]` steady), and Demo Mode (`S[3] = 1Dh`, door unlocks `+12.5 s` later; Resume restores prior `S[3]`) |
| `S[3]` | `SUB_PHASE` | `R` | `<prog>` | **Program-relative sub-cycle phase (or paused/idle/completed program/mode ID)**<br>**Universal Paused/Idle/Complete Rule:** When `S[2] = 00h`, `1Eh`, `1Fh`, or `20h` (`Paused`), `S[3]` holds the active/paused/completed program or mode ID (`01h` Mixed, `09h` Spin & Drain / Start Delay, `1Ch` Autotest `End`, `1Dh` Paused Demo Mode; `00h` during standby cooldown).<br>When running **Autotest / Service Mode (`1Ch`, video-verified in `279da929`)**:<br>`00h → 01h → 02h` : Initial lamp test (`18:88`) & pre-check (`At`, `8.6 s`; `0x3F MASK: 0003h → 0007h`)<br>`04h` : **Last Fault Memory Playback (`20.06 s`)** (`0x3F MASK = 0017h`; UI reads `0x3194` & `0x27F0`, sends `Cmd 0x5F 01 04`, displays `🔧 F20`)<br>`00h → 01h → 02h → 03h` : Actuator restart (`9.1 s`, no `0x3F` polls) followed by **`03h`** (`570.45 s` / `9 m 30 s` `At` actuator sequence: valves, `23→28 °C` heater ramp, motor CW/CCW, drain, spin) → `1Fh / 1Ch` (`End`).<br>When running **Demo Mode (`1Dh`, video-verified in `32e77399`)**: `00h` Demo Wash (`🧺` icon, `30.0 s`), `01h` Demo Rinse (`🚿` icon; preserved across Pause/Resume).<br>When running on **Mixed (`01h`, full 21-step video-verified ladder in `d97f602d`)**:<br>`00h..03h` : Sensing / Entrapment / Water Fill (`🧺` Wash icon)<br>`04h..05h` : Main Wash + thermostatic heating (`🧺` icon, `24 → 40 °C`)<br>`06h` : Wash Drain (`🧺` icon)<br>`07h..0Ch` : Rinsing (`🚿` icon; `08h` triggers `+2 min` jump `0:22 → 0:24`; `0Ah` skipped)<br>`0Dh` : Final Spin / Drain (`🌀` icon; triggers `-5 min` jump `0:12 → 0:07`, `4 m 55 s` rebalance hold)<br>`0Eh` : Spin Coast Down (`🌀` icon, `1.3 s`)<br>`0Fh..12h` : FreshCare+ Tumbling (`S[1]=38h`, blinking `🌬️` icon, `0:01`)<br>`14h` : Post-FreshCare+ Exit Finishing (`🌀` icon, `9.1 s` after pressing FreshCare+ button) → `End`<br>When running on **Spin & Drain (`09h`, verified in `507bf097`)**: `00h` Draining/Startup, `01h–02h` Spinning/Drain, `03h` Final Spin/Drain (`0:03→0:02` jump), `04h` Coast Down.<br>When running on **Rinse & Spin (`0Ah`)**: `00h` Sensing/Fill, `01h–02h` Rinsing, `03h` Spinning/Drain, `04h` Coast Down. |
| `S[4..5]` | `START_DELAY_MIN[15:0]` | `R` | `0000h` | **Start Delay remaining time (`uint16 BE`, minutes)** *(verified across all 35 `B[5]` steps & live countdown in `40b62986` & `13974f7d`)*<br>`0000h` : Start Delay Off (`0 min`), normal running cycle, `h2o`, or Autotest (`F20` Last Fault travels via `Cmd 0x3F 0x3194`, NOT `S[4..5]`).<br>`001Eh..0258h` : `30..600 min` (`0:30..10:00` in 30-min steps, matching `B[5] = 02h..15h`).<br>`0294h..05A0h` : `660..1440 min` (`11:00..24:00` in 60-min steps, matching `B[5] = 16h..23h`).<br>During active Start Delay (`S[2] = 1Eh`), the ACU decrements `S[4..5]` once per minute (`001Eh → 001Dh` measured in `59.80 s`), and freezes it when Paused (`S[2] = 20h`).<br>*Warm-Wake Retention Quirk (`13974f7d`):* After aborting a Start Delay via 3 s Power Hold (`B[7]=03h`), the ACU retains the prior `S[4..5]` value (`001Dh`) across standby until `~0.6 s` into the next power-on even though `B[5]` is already `01h` (`Off`); decoders should gate `S[4..5]` on `B[5] > 01h || S[2] == 1Eh`.<br>*(Note: Earlier commit `86acf70` hypothesized `S[4..5]` as Fault Code / Sub-Code because they were always `00 00` on healthy runs. See [Section 4.7](#47-official-arcadia--windy-fault-reference-bench-f12-h2o--autotest-0x3194-verified-live-acu-hard-faults-open).)* |
| `S[6]` | `WATER_TEMP` | `R` | `18h` | **Sump NTC water/drum temperature (`uint8`, integer `°C`)**<br>`00h` : Initial boot placeholder (`+9.56 s`, filtered out by ESPHome)<br>`17h..28h` : `23 °C`–`40 °C` observed live (e.g., `23→25 °C` on Cold Spin & Drain; `23→28→24 °C` during Autotest heater step in `279da929`; `23→31→26 °C` on 30 °C Rapid 30′; 4× thermostatic heat cycles `24→40 °C` at `+4.75 °C/min` then cold rinse drops `36→27→25 °C` on 40 °C Mixed `d97f602d`). |

---

### 4.2 Command `0x61` / `0x62` — Configuration & Menu Register (`Node 0x01`, `LEN = 0x0B`)

The UI writes the 11-byte configuration block via **`Cmd 0x61`** whenever the user changes the dial/options or presses Start/Power Off, and continuously reads back the ACU's mirrored copy via **`Cmd 0x62`** (`~0.64 s` cadence). Both commands share the exact same 11-byte payload layout `B[0..10]`.

* **`Cmd 0x61` Write (`UI → ACU`):** `A5 EE 01 61 0B | B[0..10] | CRC_HI CRC_LO` → `[Sr] 0x48(R)+ 5A!`
* **`Cmd 0x62` Poll (`UI → ACU`):** `A5 EE 01 62 01 0B 59 78`
* **`Cmd 0x62` Reply (`ACU → UI`):** `5A A5 EE 01 62 0B | B[0..10] | CRC_HI CRC_LO`

#### Figure 4-3. Command `0x61` / `0x62` Payload Layout (`B[0..10]`)

```text
Byte   |   B[0]   |   B[1]   |   B[2]   |   B[3]   |    B[4]   |    B[5]     |
-------+----------+----------+----------+----------+-----------+-------------+
Field  |   TEMP   |   SPIN   |  RINSE   |  CLEAN+  | FRESHCARE | START_DELAY |
Access | R/W-04h  | R/W-08h  | R/W-01h  | R/W-01h  |  R/W-01h  |   R/W-01h   |
-------+----------+----------+----------+----------+-----------+-------------+
Byte   |   B[6]   |   B[7]   |   B[8]   |   B[9]   |   B[10]   |
-------+----------+----------+----------+----------+-----------+
Field  | ACU_SLOT |  ACTION  | KEY_LOCK | PROG_ID  |  UI_MODE  |
Access | R/W-S2+1 | R/W-01h  | R/W-01h  | R/W-09h  |  R/W-02h  |
```

*LEGEND: `R/W` = Written via `Cmd 0x61`, read back via `Cmd 0x62`; `-n` = typical default value when active*

#### Table 4-3. Command `0x61` / `0x62` Byte Field Descriptions (`B[0..10]`)

| Byte | Field | Type | Default | Description |
|---:|---|---|---|---|
| `B[0]` | `TEMP` | `R/W` | `04h` | **Selected water temperature** *(operator-verified `01h–08h`)*<br>`01h` : Cold (panel `--`)<br>`02h` : `20 °C`<br>`03h` : `30 °C`<br>`04h` : `40 °C`<br>`05h` : `50 °C`<br>`06h` : `60 °C`<br>`07h` : `70 °C`<br>`08h` : `90 °C` |
| `B[1]` | `SPIN` | `R/W` | `08h` | **Selected spin speed** *(operator-verified `01h–08h` across all 14 programs)*<br>`01h` : `0 RPM` (No Spin)<br>`02h` : `400 RPM`<br>`03h` : `500 RPM`<br>`04h` : `600 RPM`<br>`05h` : `700 RPM`<br>`06h` : `800 RPM`<br>`07h` : `1000 RPM`<br>`08h` : `1200 RPM` |
| `B[2]` | `RINSE` | `R/W` | `01h` | **Intensive Rinse level**<br>`01h` : Off<br>`02h` : Level 1<br>`03h` : Level 2<br>`04h` : Level 3 |
| `B[3]` | `CLEAN+` | `R/W` | `01h` | **Clean+ soil level**<br>`01h` : Off<br>`02h` : Light (Fast)<br>`03h` : Medium (Daily)<br>`04h` : Intensive |
| `B[4]` | `FRESHCARE` | `R/W` | `01h` | **FreshCare+ steam tumble**<br>`01h` : Off<br>`02h` : ON |
| `B[5]` | `START_DELAY` | `R/W` | `01h` | **Start Delay selection** *(all 35 values `01h..23h` video- & wire-verified in `40b62986`)*<br>`01h` : Off (`0.0 h`, `S[4..5] = 0000h`)<br>`02h..15h` : `0:30..10:00` in `0:30` steps (`S[4..5] = 001Eh..0258h`, display `0:30..10:00`)<br>`16h..23h` : `11:00..24:00` in `1:00` steps (`S[4..5] = 0294h..05A0h`, display `11h..24h`), wrapping to `01h` on tap #35. |
| `B[6]` | `ACU_SLOT` | `R/W` | `S[2]+1` | **Authoritative 1-based ACU program / special-mode slot (`ACU_STATE + 1`)** *(upgraded from passive mirror in `13974f7d` & `279da929`)*<br>`00h` : Transient first boot `0x61`<br>`01h` : Power-off / standby cooldown (`B[10] = 01h`, maps to `S[2] = 00h`)<br>`02h..11h` : Normal wash program (`B[9] + 1`, e.g., `0Ah` for Spin & Drain `09h`, `11h` for Synthetics `10h`)<br>`1Dh` : **Autotest / Service Mode (`At`)** *(verified in `279da929`)* — independent of rotary dial `B[9]` (which stays `10h` Synthetics), commanding `S[2] = 1Ch` (`1Dh - 1`).<br>`1Eh` : **Demo Mode (`dOn`)** — independent of rotary dial `B[9]` (which stays at the physical knob position, e.g., `09h`), commanding `S[2] = 1Dh` (`1Eh - 1`). |
| `B[7]` | `ACTION` | `R/W` | `01h` | **Transient cycle command trigger** *(all 4 values verified in `507bf097`, `d97f602d`, `40b62986` & `13974f7d`; echoes briefly in `0x62` then returns to `01h`)*<br>`01h` : Idle / Normal<br>`02h` : **Start / Resume / Demo Auto-Start / Running Option Update** (Start cycle or Start Delay, auto-start Demo Mode with `B[6]=1Eh`, Resume from Pause, or clearing `FreshCare+` `B[4]: 02h→01h` mid-FreshCare+; NOT sent if door is open)<br>`03h` : **Power Off / 3 s Hold Cancel & Abort** (sent both when powering off from Idle/`End` **and** when completing the 3-second Power Hold `3 → 2 → 1` countdown to abort Paused Start Delay or active Demo Mode — verified twice in `13974f7d`, atomically writing `B[6]→01h, B[7]=03h, B[10]→01h`; short Power presses during `S[2] != 00h && S[2] != 1Fh` only show local `3`/`003` with zero I²C traffic)<br>`04h` : **Pause** (`50 ms` later `S[2] → 20h`; during wash, door unlocks `~2.1 s` later; during Start Delay, pauses `S[4..5]` countdown; during Demo Mode, pauses `S[2]=20h, S[3]=1Dh` and unlocks door `+12.48 s` later) |
| `B[8]` | `KEY_LOCK` | `R/W` | `01h` | **Control panel Child Lock / Key Lock** *(video- & wire-verified in `40b62986` Flow A3; completes 11/11 bytes of `Cmd 0x61`/`0x62`)*<br>`01h` : Unlocked (Key icon OFF)<br>`02h` : Locked (Key icon ON after 3 s hold on `Clean+ / Lock`; subsequent panel button taps beep locally and emit zero `Cmd 0x61` frames) |
| `B[9]` | `PROG_ID` | `R/W` | — | **Rotary selector program ID**<br>`01h` : Mixed (`1:00`) · `02h` : White (`2:35`) · `03h` : Cotton (`4:15`) · `04h` : ECO 40-60 (`3:50`)<br>`06h` : Sport (`1:35`) · `07h` : Duvet (`1:30`) · `08h` : Steam Refresh (`0:20`) · `09h` : Spin & Drain (`0:10`)<br>`0Ah` : Rinse & Spin (`0:55`) · `0Bh` : Rapid 30′ (`0:30`) · `0Ch` : 20°C (`1:50`)<br>`0Eh` : Wool (`1:25`) · `0Fh` : Delicates (`1:10`) · `10h` : Synthetics (`2:55` @ 40 °C)<br>*(Unused dial slots on this 14-program model correspond to `05h` = Bed Linen and `0Dh` = Silk on 16-program WINDY models, Tech Presentation p. 12.)* |
| `B[10]` | `UI_MODE` | `R/W` | `02h` | **UI power / operational mode** *(verified in `507bf097`)*<br>`01h` : **Booting / Power-Off Standby** (persists for `30.8 s` after Power Off until `Cmd 0x5F`; ESPHome maps directly to `Off / Standby`)<br>`02h` : **Active ON** (menu, running, paused, and `End`) |

---

### 4.3 Command `0x20` — ACU RAM Write / Elapsed-Minute Register (`Node 0x01`, `LEN = 0x04`)

Used by the UI board to write a 16-bit big-endian value to an ACU RAM address. In all observed captures, it writes the UI's elapsed-minute counter to ACU RAM **`0x2F9E..0x2F9F`**.

* **Write (`UI → ACU`):** `A5 EE 01 20 04 | 9E 2F ELAP_HI ELAP_LO | CRC_HI CRC_LO` → `[Sr] 0x48(R)+ 5A!`

#### Figure 4-4. Command `0x20` Payload Layout (`LEN = 0x04`)

```text
Byte   |      0       |      1       |        2        |        3        |
-------+--------------+--------------+-----------------+-----------------+
Field  | RAM_ADDR_LO  | RAM_ADDR_HI  |   ELAPSED_HI    |   ELAPSED_LO    |
Access |    W-9Eh     |    W-2Fh     |     W-00h       |     W-00h       |
```

*LEGEND: `W` = Write-only (`UI → ACU`, echoed back on `Cmd 0x3F` reads of `0x2F94..0x2F9F`); address is little-endian (`0x2F9E`), value is big-endian.*

#### Table 4-4. Command `0x20` Field Descriptions

| Byte | Field | Type | Reset | Description |
|---:|---|---|---|---|
| `0:1` | `RAM_ADDR[15:0]` | `W` | `2F9Eh` | **Target ACU RAM address (`uint16 LE`)** — always `9E 2F` (`0x2F9E`, elapsed-minute field inside the 12-byte progress block). |
| `2:3` | `ELAPSED[15:0]` | `W` | `0000h` | **UI elapsed-minute counter (`uint16 BE`, minutes)**<br>`0000h` : Pre-start reset written at boot/idle.<br>`0001h..FFFFh` : Driven by a free-running **`~60.764 s`** UI oscillator (`< 0.1 s` drift over 60 ticks in `d97f602d`); display shows `max(1, nominal - elapsed)`. Tick increments are **suppressed** (without shifting phase) whenever `S[1] bit 7` (`TIMER_HOLD`) or `S[1] bit 5` (`FRESHCARE_ACTIVE`) is set. Also written **`~3–44 ms` after** any `Cmd 0x3F` adaptive jump — both **downward** (incrementing `elapsed`, e.g., `48→53` for `-5 min` on Mixed) and **upward** (decrementing `elapsed`, e.g., `38→36` for `+2 min` on Mixed) — while keeping the unbroken `60.76 s` tick phase. |

---

### 4.4 Command `0x3F` — ACU Memory Range Read & Progress Block (`Node 0x01`)

Reads an inclusive byte range `[START_ADDR .. END_ADDR]` from ACU memory (`reply LEN = END_ADDR - START_ADDR + 1`).

* **Request (`UI → ACU`):** `A5 EE 01 3F 04 | START_LO START_HI END_LO END_HI | CRC_HI CRC_LO`
* **Response (`ACU → UI`):** `5A A5 EE 01 3F [LEN] | DATA[0..LEN-1] | CRC_HI CRC_LO`

#### Figure 4-5. Command `0x3F` Request Layout (`LEN = 0x04`)

```text
Byte   |      0       |      1       |      2       |      3       |
-------+--------------+--------------+--------------+--------------+
Field  |  START_LO    |  START_HI    |    END_LO    |    END_HI    |
Access |     W        |     W        |     W        |     W        |
```

#### Table 4-5. Observed `Cmd 0x3F` Memory Ranges (`100%` CRC-Valid in `507bf097` & `279da929`)

| Range (`LE` Request Bytes) | `LEN` | Request Frame | Verified Response Payload | Role |
|---|---:|---|---|---|
| `0x6012..0x6015` (`12 60 15 60`) | `0x04` | `A5 EE 01 3F 04 12 60 15 60 BF B4` | `19 E8 00 60` (`CRC: CF D6`) | Boot read #1 (`+9.34 s`, inside `0x6000` table referenced by `Cmd 0x49 +08..09`). |
| `0x93D0..0x93D1` (`D0 93 D1 93`) | `0x02` | `A5 EE 01 3F 04 D0 93 D1 93 5E 96` | `E2 C0` (`CRC: D5 57`) | Boot read #2 (`+9.35 s`). |
| `0x2F1A..0x2F1B` (`1A 2F 1B 2F`) | `0x02` | `A5 EE 01 3F 04 1A 2F 1B 2F 91 CF` | `2F 94` (`CRC: AF 2E`) | Progress-block pointer (`uint16 BE = 0x2F94`); read at boot and on every `S[3]` phase change. |
| `0x2F94..0x2F9F` (`94 2F 9F 2F`) | `0x0C` | `A5 EE 01 3F 04 94 2F 9F 2F 39 F1` | 12-byte progress block `P[0..11]` | Cycle-progress & completed-step bitmask block (detailed below). |
| **`0x3194..0x3194` (`94 31 94 31`)** | `0x01` | `A5 EE 01 3F 04 94 31 94 31 4E 96` | `14` (`CRC: A6 39`) | **Stored Last Fault Code (`Fxx` direct decimal, `0x14 = 20 → F20`)** *(verified in `279da929`, address advertised by `Cmd 0x49 ID[26..27] = 31 94`)*. Read by UI on Autotest `S[3] = 0x04` to drive `20.06 s` `🔧 F20` playback. |
| **`0x27F0..0x27F0` (`F0 27 F0 27`)** | `0x01` | `A5 EE 01 3F 04 F0 27 F0 27 99 6F` | `00` (`CRC: F4 8C`) | **Last Fault companion / aux byte** *(verified in `279da929`, address advertised by `Cmd 0x49 ID[28..29] = 27 F0`)*. Read `+2 ms` after `0x3194`; candidate Last Fault Sub-Code (*Unverified / Open* until non-zero observed). |

#### Figure 4-6. 12-Byte Cycle-Progress Block (`0x2F94..0x2F9F`, `P[0..11]`)

```text
Offset |    0    |    1    |    2    |    3    |    4    |  5  |  6  |  7  |  8  |  9  |    10    |    11    |
RAM    |  2F94h  |  2F95h  |  2F96h  |  2F97h  |  2F98h  |2F99 |2F9A |2F9B |2F9C |2F9D |  2F9Eh   |  2F9Fh   |
-------+---------+---------+---------+---------+---------+-----+-----+-----+-----+-----+----------+----------+
Field  | STEP_MASK[15:0]   | STEP_MASK[31:16]  | PROG_ID |          RESERVED           |   ELAPSED_ECHO[15:0] |
Access |     R-0000h       |     R-0000h       |  R-00h  |          R-00..00h          |      R/W-0000h       |
```

#### Figure 4-7. 32-Bit `STEP_MASK[31:0]` (`0x2F94..0x2F97`) Bit-Field Layout

```text
0x2F96..0x2F97 (Upper 16 bits, uint16 BE — bits 31..16; Mixed FreshCare+ uses bits 20..16 -> 0x0017):
Bit    | 31..24 | 23 | 22 | 21 | 20 | 19 | 18 | 17 | 16 |
-------+--------+----+----+----+----+----+----+----+----+
Field  |  RES   |S23 |S22 |S21 |S20 |S19 |S18 |S17 |S16 |

0x2F94..0x2F95 (Lower 16 bits, uint16 BE — bits 15..0; Mixed fills all 16 -> 0xFFFF; Spin & Drain uses 5..0):
Bit    | 15 | 14 | 13 | 12 | 11 | 10 |  9 |  8 |  7 |  6 |  5 |  4 |  3 |  2 |  1 |  0 |
-------+----+----+----+----+----+----+----+----+----+----+----+----+----+----+----+----+
Field  |S15 |S14 |S13 |S12 |S11 |S10 | S9 | S8 | S7 | S6 | S5 | S4 | S3 | S2 | S1 | S0 |
```

#### Table 4-6. 12-Byte Cycle-Progress Block Field Descriptions (`0x2F94..0x2F9F`)

| Offset (RAM) | Field | Type | Reset | Description |
|---|---|---|---|---|
| `0:1` (`2F94h..2F95h`) | `STEP_MASK[15:0]` | `R` | `0000h` | **Lower 16 bits of 32-bit completed-step bitmask (`uint16 BE`)**<br>Bits accumulate from LSB upward as internal ACU stages finish:<br>• **Spin & Drain (`09h`, `507bf097`):** `0003h` → `0007h` → `000Fh` (`0:03→0:02` jump) → `001Fh` → `003Fh`.<br>• **Rapid 30′ (`0Bh`, `L40675`):** `07FFh` (`0:11→0:05` jump).<br>• **Mixed 40 °C (`01h`, `d97f602d`):** `0003h` → `0007h` → `000Fh` → `001Fh` → `003Fh` → `007Fh` → `00FFh` → **`01FFh`** (**`+2 min` upward jump `0:22→0:24`**, `Cmd 0x20: 38→36` `+3.4 ms` later) → `03FFh` → `0FFFh` → `1FFFh` → **`3FFFh`** (**`-5 min` downward jump `0:12→0:07`**, `Cmd 0x20: 48→53` `+4.3 ms` later) → `7FFFh` → `FFFFh`. |
| `2:3` (`2F96h..2F97h`) | `STEP_MASK[31:16]` | `R` | `0000h` | **Upper 16 bits of 32-bit completed-step bitmask (`uint16 BE`)** *(verified in `d97f602d`)*<br>Combined as `mask32 = (BE16(P[2..3]) << 16) | BE16(P[0..1])`. Advances during `Mixed` post-wash FreshCare+: `0001h` (`S[3]=10h`) → `0003h` (`11h`) → `0007h` (`12h`) → `0017h` (`14h`, finishing step after FreshCare+ cancel, skipping bit 19). |
| `4` (`2F98h`) | `PROG_ID` | `R` | `00h` | **Active program / mode ID** — mirrors `S[2]` (`01h` Mixed, `09h` Spin & Drain, `0Bh` Rapid 30′, **`1Ch` Autotest** `MASK: 0003h→0007h→0017h` in `279da929`, **`1Dh` Demo Mode** persisted as `00 01 00 00 1D ...` across power-off in `32e77399`, though the UI does not poll `Cmd 0x3F` during active Demo Mode `S[3]` transitions). |
| `5:9` (`2F99h..2F9Dh`) | `RESERVED` | `R` | `00h` | Always `00 00 00 00 00` across all captures (including full 87-minute heated Mixed 40 °C wet wash `d97f602d`). |
| `10:11` (`2F9Eh..2F9Fh`) | `ELAPSED_ECHO[15:0]` | `R/W` | `0000h` | **Last UI-written `Cmd 0x20` elapsed minutes (`uint16 BE`)**<br>Echoes the value written by the UI via `Cmd 0x20` (e.g., `0026h = 38` before `+2 min` jump `38→36`; `0030h = 48` before `-5 min` jump `48→53`; `003Bh = 59` throughout FreshCare+ until `003Ch = 60` on exit). |

---

### 4.5 Command `0x49` — Startup Identification Descriptor (`Node 0x00`, `LEN = 0x28`)

Exchanged twice identically at power-on (`+9.33 s` and `+9.34 s` in `507bf097`) before any `Node 0x01` commands. Uses a **1-byte additive checksum (`SUM8 = sum(bytes) & 0xFF`)** rather than CRC-16.

* **Request (`UI → ACU`, `7 B`):** `A5 EE 00 49 01 30 | 0D` (`sum = 0x20D & 0xFF = 0x0D`)
* **Response (`ACU → UI`, `46 B`):** `5A A5 EE 00 49 28 | ID[0..39] | 13` (`sum & 0xFF = 0x13`)

#### Figure 4-8. Verified 40-Byte Identification Payload (`507bf097` `L80`/`L81`)

```text
Offset | +0  +1  +2  +3  +4  +5  +6  +7  | Notes
-------+---------------------------------+---------------------------------------------------------
0x00   | E1  02  2D  35  01  10  00  00  | +03..+05 = 35 01 10 -> ACU FW2: 35.01.10 (BCD, verified)
0x08   | 60  00  2E  CA  89  5C  40  00  | +08..+09 = 0x6000 (matches Cmd 0x3F 0x6012..0x6015 read)
0x10   | 30  91  03  07  01  A7  00  00  | Unconfirmed descriptor bytes (+18..+20 = 03 07 01)
0x18   | 00  00  31  94  27  F0  44  00  | +1A..+1B = 0x3194 (Last Fault addr), +1C..+1D = 0x27F0 (Aux addr)!
0x20   | 00  00  00  00  A8  00  01  00  | Trailing flags; followed by SUM8 = 0x13
```

#### Table 4-7. Command `0x49` Payload Field Descriptions (`ID[0..39]`)

| Offset | Field | Type | Observed Value | Description |
|---:|---|---|---|---|
| `+00..+02` | `HEADER_DESC` | `R` | `E1h 02h 2Dh` | Unconfirmed platform / protocol descriptor prefix. |
| `+03..+05` | `ACU_FW2_BCD[2:0]` | `R` | `35h 01h 10h` | **ACU Main Application Firmware Version (`FW2`, packed BCD)** *(verified against ACU board label)*<br>Matches `HeT` ACU label **`FW2: 35.01.10`** byte-for-byte (`0x35.0x01.0x10`). Neither the ACU motor DSP version (`FW1: 8.3.13`) nor the UI board version (`FW1: 04.00.15`, I²C Master) appears in this reply. |
| `+06..+07` | `RESERVED` | `R` | `00h 00h` | Observed zero. |
| `+08..+09` | `SETTING_BASE[15:0]` | `R` | `6000h` | **Setting-file / parameter table base address (`uint16 BE`)** *(corroborated by boot sequence)*<br>Immediately followed by `Cmd 0x3F` boot read #1 at `0x6012..0x6015` (`19 E8 00 60`). |
| `+10..+13` | `MEM_DESC[3:0]` | `R` | `2Eh CAh 89h 5Ch` | Unconfirmed memory / layout descriptors (`0x2ECA` is near the `0x2F1A`/`0x2F94` RAM progress block; `0x895C` is near the `0x93D0` boot read). |
| `+14..+25` | `BOARD_EXT[11:0]` | `R` | `40h 00h ... 00h 00h` | Unconfirmed extended board and version (`+18..+20 = 03h 07h 01h`) fields. |
| `+26..+27` | `LAST_FAULT_ADDR[15:0]` | `R` | `3194h` | **ACU RAM address of Stored Last Fault Code (`uint16 BE`)** *(verified in `279da929`)*<br>Matches `Cmd 0x3F` read `94 31 94 31` → `0x14` (`20` dec → `F20`) byte-for-byte; proves `Cmd 0x49` acts as an ACU memory-pointer table for the UI MCU. |
| `+28..+29` | `LAST_FAULT_AUX_ADDR[15:0]` | `R` | `27F0h` | **ACU RAM address of Last Fault companion / aux byte (`uint16 BE`)** *(verified in `279da929`)*<br>Matches `Cmd 0x3F` read `F0 27 F0 27` → `0x00` immediately after `0x3194`. |
| `+30..+39` | `TRAILING_EXT[9:0]` | `R` | `44h 00h ... 01h 00h` | Unconfirmed trailing board / calibration bytes. No ASCII model, part, or serial numbers are transmitted in `ID[0..39]`. |

---

### 4.6 Command `0x5F` — Power-Down, Warm-Wake & Service Signaling (`Node 0x01`, `LEN = 0x02`)

Three verified 2-byte payloads travel on `Cmd 0x5F`:

* **Autotest Last-Fault Ack / Service Signal (`UI → ACU`):** `A5 EE 01 5F 02 01 04 50 AC` → `[Sr] 0x48(R)+ 5A!` — sent `+1 ms` after the UI reads `0x3194` & `0x27F0` on Autotest `S[3] = 0x04` (`279da929` `+120.220 s`), immediately starting the `20.06 s` `🔧 F20` display hold while the bus stays ON (`B[10] = 0x02`).
* **Sleep / Bus Power-Down (`UI → ACU`):** `A5 EE 01 5F 02 01 06 70 EE` → `[Sr] 0x48(R)+ 5A!` — sent once `~30.7–30.8 s` after Power Off (`B[7] = 0x03`, `B[10] = 0x01`) **and** door unlock (`S[1] bit 4 = 0`), immediately before the I²C bus goes silent (`507bf097` `L2878`, `13974f7d` `145.96 s` & `271.24 s`, `279da929` `89.06 s`).
* **Warm Wake / Sleep-Cancel (`UI → ACU`):** `A5 EE 01 5F 02 01 07 60 CF` → `[Sr] 0x48(R)+ 5A!` — sent when powering the UI back ON shortly (`~2–8 s`) after `01 06` (`13974f7d` `149.37 s`, `279da929` `97.39 s`) while the ACU stays active (`B[10] = 0x02`).

#### Figure 4-9. Command `0x5F` Payload Layout (`LEN = 0x02`)

```text
Byte   |      0      |           1           |
-------+-------------+-----------------------+
Field  |  PWR_SUB    |       PWR_ARG         |
Access |    W-01h    |  W-04h / 06h / 07h    |
```

#### Table 4-8. Command `0x5F` Field Descriptions

| Byte | Field | Type | Value | Description |
|---:|---|---|---|---|
| `0:1` | `PWR_CMD[1:0]` | `W` | `01h 04h`<br>`01h 06h`<br>`01h 07h` | **`01h 04h` (`CRC 50 AC`):** Autotest Last-Fault service signal *(verified in `279da929`)* — sent `+1 ms` after reading `0x3194`/`0x27F0` on `S[3]=0x04`. Bus stays ON; firmware must **not** reset state to `Off / Standby`.<br>**`01h 06h` (`CRC 70 EE`):** Final UI → ACU sleep / bus-shutdown command. ESPHome immediately clears active cycle state to `Off / Standby` upon `B[10] == 0x01` or `Cmd 0x5F 01 06`.<br>**`01h 07h` (`CRC 60 CF`):** Warm wake / sleep-cancel command *(verified in `13974f7d` & `279da929`)*. Bus stays ON (`B[10] = 0x02`); firmware must **not** reset state to `Off / Standby` on `01 07`. |

---

### 4.7 Official Arcadia & WINDY Fault Reference *(Bench `F12`, `h2o` & Autotest `0x3194` Verified; Live ACU Hard Faults Open)*

> [!NOTE]
> **Wire Transport Status:**
> - **Verified (`h2o` No Water Warning):** Session `20261128T175721Z-3bed8f02` proved that `h2o` is carried in **`Cmd 0x60 S[1] bit 2` (`0x04`, `S[1]: 18h → 1Ch`)** alongside auto-Pause (`S[2] = 0x20`) and `5.06 s` periodic piezo beeps, with `S[4..5] = 0000h` and zero extra commands.
> - **Verified (`F12` UI–ACU Comm Fault — UI-Local Timeout, Zero Fault Packet on I²C):** Operator bench testing of the standalone UI board powered from a `12 V` bench PSU (ACU disconnected) produced **`F12`** on the 7-segment display after `~1 min`. Because the UI is the sole I²C master, `F12` is generated **locally by the UI MCU** after repeated unanswered `0x48(W)!` NACK polls with **no `0x0C` fault packet on the I²C bus** (on a live sniffer, `F12` manifests as NACKed/silent I²C traffic and `I2C Bus Active = OFF`, not a decoded payload byte). This also independently confirms that `FFB 8248 BV IL` (`12NC 859991587110`) uses the **Arcadia/WINDY `F01–F19` fault table** below (not US Duet/Domino fault codes).
> - **Verified (`Autotest` Stored Last Fault Memory Read — Historical Table Only):** Session `20261130T145600Z-279da929` proved that stored fault history is fetched via **`Cmd 0x3F` from ACU RAM `0x3194`** (`1 B` direct decimal `Fxx`, e.g., `0x14 = 20 → F20`; address advertised in `Cmd 0x49 ID[26..27]`) alongside companion byte **`0x27F0`** (`0x00`; advertised in `Cmd 0x49 ID[28..29]`). During Autotest Last-Fault playback (`20.06 s`), the UI lights the red `Call Service` wrench locally from `0x3194 != 0x00` with `S[1]` unchanged (`0x18`) and `S[4..5] = 0000h`. **Important distinction:** Reading the ACU's *stored* fault memory during Autotest does **not** prove that a live mid-cycle fault uses the same `Cmd 0x3F 0x3194` path.
> - **Unverified / Open (Live Mid-Cycle ACU Hard Faults `F01–F11`, `F13–F19`, `F20` & `Water Filter Clogged`):** How a *live* mid-cycle ACU hard fault reaches the UI — whether via an unseen `Cmd 0x60` flag (`S[1] & 0x43`), a dedicated `S[2]` fault state, unexpected `S[4..5]` bytes while running, a live `Cmd 0x3F 0x3194` read outside Autotest, or a new command opcode — remains **Unverified / Open** until observed in real operation. The ESPHome firmware's passive **`Protocol Anomaly Latch`** monitors all of these paths simultaneously with zero false positives during normal washes. The complete 68-entry official Whirlpool Arcadia & WINDY fault table (`docs/reference/whirlpool-freshcare-windy-technical-presentation.pdf`, pp. 52–70) is preserved below as reference documentation (`F20` = water-intake / no-water fault sits immediately above `F19`).

#### Table 4-9. Official Arcadia & WINDY Fault (`F01–F19`) and Hex Sub-Code Reference Table

| Fault (`Fxx`) | Sub-Code (Hex) | Cause / Description | Scope |
|---|---|---|---|
| **`F01`** (`01h`) | `01h` | Motor driving triac short circuit | Universal / CIM |
| `F01` (`01h`) | `02h` | Motor driving triac in diode mode | Universal / CIM |
| `F01` (`01h`) | `03h` | Motor feedback fault | Universal / CIM |
| `F01` (`01h`) | `04h` | Motor relay contacts sticking (1 or 2 relays), BP triac open | Universal / CIM |
| `F01` (`01h`) | `12h` | Wash heating element feedback fault | All |
| `F01` (`01h`) | `14h` | Wash heater relay open / diverter relay stuck on drain pump / heater feedback shorted to Vdc | All |
| `F01` (`01h`) | `21h` | Drain pump feedback fault | All |
| `F01` (`01h`) | `23h` | Drain pump driving triac open | All |
| `F01` (`01h`) | `24h` | Drain pump driving triac in diode mode | All |
| `F01` (`01h`) | `31h` | Pressure switch full value off range | Status pressure switch |
| `F01` (`01h`) | `32h` | Overflow value out of range | Status pressure switch |
| `F01` (`01h`) | `33h` | Pressure switch empty and overflow signal present simultaneously | Status pressure switch |
| `F01` (`01h`) | `41h` | Triac and dryer heating element relay open | Washer-Dryer |
| `F01` (`01h`) | `42h` | Dryer heating element feedback fault | Washer-Dryer |
| `F01` (`01h`) | `61h` | Dryer fan feedback fault | Washer-Dryer |
| `F01` (`01h`) | `63h` | Dryer fan triac fault | Washer-Dryer |
| `F01` (`01h`) | `64h` | Dryer fan triac in diode mode | Washer-Dryer |
| `F01` (`01h`) | `81h` | Hardware overcurrent protection trip (inverter branch) | Inverter (CIM/BPM) |
| `F01` (`01h`) | `82h` | Incorrect reading of offsets from inverter channel U | Inverter (CIM/BPM) |
| `F01` (`01h`) | `83h` | Incorrect reading of offsets from inverter channel V | Inverter (CIM) |
| `F01` (`01h`) | `84h` | Incorrect reading of offsets from inverter channel W | Inverter (CIM/BPM) |
| `F01` (`01h`) | `85h` | Incorrect reading of offsets from inverter channel V | Inverter (BPM) |
| `F01` (`01h`) | `86h` | Incorrect reading of offsets from inverter channel W | Inverter (BPM) |
| `F01` (`01h`) | `87h` | Overcurrent protection for the motor | Inverter (BPM) |
| `F01` (`01h`) | `91h` | Overcurrent protection on inverter channel U | Inverter (BPM) |
| `F01` (`01h`) | `92h` | Overcurrent protection on inverter channel V | Inverter (BPM) |
| `F01` (`01h`) | `93h` | Overcurrent protection on inverter channel W | Inverter (BPM) |
| **`F02`** (`02h`) | `01h` | Motor tripped / not wired, motor relays sticking, tachogenerator open/short | Universal / CIM |
| `F02` (`02h`) | `81h` | One motor phase disconnected during motor run | Inverter |
| `F02` (`02h`) | `82h` | Overcurrent on one phase | Inverter |
| `F02` (`02h`) | `83h` | Current reading below threshold on two measured phases | Inverter |
| `F02` (`02h`) | `84h` | No switching at motor start | Inverter |
| `F02` (`02h`) | `85h` | No tachogenerator signal with speed higher than distribution | Inverter |
| `F02` (`02h`) | `86h` | One drum revolution not completed in 5 seconds | Inverter |
| `F02` (`02h`) | `87h` | After 256 seconds motor stop not detected | Inverter |
| `F02` (`02h`) | `88h` | High frequency noise on motor/tacho signal | Inverter |
| `F02` (`02h`) | `89h` | Low frequency noise on motor/tacho signal | Inverter |
| `F02` (`02h`) | `8Ah` | Motor overheating | Inverter |
| **`F03`** (`03h`) | `01h` | NTC washing temperature sensor short circuit | All |
| `F03` (`03h`) | `02h` | NTC washing temperature sensor open circuit | All |
| **`F04`** (`04h`) | `01h` | Water leakage triggered the Aquastop sensor | Aquastop models |
| **`F05`** (`05h`) | `01h` | Pressure switch empty not reached or drain pump jammed (filter/hose clogged) | All |
| `F05` (`05h`) | `02h` | Linear pressure switch off range | Linear pressure switch |
| `F05` (`05h`) | `03h` | Absence or off high range on linear pressure switch frequency reading | Linear pressure switch |
| **`F06`** (`06h`) | `01h` | Door lock fails to close, PTC triac open, mains frequency / power signal fault | All |
| `F06` (`06h`) | `02h` | Door lock fails to open / IMP door lock triac short or open circuit | All |
| **`F07`** (`07h`) | `01h` | *(Warning)* Heating element not wired / heating timeout | All |
| **`F08`** (`08h`) | `01h` | Wash heating element earth leakage / wash heater relay short circuit | All |
| `F08` (`08h`) | `02h` | Wash heating element earth leakage / wash heater relay short circuit | All |
| **`F09`** (`09h`) | `01h` | Setting File error detected by Main PCB | All |
| `F09` (`09h`) | `02h` | Setting File error detected by User Interface PCB | All |
| `F09` (`09h`) | `81h` | Current Induction Motor (CIM) area incorrect checksum | Inverter (CIM) |
| `F09` (`09h`) | `82h` | Incorrect number of CIM parameters (mismatch with DSP firmware) | Inverter (CIM) |
| `F09` (`09h`) | `83h` | Failure reading the setting file 5 times | All |
| `F09` (`09h`) | `91h` | Setting File Safety parameters not correct | All |
| `F09` (`09h`) | `92h` | Setting File Application parameters not correct | All |
| `F09` (`09h`) | `93h` | Setting File Application parameters not correct | All |
| `F09` (`09h`) | `A1h` | Setting File Safety table could not be read after 10 trials | All |
| `F09` (`09h`) | `A2h` | Setting File Application table could not be read | All |
| **`F11`** (`0Bh`) | `01h` | Pump not wired / triac short / diverter stuck on wash heater / feedback short to Vdc | All |
| **`F12`** (`0Ch`) | `01h` | Communication error between power PCB (ACU) and interface PCB (UI) *(bench-verified UI-local after ~1 min of `0x48(W)!` NACKs with no ACU; no `0x0C` wire packet)* | All |
| **`F13`** (`0Dh`) | `01h` | NTC dryer sensor open/short, fan motor jammed, condenser or blower clogged | Washer-Dryer |
| `F13` (`0Dh`) | `02h` | NTC dryer sensor open circuit | Washer-Dryer |
| **`F15`** (`0Fh`) | `01h` | Dryer heater / diverter relay / drain pump / prewash solenoid valve fault | Washer-Dryer / All |
| `F15` (`0Fh`) | `02h` | Diverter relay sticking on dryer heater side / dryer heater ground fault | Washer-Dryer |
| **`F16`** (`10h`) | `01h` | Drum lock triac open / drum lock feedback fault | Top-loader |
| **`F18`** (`12h`) | `01h` | No UART communication between motor DSP and Main PCB | Inverter |
| **`F19`** (`13h`) | `01h` | Fan motor not wired / triac short / switch relay sticking / feedback short to Vcc | Washer-Dryer |

> **Verified `h2o` (No Water Warning):** Per the Technical Presentation (p. 26), Quick Guide (p. 4), and live capture `20261128T175721Z-3bed8f02`, after 3 failed water-fill retries (`~94 s` dry fill on `Mixed`), the ACU asserts **`S[1] bit 2` (`0x04`, `18h → 1Ch`)** and enters auto-Pause (`S[2] = 0x20`) with `S[4..5] = 0000h`, flashing `h2o` + the red crossed-faucet icon and beeping every `5.06 s` (`F01` is *not* No Water). Upon 3 s Power Hold cancel (`B[7]=0x03, B[10]=0x01`), the panel turns `OFF` immediately while the ACU keeps `S[1] = 0x1C` latched during standby cooldown.

---

## 5. End-to-End Lifecycle & Validation Evidence

### 5.1 How the UI Talks to the ACU and Vice Versa

On the I²C bus, the **UI board is the master** and the **ACU is the slave at `0x48`**. The ACU never initiates an I²C transfer on its own and never transmits a direct "remaining minutes" value—instead, every exchange is driven by UI polls and writes:

* **UI → ACU (commands, polling, and elapsed time):**
  1. **Boot Handshake (`Cmd 0x49` + `Cmd 0x3F`):** On power-on, the UI reads the 40-byte `Node 0x00` identification descriptor (`0x49`) twice, reads boot memory ranges (`0x6012..0x6015`, `0x93D0..0x93D1`, `0x2F1A..0x2F1B`, `0x2F94..0x2F9F`), and resets `0x2F9E..0x2F9F` to `0x0000` via `Cmd 0x20`.
  2. **Configuration & Action Triggers (`Cmd 0x61`, 11 B write):** Whenever the user turns the dial, toggles Child Lock (`B[8]: 0x01 ↔ 0x02`), or changes options (`B[0..5]`), the UI writes `B[0..10]`. Pressing Start/Resume (with door closed), triggering the 10 s Demo Mode dual hold (`B[6] = 0x1E`), or canceling FreshCare+ mid-stage (`B[4]: 0x02→0x01`) transiently sends `B[7] = 0x02`; pressing Pause sends `B[7] = 0x04` (`S[2] → 0x20` in `50 ms`, door unlocks `~2.1 s` later during washes or `+12.48 s` in Demo Mode, or freezes `S[4..5]` during Start Delay); pressing Power Off from Idle/`End` or holding Power 3 s (`3 → 2 → 1`) to abort an active/paused cycle sends `B[7] = 0x03`, `B[6] = 0x01`, and `B[10] = 0x01` (short Power presses during `S[2] != 0x00 && S[2] != 0x1F` only show local `3` / `003` with zero I²C traffic).
  3. **Continuous Polling (`Cmd 0x60` & `Cmd 0x62`, `~0.64 s` cadence):** The UI continuously polls ACU live status (`0x60`) and configuration loopback (`0x62`).
  4. **Elapsed-Minute Counter (`Cmd 0x20`, every `~60.764 s` + `~3–44 ms` post-jump):** While running, the UI runs a free-running `~60.764 s` minute oscillator, suppresses increments whenever `S[1] bit 7` (`TIMER_HOLD`) or `S[1] bit 5` (`FRESHCARE_ACTIVE`) is set (without shifting phase), updates the 7-segment display to `max(1, nominal - elapsed)`, and writes `elapsed` to `0x2F9E..0x2F9F`. During active Start Delay (`S[2] = 0x1E`), `Cmd 0x20` does not tick — the ACU counts down `S[4..5]` directly once per minute.
* **ACU → UI (hardware state, adaptive jumps, and cycle completion):**
  1. **Live State & Phase Signaling (`Cmd 0x60`, 7 B read):** Reports door closed (`S[1] bit 3`), door locked (`S[1] bit 4`), FreshCare+ active (`S[1] bit 5`), timer-hold / Entrapment / rebalance (`S[1] bit 7`), active / Demo Mode (`0x1D`) / Start Delay (`0x1E`) / complete (`0x1F`) / paused (`0x20`) state (`S[2]`), current program-relative phase or paused mode ID (`S[3]`), live Start Delay remaining minutes (`S[4..5]`, `uint16 BE`), and sump NTC temperature (`S[6]`).
  2. **Adaptive Remaining-Time Adjustments (`S[3]` + `Cmd 0x3F 0x2F94..0x2F9F` + `Cmd 0x20`):** When the ACU advances `S[3]`, the UI reads pointer `0x2F1A..0x2F1B` (`→ 0x2F94`) and the 12-byte progress block `0x2F94..0x2F9F` (32-bit `STEP_MASK` at `0x2F94..0x2F97`). Using `(program, step_bitmask)`, the UI immediately jumps the display and writes the adjusted `elapsed` count to `0x2F9E` via `Cmd 0x20` within **`~3–44 ms`** — both **upward** (`0x01FF` → `38→36` for `+2 min` in `+3.4 ms`, `d97f602d`) and **downward** (`0x3FFF` → `48→53` for `-5 min` in `+4.3 ms`, `d97f602d`; `0x000F` → `7→8` for `-1 min` in `+44 ms`, `507bf097`) — while preserving its unbroken `~60.764 s` tick phase.
  3. **FreshCare+ (`S[1] bit 5`), Cycle End (`S[2] = 0x1F`) & Shutdown (`B[10] = 0x01` → `Cmd 0x5F`):** If FreshCare+ (`B[4] = 0x02`) is enabled, the ACU asserts `S[1] bit 5` (`0x18 → 0x38`) at `0:01` with blinking icon; pressing `FreshCare+` (`B[4]: 0x02→0x01`, `B[7]=0x02`) clears `S[1] bit 5` in `~70 ms` and runs a `9.1 s` finishing step (`S[3]=0x14`) before `S[2] = 0x1F` (`End`), door unlock (`S[1] bit 4 = 0`), and 3 chimes. After Power Off (`B[7] = 0x03`, `B[10] = 0x01`), the bus cools down for `~30.5–30.8 s` and terminates with `Cmd 0x5F 01 06` (re-powering immediately after `01 06` emits warm-wake `Cmd 0x5F 01 07` without resetting the active bus).

```mermaid
sequenceDiagram
    participant UI as UI Board (I2C Master / Display)
    participant ACU as ACU Main Board (I2C Slave 0x48)

    Note over UI,ACU: 1. Power-On Handshake & Setup
    UI->>ACU: Cmd 0x49 (Node 0x00, sum8): Identify (2x)
    UI->>ACU: Cmd 0x3F: Read 0x6012..15, 0x93D0..D1, 0x2F1A..1B, 0x2F94..9F
    UI->>ACU: Cmd 0x61 (W): program, temp, spin, options (B[7]=0x01, B[10]=0x02)
    UI->>ACU: Cmd 0x20 (W): 9E 2F 00 00 (reset RAM 0x2F9E = 0)
    UI->>ACU: Cmd 0x61 (W): Start trigger (B[7]=0x02)
    ACU-->>UI: Cmd 0x60 (R): S[1] bit 4=1 (Locked), S[2]=prog, S[3]=0x00

    Note over UI,ACU: 2. Regular Countdown (~60.76 s oscillator, suppressed on S[1] bits 7 or 5)
    loop Every ~60.76 s while running
        UI->>UI: If S[1] bits 7 and 5 are 0 -> elapsed += 1, display = max(1, nominal - elapsed)
        UI->>ACU: Cmd 0x20 (W): 9E 2F 00 [elapsed]
        ACU-->>UI: 5A! (ACK)
    end

    Note over UI,ACU: 3. Bidirectional Adaptive Jump (ACU 32-bit mask -> UI jump + 3..44 ms Cmd 0x20)
    ACU-->>UI: Cmd 0x60 (R): S[3] advances to new phase
    UI->>ACU: Cmd 0x3F (W): 1A 2F 1B 2F -> R: 2F 94 (pointer)
    UI->>ACU: Cmd 0x3F (W): 94 2F 9F 2F (read 12-byte progress block)
    ACU-->>UI: 0x2F94..97 = 32-bit step_mask, 0x2F98 = prog, 0x2F9E..9F = old elapsed
    UI->>UI: Lookup(prog, step_mask) -> jump up or down (keep 60.76 s phase)
    UI->>ACU: +3..44 ms -> Cmd 0x20 (W): 9E 2F 00 [adjusted_elapsed]
    UI->>ACU: Next 60.76 s tick -> Cmd 0x20 (W): 9E 2F 00 [adjusted_elapsed + 1]

    Note over UI,ACU: 4. Optional FreshCare+, Completion, Door Unlock & Power Off
    ACU-->>UI: Cmd 0x60 (R): S[1] bit 5=1 (0x38) -> blinking FreshCare+ at 0:01
    UI->>ACU: Cmd 0x61 (W): FreshCare+ off (B[4]=0x01, B[7]=0x02) -> S[3]=0x14 (9 s)
    ACU-->>UI: Cmd 0x60 (R): S[2]=0x1F, S[3]=prog -> UI shows "End"
    ACU-->>UI: Cmd 0x60 (R): S[1] bit 4=0 -> Red lock OFF + 3 chimes
    UI->>ACU: Cmd 0x61 (W): Power Off (B[7]=0x03, B[10]=0x01)
    Note over UI,ACU: ~30.5-30.8 s standby polling (B[10]=0x01)
    UI->>ACU: Cmd 0x5F (W): 01 06 (final bus sleep)
```

*(Note: Both **downward** and **upward** adaptive jumps are now fully verified in `507bf097` and `d97f602d` — the UI writes the adjusted `elapsed` count [higher for shorter remaining, lower for longer remaining] via `Cmd 0x20` within `3–44 ms` of `Cmd 0x3F` while keeping its unbroken `60.764 s` tick phase, and suppresses ticks whenever `S[1] bit 7` [`TIMER_HOLD`] or `S[1] bit 5` [`FRESHCARE_ACTIVE`] is set.)*

---

### 5.2 Temperature Decoding Evidence and Validation

The local capture `logs/washing-machine-logs_temperature_sweep.txt` contains 14 CRC-valid configuration frames for Synthetics (`B[9] = 0x10`). Their temperature sequence is `0x04 -> 0x03 -> 0x02 -> 0x01 -> 0x06 -> 0x05 -> 0x04`. The operator observed `40 -> 30 -> 20 -> -- -> 60 -> 50 -> 40` on the panel. These observations establish `B[0]` values `0x01` through `0x06`. The Cold selection also appears in a valid `0x61` frame. Both `0x61` and `0x62` configuration frames update this register.

The operator has since validated the temperature sweep on the updated firmware, including `0x07 = 70°C` and `0x08 = 90°C`. These assignments are recorded as operator-confirmed, and unrecognized codes are shown in hexadecimal.

---

### 5.3 Nominal Program Durations & Synthetics Temperature Preview

The firmware's local base-duration table (`compute_nominal_minutes`) uses these operator-supplied preview times (with Rinse and Clean+ adjustments applied on top):

| Program | I²C `B[9]` | Base Duration | Minutes |
|---|---|---|---:|
| Mixed | `0x01` | `1:00` | `60` |
| White | `0x02` | `2:35` | `155` |
| Cotton | `0x03` | `4:15` | `255` |
| ECO 40-60 | `0x04` | `3:50` | `230` |
| Sport | `0x06` | `1:35` | `95` |
| Duvet | `0x07` | `1:30` | `90` |
| Steam Refresh | `0x08` | `0:20` | `20` |
| Spin & Drain | `0x09` | `0:10` | `10` |
| Rinse & Spin | `0x0A` | `0:55` | `55` |
| Rapid 30′ | `0x0B` | `0:30` | `30` |
| 20°C | `0x0C` | `1:50` | `110` |
| Wool | `0x0E` | `1:25` | `85` |
| Delicates | `0x0F` | `1:10` | `70` |
| Synthetics | `0x10` | `2:55` | `175` |

#### Synthetics Preview by Temperature (`logs/washing-machine-logs_temperature_sweep_time.txt`)

Measured on Synthetics (`B[9] = 0x10`) at `1200 RPM` with Rinse, Clean+, FreshCare+, and Start Delay off across 44 CRC-valid configuration responses:

| Temperature | I²C `B[0]` | Panel Preview | Difference from 40°C |
|---|---|---|---|
| Cold | `0x01` | `2:40` | `−15 min` |
| 20°C | `0x02` | `2:45` | `−10 min` |
| 30°C | `0x03` | `2:50` | `−5 min` |
| 40°C | `0x04` | `2:55` | `0 min` |
| 50°C | `0x05` | `3:00` | `+5 min` |
| 60°C | `0x06` | `3:10` | `+15 min` |

#### Mixed Preview by Temperature (`20261122T165837Z-d97f602d`)

Measured on Mixed (`B[9] = 0x01`, `1000 RPM`, options off) with `6 s` video-aligned holds: all four temperatures (`Cold / 0x01`, `20°C / 0x02`, `30°C / 0x03`, `40°C / 0x04`) display an identical **`1:00` (`60 min`)** preview duration (temperature display reverts to time after `~5.8–6.0 s`).

---

### 5.4 Spin Decoding Evidence and Cross-Program Matrix

The Synthetics panel sweep in `logs/washing-machine-logs_spin_sweep.txt` contains 23 CRC-valid configuration responses establishing `B[1]` values `0x01` through `0x08` (`0` to `1200 RPM`). The operator has confirmed that the corrected spin readings match the panel on every program:

| Program | I²C `B[9]` | Panel / ESPHome Sweep | Evidence Provenance |
|---|---|---|---|
| Mixed | `0x01` | Passed | Operator report |
| White | `0x02` | Passed | Operator report |
| Cotton | `0x03` | Passed | Operator report |
| ECO 40-60 | `0x04` | Passed | Operator report |
| Sport | `0x06` | Passed | Operator report |
| Duvet | `0x07` | Passed | Operator report |
| Steam Refresh | `0x08` | Passed | Operator report |
| Spin & Drain | `0x09` | Passed | Operator report & `507bf097` video-synced capture |
| Rinse & Spin | `0x0A` | Passed | Operator report |
| Rapid 30′ | `0x0B` | Passed | Operator report |
| 20°C | `0x0C` | Passed | Operator report |
| Wool | `0x0E` | Passed | Operator report |
| Delicates | `0x0F` | Passed | Operator report |
| Synthetics | `0x10` | Passed | Operator report & packet fixtures |

---

### 5.5 Mixed Run Video Comparison (Historical Reference)

Targeted frames from `photos/washing-machine-logs_program_run.mkv` aligned approximately with the local log clock (no wall clock in frame):

| Video Position | Approximate Local Time | Panel | Recovered `S[3]` Phase |
|---|---|---|---|
| `11:40` | `22:23:41` | Main Wash, `0:29` | `0x04` |
| `15:00` | `22:27:01` | Main Wash, `0:26` | `0x05` |
| `20:38` | `22:32:39` | Main Wash, `0:21` | Log gap |
| `20:39` | `22:32:40` | Rinse, `0:21` | Log gap |
| `20:40` | `22:32:41` | Rinse, `0:21` | Log gap |
| `20:41.5` | `22:32:43` | Rinse, `0:24` | Log gap |
| `32:54` | `22:44:55` | Rinse, `0:14` | `0x0B` |

---

### 5.6 Full Mixed 40 °C + FreshCare+ Validation (`20261122T165837Z-d97f602d`)

An 87-minute (`5,206.2 s`) video-synchronized wet-laundry capture on **Mixed (`0x01`), 40 °C, 1000 RPM, FreshCare+ ON** (`32,291/32,291` CRC OK, `0` bad, `0` overflows, `16,102/16,102` wire transactions decoded, `0` SSE gaps) verified every multi-stage phase, 32-bit `STEP_MASK`, Pause/Resume, rebalance timer hold, bidirectional adaptive jump, and FreshCare+ lifecycle:

| `S[3]` | 32-Bit `STEP_MASK` | Duration | Video Panel Icon | Physical / Protocol Behavior Observed |
|---|---|---:|---|---|
| `0x00` | — | `37.1 s` | Wash | Startup Entrapment (`32.5 s`, `S[1]=0x98 → 0x88 → 0x98`), Pause (`B[7]=0x04` → `S[2]=0x20`) & Resume (`0.74 s` door-relock window `S[1]=0x08, S[2]=0x01`) |
| `0x01`–`0x03` | `0x00000003`..`0x0000000F` | `1 m 16 s` | Wash | Water fill & 6th Sense load sensing (`24 °C`) |
| `0x04`–`0x05` | `0x0000001F`..`0x0000003F` | `35 m 02 s` | Wash | Main Wash with 4× thermostatic heating cycles (`24 → 40 °C`, `+4.75 °C/min` initial ramp) |
| `0x06` | `0x0000007F` | `3 m 07 s` | Wash | Wash water drain (`37 → 36 °C`) |
| `0x07`–`0x08` | `0x000000FF`..`0x000001FF` | `4 m 04 s` | Rinse | Rinse 1 cold fill (`36 → 27 °C`); `0x01FF` triggered **`+2 min` upward jump** (`0:22 → 0:24`, `Cmd 0x20: 38→36` `+3.4 ms` later, phase kept) |
| `0x09` | `0x000003FF` | `3 m 51 s` | Rinse | Rinse 1 drain & interim spin (`22.7 s` `S[1]` bit 7 pulse between tick boundaries) |
| `0x0B`–`0x0C` | `0x00000FFF`..`0x00001FFF` | `3 m 50 s` | Rinse | Rinse 2 cold fill (`29 → 25 °C`, skipped `0x0A`) and drain |
| `0x0D` | `0x00003FFF` | `10 m 52 s` | Spin | Final Spin (`1000 RPM`); `0x3FFF` triggered **`-5 min` downward jump** (`0:12 → 0:07`, `Cmd 0x20: 48→53` `+4.3 ms` later, phase kept), followed by **`4 m 55 s` rebalance hold** (`S[1]=0x98`, 5 consecutive ticks suppressed at `0:06`, next tick `364.53 s = 6.000 × 60.764 s`, `0.00 s` phase error) |
| `0x0E` | `0x00007FFF` | `1.3 s` | Spin | Final Spin coast down (`0:01`) |
| `0x0F`–`0x12` | `0x0000FFFF`..`0x0007FFFF` | `20 m 24 s` | FreshCare+ (blinking) | `S[1]` asserted **`0x38` (`bit 5 = 1`)** at `0:01`, `Cmd 0x20` frozen at `59`, `STEP_MASK` marched into upper 16 bits (`0x0001FFFF` → `0x0007FFFF`). Short Power presses displayed local **`003`** with zero I²C traffic. |
| `0x14` | `0x0017FFFF` | `9.1 s` | Spin | Pressing `FreshCare+` (`B[4]: 02→01`, `B[7]=02`) cleared `S[1]` bit 5 (`0x38→0x18`) in `70 ms`, skipped `0x13` (bit 19), wrote `Cmd 0x20 = 60`, and finished into `S[2]=0x1F` (`End`) + door unlock + 3 chimes. |

---

### 5.7 Dry Flows A2–A4 Validation (`20261127T194556Z-40b62986`)

A `221 s` video-synchronized dry session on **Spin & Drain (`0x09`)** (`+1,483` CRC-OK frames, `0` bad, `0` overflows, `ACU Firmware Version = 35.01.10`) verified `Start Delay` (`B[5]` & `S[4..5]`), `Key Lock` (`B[8]`), active Start Delay (`S[2] = 0x1E`), and Paused Start Delay (`S[2] = 0x20`):

| Flow | Event / Control Action | Observed Wire Frames & Panel Video | Verified Conclusion |
|---|---|---|---|
| **Boot** | Auto Power ON (`+6.20 s`) | `Cmd 0x49` → `35.01.10`; `Cmd 0x3F 94 2F 9F 2F` → `FF FF 00 30 01 00 00 00 00 00 00 3B` | ACU persists the last completed 12-byte progress block (`0x0030FFFF`, Mixed, `echo=59`) across power-off. |
| **A2** | 35 automated `Start Delay` (`GPIO23`) taps | `B[5]`: `01h → 02h..15h → 16h..23h → 01h`; `S[4..5]`: `0000h → 001Eh..0258h → 0294h..05A0h → 0000h`; video showed `0:30..10:00`, `11h..24h`, wrap to Off | Confirmed all 35 `B[5]` values **and** proved `S[4..5]` is `uint16 BE` **`START_DELAY_MIN`** (`0..1440 min`), overturning the old unverified fault guess. |
| **A3** | `Child Lock Toggle (3s Hold)` ON → locked `Spin Speed` tap → 3s hold OFF | `+89.92 s`: `B[8] = 01h → 02h` (Key icon ON); `+92.39 s`: beep + **zero** I²C frames; `+99.03 s`: `B[8] = 02h → 01h` (Key icon OFF) | **`B[8]` is `KEY_LOCK`** (`01h` Unlocked, `02h` Locked); all 11/11 bytes of `Cmd 0x61`/`0x62` are now decoded. |
| **A4** | Set `0:30` (`B[5]=02h`) → `Start Pause` → wait `75 s` → `Start Pause` → short `Power Toggle` | `+103.55 s`: `S[2] = 1Eh`, `S[1] = 08h` (unlocked), `S[4..5] = 001Eh` (`0:30`); `+163.35 s` (`+59.80 s`): `S[4..5] = 001Dh` (`0:29`), zero `Cmd 0x20`; `+178.64 s`: `B[7]=04h` → `S[2]=20h` (blinking `0:29`); `+184.57 s`: short Power flashed **`3`** with zero I²C | **`S[2] = 1Eh`** = Start Delay Active (ACU decrements `S[4..5]` every `60 s`); **`S[2] = 20h`** pauses Start Delay; local `3`-second hold-to-cancel applies to Paused Start Delay too. |

### 5.8 Hands-Free Flows A3–A5 & Demo Mode Validation (`20261128T164412Z-13974f7d`)

A `275.2 s` 100% hands-free video-synchronized capture on **Spin & Drain (`0x09`)** (`ok=1,991`, `bad=0`, `ovf=0`, `maxq=216/2048`, `scl_min=17.7 µs`, `1,755` direct + `6` shifted CRC-OK frames, `ACU FW = 35.01.10`) resolved 3-second Power Hold Cancel (`B[7] = 0x03`), warm-wake `Cmd 0x5F 01 07`, stale `S[4..5]` warm-wake retention, and full Demo Mode (`dOn` / `dOF`):

| Flow | Event / Control Action | Observed Wire Frames (`before XOR after`) & Panel Video | Verified Conclusion |
|---|---|---|---|
| **A3** | `Child Lock Toggle (3s Hold)` ON → locked tap → OFF | `B[8] = 01h → 02h` (`xor=03`) at `+6.24 s`, zero I²C on locked `Spin Speed` tap (`+9.16 s`), `B[8] = 02h → 01h` at `+15.86 s` | Independently reproduced Key Lock (`B[8]`) with `100%` match to `40b62986`. |
| **A4** | Active `0:30` Start Delay (`S[2]=1Eh`) → tick `0:29` → Pause (`S[2]=20h`) → `Cancel Cycle (3s Power Hold)` → `30.98 s` cooldown | `+114.98 s`: `0x61` wrote `B[6]: 0A→01 (xor=0B), B[7]: 01→03 (xor=02), B[10]: 02→01 (xor=03)`; `+145.96 s` (`+30.98 s`): **`Cmd 0x5F 01 06`** (`CRC 70 EE`) | **`B[7] = 03h`** is confirmed for 3 s Power Hold Cancel/Abort (after local `3 → 2 → 1` countdown) into `31 s` standby cooldown. |
| **Warm Wake** | Immediate Power ON `2.07 s` after `Cmd 0x5F 01 06` (`+148.03 s`) | `+148.83 s`: `0x60` still reported stale `S[5] = 1Dh` (`29 min`) while `B[5] = 01h` (`Off`) until `+149.30 s`; `+149.37 s`: **`Cmd 0x5F 01 07`** (`CRC 60 CF`) while bus stayed ON (`B[10]=02h`) | Discovered warm-wake **`Cmd 0x5F 01 07`** (must NOT trigger standby reset) and ACU stale `S[4..5]` warm-wake retention (gate on `B[5] > 01h \|\| S[2] == 1Eh`). |
| **A5 Enter** | `Demo Mode Dual Hold (10s)` (`+151.14–161.64 s`) | `+161.42 s`: `0x61` wrote **`B[6]: 01→1E (xor=1F), B[7]: 01→02 (xor=03), B[10]: 01→02 (xor=03)`** (knob `B[9]` stayed `09h`); `+161.53 s`: **`S[2] = 1Dh`**; `+162.34 s` (`+0.81 s`): **`S[1] = 18h`** (locked directly, no Entrapment `bit 7`); video showed **`dOn`** + Wash + red Lock icon, then `0:10`, silent on piezo | **`S[2] = 1Dh`** = Demo Mode Active (auto-starts on 10 s hold); upgrades **`B[6]` to `ACU_SLOT = S[2] + 1`** (`1Eh` independent of knob `B[9]`); contiguous special `S[2]` block `1Dh..20h` complete. |
| **A5 Pause/Cancel** | `Start/Pause` (`+163.93 s` & `+208.95 s`), then `Cancel Cycle (3s Power Hold)` (`+223.85 s`) | `+163.98 s`: `B[7]=04h` → **`S[2]=20h, S[3]=1Dh`** (door unlocked `+12.48 s` later at `+176.46 s`); `+208.95 s`: resumed `S[2]=1Dh`; `+227.16 s`: video caught `1`, `0x61` wrote `B[6]: 1E→01, B[7]: 01→03, B[10]: 02→01` | Proves **universal `S[2]=20h` (`Paused`) rule**: `S[3]` always stores the paused program/mode ID (`01h` Mixed, `09h` Spin & Drain, `1Dh` Demo Mode). Second reproduction of `B[7]=03h` 3 s hold abort. |
| **A5 Exit** | `Demo Mode Exit Hold (3.5s)` (`+228.70–232.35 s`) → Power ON → Power OFF | Video flashed **`dOF`** (`+232.3–233.5 s`) with **zero I²C traffic** (UI-local) and silent piezo; `+235.71 s` booted cleanly into normal `0:10` Spin & Drain (`B[6]=0Ah, S[2]=00h, S[3]=09h`); `+271.24 s`: final `Cmd 0x5F 01 06` | Hands-free automated Demo Mode entry (`dOn`) and exit (`dOF`) verified end-to-end; `dOF` clear is 100% UI-local. |

### 5.9 Live Fix Verification & Continuous Demo Mode Validation (`20261128T172744Z-32e77399`)

A `260.8 s` hands-free video-synchronized capture (`ok=1,918`, `bad=0`, `ovf=0`, `maxq=216/2048`, `scl_min=17.3 µs`, `1,631` direct + `14` shifted CRC-OK frames) validated all three firmware fixes from `13974f7d` live (zero standby dip on warm-wake `Cmd 0x5F 01 07` at `+137.82 s`, zero ghost `29 min` blip on stale `S[5]=1Dh` at `+137.16 s`, and clean `Demo Mode` / `Paused (Demo Mode)` live entity decoding) and uncovered three additional behaviors:

| Observation | Timestamp & Wire Frame (`before XOR after`) | Synchronized Panel Video & Conclusion |
|---|---|---|
| **`Cmd 0x3F` Demo Mode Persistence** | `+5.88 s` boot: `0x3F L12 = 00 01 00 00 1D 00 00 00 00 00 00 00` (`STEP_MASK=0x00000001`, `PROG_ID=0x1D`) | ACU persists Demo Mode (`0x1D`) into RAM `0x2F94..0x2F9F` across power-off, while the UI intentionally omits `0x3F` polls during live Demo Mode phase steps. |
| **Demo Mode `30 s` Phase Step (`Wash → Rinse`)** | `+150.32 s` (`S[2]=1Dh, S[3]=00h`) → **`+180.36 s` (`+30.04 s`)**: `S[3]: 00→01 (xor=01)`; Pause `+197.74 s` (`S[2]=20h, S[3]=1Dh`) → Resume `+203.82 s` (`S[2]=1Dh, S[3]=01h`) | Video switched top phase icon from **Wash (`🧺`)** to **Rinse (`🚿`)** right at `+30 s` while alternating `dOn` ↔ `0:10`; Resume restored `S[3]=01h` (Rinse). |
| **Post-Abort `12.12 s` Door-Lock Cooldown** | Abort at `+216.02 s` (`S[2]: 1D→00, B[10]: 02→01`), normal boot at `+224.46 s` (`S[1]=18h, S[2]=00h, S[3]=09h`) → unlock at **`+228.14 s`** (`S[1]: 18→08, xor=10`) | Video showed red Lock icon still ON across `dOF` (`v=218.5 s`) and into normal `0:10` Idle (`v=224.0 s`), clearing at `v=227.0 s`. Proved firmware `active` checks must require **`S[2] != 0x00`** alongside `S[1] bit 4`. |

### 5.10 Flow C0 — Live `h2o` (No Water) Warning Validation (`20261128T175721Z-3bed8f02`)

A `208.7 s` hands-free dry capture on **Mixed (`0x01`)** with the cold-water tap closed (`ok=1,371`, `bad=0`, `ovf=0`, `maxq=192/2048`, `scl_min=17.9 µs`, `1,302` direct + `1` shifted-3 CRC-OK frames, `0` unrecovered lines, `ACU FW = 35.01.10`) verified the exact wire encoding of Whirlpool's recoverable `h2o` warning:

| Phase / Event | Timestamp & Wire Frame (`before XOR after`) | Synchronized Panel Video & Verified Conclusion |
|---|---|---|
| **Boot `0x3F` Persistence** | `+5.61 s`: `0x3F L12 = 00 03 00 00 1D 00 00 00 00 00 00 00` (`STEP_MASK=0x0003`, `PROG_ID=0x1D`) | Confirmed Demo Mode accumulates `STEP_MASK` bits across Wash (`0x0001`) → Rinse (`0x0003`) in ACU RAM `0x2F94..0x2F9F`. |
| **Entrapment & Dry Fill Retries** | `+13.30–47.19 s`: Entrapment (`98h→88h→18h`); `+49.76 s`: `S[3]: 00→01`, `0x3F` `0x0003 (P01)`; `+74.53 s` & `+134.78 s`: `Cmd 0x20` ticks `1` (`0:59`) & `2` (`0:58`) | Matches normal `Mixed` fill start cleanly (`v=77s` `0:59`, `v=135s` `0:58`) across `94.08 s` of 3 dry fill retries. |
| **`h2o` Warning Onset** | **`+143.84 s`:** `S=[85 18 01 01 00 00 17]` → **`S=[85 1C 20 01 00 00 17]`** (`S[1]: 18→1C, xor=04`; `S[2]: 01→20, xor=21`); `S[4..5]=0000h`, zero extra `0x3F`/aux cmds | Video (`v=143–160 s`) confirms **`h2o`** flashing + **red crossed-faucet icon** ON + red Door Lock ON; piezo logged exact **`5.06 s` beep cadence** (`143.85`, `148.45`, `153.50`, `158.56`, `163.65`, `168.69 s`). **Proves `S[1] bit 2` (`0x04`) = `NO_WATER_H2O`.** |
| **3 s Hold Cancel & Standby Latch** | `+172.04 s`: `B[6]: 02→01, B[7]: 01→03, B[10]: 02→01`; `+172.15–209.98 s`: `S=[85 1C 00 00 00 00 17]` (`+37.8 s` without `Cmd 0x5F`) | Video showed `3 → 2 → OFF` (`v=168–171.5 s`, red No Water icon cleared immediately) while red Door Lock stayed ON through `v=207.5 s` (deferring `Cmd 0x5F` sleep). Proves ACU latches `S[1] bit 2` across standby — decoders must gate `No Water` on `!standby && S[2] != 0x00`. |

### 5.11 Session D — Official Autotest (Service Mode) Validation (`20261130T145600Z-279da929`)

An `816.4 s` (`13 m 36 s`) video-synchronized capture on an empty cold drum (`+5,712` CRC-OK frames: `12,609 → 18,321`, `bad=0`, `ovf=0`, `maxq=449/2048`, `scl_min=17.6 µs`, `5,013` direct + `19` shifted CRC-OK frames, `0` unrecovered lines, `0` SSE gaps, `ACU FW = 35.01.10`) verified Autotest entry (`S[2]=0x1C, B[6]=0x1D`), the complete `18:88` physical LED layout, stored Last Fault memory reads (`0x3194` & `0x27F0` advertised by `Cmd 0x49 +26..+29`), `Cmd 0x5F 01 04`, and the full 10-minute actuator run:

| Phase / Event | Timestamp & Wire Frame (`before XOR after`) | Synchronized Panel Video & Verified Conclusion |
|---|---|---|
| **Try #1 Timeout & Unlock-Gated Sleep** | `+33.79→+43.21 s` (`9.42 s` pause on `Synthetics`) → normal `B[6]=11h, S[2]=10h, S[1]=98h`; `+50.32 s` 3 s abort (`B[7]=03h`); `+58.33 s` unlock (`S[1]: 18→08`); **`+89.06 s` (`+30.73 s` post-unlock): `Cmd 0x5F 01 06`** | Proves the `~30.8 s` `Cmd 0x5F 01 06` sleep timer starts **after** IMP door unlock (`+58.33 + 30.73 = +89.06 s`), explaining why standby sleep was deferred in `3bed8f02`. |
| **Try #2 Warm Wake & Autotest Entry** | `+97.39 s`: `Cmd 0x5F 01 07` warm wake; `+110.84 s`: `Synthetics` (`B[9]=10h`); **`+111.412 s` (`+0.57 s`):** `0x61` wrote **`B[6]: 11→1D (xor=0C), B[7]: 01→02`**; `+111.609 s`: **`S[2]: 00→1C (xor=1C), S[3]=00h, S[0]=85h`**; `+112.372 s`: **`S[1]: 08→18 (xor=10)`** (no Entrapment `bit 7`) | **Proves `S[2] = 0x1C` = Autotest (`B[6] = 0x1D = S[2] + 1`)**, completing contiguous special `S[2]` block `0x1C..0x20`, and confirms Service Mode skips Entrapment (`bit 7 = 0`). Video (`v=109.7 s`) captured the **`18:88` all-LED lamp test**, verifying all physical glass icon positions (far-left red `Call Service` wrench + `Water Filter` grid; top-row `Wash`/`Rinse`/`Spin`/`Door Lock`/`No Water`/`FreshCare+`; right-side `Key Lock`/`°C`/`Start Delay`; bottom `Intensive Rinse` + `Clean+` bars). |
| **Pre-Check & Stored Last Fault (`🔧 F20`)** | `+114.31 s` (`S[3]=01h`, `0x3F MASK=0x0003 PROG=1Ch`) → `+119.49 s` (`S[3]=02h`, `MASK=0x0007`) → **`+120.166 s`: `S[3]: 02→04 (xor=06)` (`MASK=0x0017`)** → **`+120.217 s`: `0x3F 94 31 94 31 → 0x14`**, **`+120.219 s`: `0x3F F0 27 F0 27 → 0x00`**, **`+120.220 s`: `Cmd 0x5F 01 04` (`CRC 50 AC`)** | Video (`v=119.0–139.0 s`) displayed **red `Call Service` wrench (`🔧`) + `F20`** for **`20.06 s`** (`+120.22→+140.28 s`) while `S[1]` stayed `0x18` and `S[4..5]=0000h`. **Proves ACU RAM `0x3194` = Stored Last Fault (`0x14 = 20 → F20`)**, **`Cmd 0x49 ID[26..29]` = `[0x3194, 0x27F0]` pointer table**, red wrench is lit UI-locally from `0x3194`, and `Cmd 0x5F 01 04` is a service signal (must not trigger standby). |
| **10-Min Actuator Test, Heater Ramp & `End`** | `+140.28→+149.33 s`: `S[3]` restarted `04→00→01→02→03` (zero `0x3F` polls, panel back to `At`); held `S[3]=03h` for `570.45 s` (`9 m 30 s`) while `S[6]` heated **`23→28 °C` (`17h→1Ch`, `+189.6..+227.9 s`)** then cooled `28→24 °C`; `Cmd 0x20` ticked `1..10` every **`60.742 s`**; **`+719.78 s`: `S[2]: 1C→1F, S[3]: 03→1C`**; `+721.74 s`: unlock (`S[1]: 18→08`) + 3 chimes | Confirms `Cmd 0x20` runs its unbroken `~60.75 s` tick oscillator even while display shows static `At`, confirms heater + NTC ramp live, and proves `S[2]=1Fh` (`End`) stores completed mode ID `S[3]=1Ch` on Service completion too. |

---

## 6. Current Status, Remaining Unknowns & Next Steps

### 6.1 Verified Protocol Coverage

All 11 bytes of `Cmd 0x61`/`0x62` (`B[0..10]`, including `B[5]` 35/35 Start Delay, `B[6]` authoritative `ACU_SLOT = S[2] + 1` including `0x1D` Autotest & `0x1E` Demo Mode, `B[7]` 4/4 actions including 3 s Power Hold Cancel `0x03`, and `B[8]` Key Lock), all 7 bytes of `Cmd 0x60` (`S[0..6]`, including `S[1]` bits `2/3/4/5/7` with `NO_WATER_H2O`, the complete 5-code special `S[2]` block `0x1C` Autotest / `0x1D` Demo Mode / `0x1E` Start Delay / `0x1F` Complete / `0x20` Paused, universal `S[3]` paused/complete-ID rule, Autotest `S[3]` & Demo Mode `S[3]` steps, and `S[4..5]` `START_DELAY_MIN`), FreshCare+, all three `Cmd 0x5F` commands (`01 04` Autotest service signal, `01 06` unlock-gated cold sleep, `01 07` warm wake), boot identification (`Cmd 0x49` `sum8`, `FW2` `+03..+05`, `0x6000` `+08..+09`, and Last-Fault RAM pointers `0x3194`/`0x27F0` at `+26..+29`), `Cmd 0x3F` 32-bit `STEP_MASK` + `0x3194`/`0x27F0` Last Fault reads, bidirectional `6th Sense` jumps (`Cmd 0x3F` + `Cmd 0x20`), and multi-stage `Mixed` `S[3]` phases (`0x00..0x14`) are verified across 7 video-synchronized captures (`507bf097`, `d97f602d`, `40b62986`, `13974f7d`, `32e77399`, `3bed8f02`, `279da929`) at `100%` CRC-OK (`0` bad CRCs, `0` overflows).

### 6.2 Complete Inventory of Remaining Unknowns (Bits, Bytes & Commands)

| Command | Byte / Bit / Range | Observed So Far | Unverified / Open Question |
|---|---|---|---|
| **`0x60`** | `S[0]` (`BASE_MODE`) | `00h`, `01h`, `85h` (unchanged in Autotest) | Individual bit meanings inside `0x85`, and whether **live hard faults (`F01–F19`)** alter `S[0]`. |
| **`0x60`** | `S[1]` bits `6`, `1`, `0` (`0x40`, `0x02`, `0x01`) | Always `0` (`OR = 0xBC`; `5/8` bits verified) | 3 unused flag bits — candidates awaiting live capture include `Water Filter Clogged` or live mid-cycle `Call Service` / hard-fault alert flag (Autotest Last Fault lit the wrench UI-locally from `0x3194` without setting `S[1]`). |
| **`0x60`** | `S[2]` (`RUN_STATE`) | `00h`, `01h..10h`, `1Ch..20h` | Gaps `11h..1Bh` and `21h..FFh` — whether **live hard faults (`F01–F19`)** use a dedicated `S[2]` fault state (prompting a `Cmd 0x3F 0x3194` read). |
| **`0x60`** | `S[3]` (`SUB_PHASE`) | `Mixed` (`00h..14h`), `Spin & Drain` (`00h..04h`), `Rinse & Spin` (`00h..04h`), `Autotest` (`00h..04h`), `Demo` (`00h..01h`) | Demo Mode steps `>= 02h` (`>45 s`); per-program `S[3]` phase ladders for the other 11 programs (plus `White 90 °C` Prewash). |
| **`0x61`/`0x62`** | `B[6]`, `B[7]`, `B[8]`, `B[10]` | `B[6]=00h..11h,1Dh,1Eh`; `B[7]=01h..04h`; `B[8],B[10]=01h..02h` | Whether `White 90 °C` Prewash changes `B[6]`/`B[8]`; whether `B[7] >= 05h` or `B[10] >= 03h` exist in live Fault modes. |
| **`0x3F`** | `0x27F0` (`L=1`), `P[5..9]` (`0x2F99..0x2F9D`), `STEP_MASK[31:21]` | `0x27F0 = 00h` (read `+2 ms` after `0x3194 = 14h`); `P[5..9] = 00..00` | Exact meaning of `0x27F0` (strong candidate: **Last Fault Sub-Code** — *Unverified / Open* until non-zero seen) and the 5 zero bytes `P[5..9]`. |
| **`0x3F`** (Boot) | `0x6012..15` (`19 E8 00 60`), `0x93D0..D1` (`E2 C0`) | Static `6` bytes | Exact field meanings (static per ACU board/setting file — invariant on a single machine). |
| **`0x49`** (Node `0x00`) | `ID[0..39]` (31 of 40 bytes unconfirmed) | Static (`+03..05` `FW2`, `+08..09` `0x6000`, **`+26..27` `0x3194`**, **`+28..29` `0x27F0`** verified) | Remaining 31 static descriptor bytes (fixed per ACU board/firmware; requires a second WINDY unit or RX130 dump to decode). |
| **`0x5F`** & **`0x20`** | `PWR_CMD[1:0]` & `RAM_ADDR[15:0]` | `0x5F`: `01 04`, `01 06`, `01 07`; `0x20`: `0x2F9E` only | Exact ACU side effect of `0x5F 01 04` (ack vs. clear fault memory) and whether other `0x5F` sub-commands or non-`0x2F9E` `0x20` writes exist during live hard faults / 15-min auto-off. |

### 6.3 Prioritized Next Steps

1. **Flash & Verify Updated Firmware + Home Assistant Panel Card & Anomaly Automation:**
   * Flash [washer-smart-module.yaml](file:///F:/Projects/Whirpool%20Washing%20Machine/firmware/washer-smart-module.yaml) (including verified `S[2] = 0x1C` `Autotest / Service` mode decoding, `Cmd 0x3F 0x3194`/`0x27F0` `Last Stored Fault` decoding, `Unverified Alert Flag`, and the zero-spam **`Protocol Anomaly Latch`** sensor + one-shot `ESP_LOGW("i2c_anomaly", ...)`).
   * Add the drop-in Home Assistant automation in [anomaly-automation-example.yaml](file:///F:/Projects/Whirpool%20Washing%20Machine/homeassistant/anomaly-automation-example.yaml) so any unseen bit, byte, RAM range, or command opcode during normal washes pins a persistent notification with the full machine-state snapshot (and optional 2-shot `camera.snapshot` of the front panel) without continuous log dumping. Clear the latch via `Reset I2C Diagnostics` after reviewing.
2. **`Flow A1` — Idle 14-Program & Option Preview Sweep (~3.5 min, 0 water):**
   * Manual dial & option sweep (`session.py --record-video`) capturing exact panel preview durations for the remaining 12 programs × temperatures, exact `Intensive Rinse` / `Clean+` minute deltas (for `compute_nominal_minutes()`), and `White 90 °C` Prewash check.
3. **`Session B` — Dry `Spin & Drain` Edge Cases (~2.5 min, 0 water) & Misc Runtime Checks:**
   * Mid-cycle **Pause → Unlock → Door Open/Close → Resume** (verify whether Entrapment `S[1] bit 7` repeats), **mid-cycle 3 s Power Hold Cancel** on an active spin, **`h2o` recovery** (`open tap → Start/Pause` clearing `S[1] bit 2`), **`Start Delay` `0:00 → Auto-Start`** (`B[5]` auto-clear check), and **15-minute auto-power-off** (`B[7]`/`Cmd 0x5F` check).
4. **Live Mid-Cycle ACU Hard Faults (`F01–F11`, `F13–F19`, `F20`) & `Water Filter Clogged` (Passive / Natural Observation Only):**
   * All 68 official Arcadia & WINDY `(F01–F19, Sub-Code)` entries remain documented in [Table 4-9](#table-4-9-official-arcadia--windy-fault-f01f19-and-hex-sub-code-reference-table). Firmware now passively catches and latches any unseen `S[0]`/`S[1] & 0x43`/`S[2]`/`S[4..5]` (outside Start Delay), unseen `B[6..10]`, non-`0x2F9E` `Cmd 0x20`, non-zero `Cmd 0x3F P[5..9]`, unseen `Cmd 0x3F` range or non-Autotest `0x3194`/`0x27F0` fault read, unseen `Cmd 0x5F`, or new command opcode — cross-referenced against Home Assistant state/history (and optional panel photos) without wiring speculative alarms into `Fault Active`.
