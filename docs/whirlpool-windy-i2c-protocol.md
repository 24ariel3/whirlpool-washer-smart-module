# Whirlpool / Indesit WINDY Platform I²C Protocol Specification

## 1. Overview & Physical Bus Architecture

This specification defines the inter-board I²C protocol used between the **User Interface (UI) board** (I²C Master, NXP/Freescale `MCF51AG96` microcontroller) and the **Main Appliance Control Unit (ACU)** (I²C Slave at 7-bit address `0x48`, Renesas `RX130` microcontroller) on Whirlpool / Indesit WINDY platform washing machines (tested on the 8 kg Inverter model `FFB 8248 BV IL`).

* **Bus Topology:** Single-master (`UI`) / single-slave (`ACU @ 0x48`, 8-bit addresses `0x90` write / `0x91` read). The ACU never initiates an I²C transfer autonomously; every exchange is driven by UI polls or writes.
* **Bus Timing & Electrical Characteristics:**
  * **Clock Rate:** `~47 kHz` (`t_HI ≈ 10.84 µs` median, `t_LO ≈ 10.14 µs` median).
  * **Slave Clock Stretching:** The ACU performs inter-byte clock stretching up to `~1.89 ms`.
  * **Falling-Edge Signal Integrity Quirk:** `~23–32%` of `SCL` falling edges exhibit a brief `~0.16 µs` LOW dip followed by a `0.34–1.50 µs` HIGH bounce (`0` pulses in `1.5–4.0 µs`; `100%` of valid `SCL` clock pulses exceed `4 µs`). Passive sniffers should apply a `~2 µs` `SCL` glitch filter.
  * **Powered-Off Bus State:** Both `SCL` and `SDA` rest LOW (`0, 0`) when the UI power rail is off, and idle HIGH (`1, 1`) while powered ON.

### Table 1-1. Tested Hardware & Firmware Reference

| Component | Model / Platform | Part Numbers | Firmware | Bus Role |
|---|---|---|---|---|
| **Appliance** | Whirlpool `FFB 8248 BV IL` (8 kg Inverter) | `Ind.C. 7599 9158 7112`<br>`Prod.N. 859991587110` (12NC `859991587112`) | — | Host washing machine ([Quick Guide (EN)](./reference/whirlpool-ffb-8248-bv-il-quick-guide-en.pdf) · [Product Fiche](./reference/whirlpool-ffb-8248-bv-il-product-fiche-en.pdf)) |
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
| `0:1` | `SYNC[1:0]` | `0xA5 0xEE` | Fixed two-byte frame synchronization header on every request and response. On `0x48(R)` reads, the ACU always prefixes a `0x5A` ACK byte immediately before `0xA5 0xEE` (or sends `0x5A!` alone on write-ACK transactions). |
| `2` | `NODE` | `0x00`, `0x01` | Protocol checksum / channel-format selector.<br>`0x00` : Legacy 8-bit `SUM8` checksum channel (used by startup `Cmd 0x49` identification).<br>`0x01` : 16-bit `CRC-16/CCITT-FALSE` control & telemetry channel (enabled once `Cmd 0x49` handshake completes; bit 1 `0x02` is rejected on ACU requests). |
| `3` | `CMD` | `uint8` | Command / register opcode (see Table 3-1). |
| `4` | `LEN` | `uint8` | Number of bytes in `PAYLOAD[0..LEN-1]` (excludes header and checksum). |
| `5..5+L-1` | `PAYLOAD` | `LEN` bytes | Command-specific request parameters or response register bytes. |
| Tail | `CRC[15:0]` / `SUM8` | `uint16 BE` / `uint8` | **Node `0x01` (`CRC-16/CCITT-FALSE`):** `poly = 0x1021`, `init = 0xFFFF`, big-endian over bytes `0 .. 5+LEN-1` (`crc16_ccitt(full_frame) == 0`).<br>**Node `0x00` (`SUM8`):** `sum(bytes[0 .. 5+LEN-1]) & 0xFF` (`0x0D` on 7 B request, `0x13` on 46 B reply). |

---

## 3. Command Map Summary

### Table 3-1. WINDY I²C Command Map (Slave Address `0x48`)

| Node | Cmd | Name | Direction | Req `LEN` | Rsp `LEN` | Checksum | Cadence / Trigger | Section |
|---|---|---|---|---:|---:|---|---|---|
| `0x01` | **`0x60`** | **Live Machine State** | UI → ACU → UI (`R`) | `0x01` (`0x07`) | `0x07` | `CRC-16` | Continuous poll (`~0.64 s`) | [4.1](#41-command-0x60--live-machine-state-register-node-0x01-len--0x07) |
| `0x01` | **`0x61`** | **Configuration & Action Write** | UI → ACU (`W`) | `0x0B` | `5A!` ACK | `CRC-16` | On dial/option change, Start/Resume (`B[7]=0x02`), Power Off/Abort (`B[7]=0x03`), Pause (`B[7]=0x04`) | [4.2](#42-command-0x61--0x62--configuration--menu-register-node-0x01-len--0x0b) |
| `0x01` | **`0x62`** | **Configuration Loopback Read** | UI → ACU → UI (`R`) | `0x01` (`0x0B`) | `0x0B` | `CRC-16` | Continuous poll (`~0.64 s`, `~47 ms` after `0x60`) | [4.2](#42-command-0x61--0x62--configuration--menu-register-node-0x01-len--0x0b) |
| `0x01` | **`0x20`** | **ACU RAM Write (Elapsed Timer)** | UI → ACU (`W`) | `0x04` | `5A!` ACK | `CRC-16` | Pre-start reset (`0`), every `~60.76 s` while running (suppressed on `S[1]` bits `7`/`5`), and `~3–44 ms` after `0x3F` jumps | [4.3](#43-command-0x20--acu-ram-write--elapsed-minute-register-node-0x01-len--0x04) |
| `0x01` | **`0x3F`** | **ACU Memory Range Read** | UI → ACU → UI (`R`) | `0x04` | `END-START+1` (`1/2/4/12`) | `CRC-16` | Boot (`0x6012`, `0x93D0`, `0x2F1A`, `0x2F94`), every `S[3]` phase transition, and Autotest `S[3]=0x04` (`0x3194`, `0x27F0`) | [4.4](#44-command-0x3f--acu-memory-range-read--progress-block-node-0x01) |
| `0x00` | **`0x49`** | **Startup Identification** | UI → ACU → UI (`R`) | `0x01` (`0x30`) | `0x28` (`40 B`) | `SUM8` | Power-on handshake (`2×` back-to-back) | [4.5](#45-command-0x49--startup-identification-descriptor-node-0x00-len--0x28) |
| `0x01` | **`0x5F`** | **Power-Down, Warm-Wake & Service Signal** | UI → ACU (`W`) | `0x02` (`01 04` / `01 06` / `01 07`) | `5A!` ACK | `CRC-16` | `01 04`: Autotest `S[3]=0x04` service signal; `01 06`: `~30.8 s` after Power Off + door unlock before bus silence; `01 07`: warm wake / sleep-cancel | [4.6](#46-command-0x5f--power-down-warm-wake--service-signaling-node-0x01-len--0x02) |

---

## 4. Detailed Command & Register Field Descriptions

> **LEGEND (used across all register figures and tables below):**  
> `R/W` = Read/Write (`UI` writes via `0x61` / `0x20`, reads via `0x62` / `0x3F`); `R` = Read-only (`ACU → UI`); `W` = Write-only (`UI → ACU`); `-n` = observed value after boot / idle reset; `h` = hexadecimal; `b` = binary.

---

### 4.1 Command `0x60` — Live Machine State Register (`Node 0x01`, `LEN = 0x07`)

Polled continuously by the UI board (`~0.64 s` cadence) during boot, menu navigation, running cycles, `End`, and the post-power-off cooldown.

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
| `7` | `TIMER_HOLD` | `R` | `0b` | **UI countdown tick suppression / sensing & rebalance hold flag**<br>Set by the ACU during the startup **Entrapment / Sensing Routine** (`~32.5 s`: lock, `0.5 s` motor pulse, `~6.5 s` unlock, relock), brief mid-rinse checks, and **Final Spin load rebalancing**. Whenever the UI's free-running `~60.76 s` tick fires while `bit 7 == 1`, the UI **suppresses** the `Cmd 0x20` increment and holds the displayed remaining time steady (keeping its `60.76 s` phase intact).<br>`0b` : Normal countdown active<br>`1b` : Sensing / Entrapment / Rebalance active — suppress `Cmd 0x20` minute ticks |
| `6` | `RESERVED` | `R` | `0b` | *Unverified / Open* — always `0b` across all verified captures. |
| `5` | `FRESHCARE_ACTIVE` | `R` | `0b` | **Post-wash FreshCare+ tumbling/steam active**<br>Asserts (`0x18 → 0x38`) once washing finishes when `FreshCare+` (`B[4] = 0x02`) is enabled; display shows `0:01` with blinking FreshCare+ icon while `S[2]` stays at `<prog_id>` and `Cmd 0x20` freezes at `nominal - 1`. Clears (`0x38 → 0x18`) within `~70 ms` when the user cancels FreshCare+ (`B[4]: 0x02 → 0x01`, `B[7] = 0x02`), triggering a short finishing step (`S[3] = 0x14`) → `End` (`S[2] = 0x1F`).<br>`0b` : Not in post-wash FreshCare+ phase<br>`1b` : FreshCare+ active (suppresses `Cmd 0x20` ticks) |
| `4` | `DOOR_LOCKED` | `R` | `0b` | **Door interlock status (electromagnetic latching IMP lock)**<br>Reflects the physical door lock state (`<= 0.1 s` solenoid pulse; mechanically stays latched across AC power loss until the ACU fires an unlock pulse once `< 60 °C`, `0 rpm`, and drained). Clears temporarily during the `~6.5 s` Entrapment unlock gap (`0x98 → 0x88`), `~2.1 s` after Pause during wash (`~12.1–12.5 s` after Demo Mode pause/abort; `~7.9 s` after active wash abort), and upon cycle completion (`End`).<br>*Decoder Notes:* (1) Because post-abort unlock cooldown can persist across Standby into Idle (`S[2] = 00h, S[1] = 18h`), active-cycle checks must require `S[2] != 00h` alongside `bit 4 == 1`. (2) During Autotest (`S[2] = 1Ch`), the UI hides the red padlock icon on screen while `At` / `🔧 Fxx` is displayed even though `bit 4 == 1`.<br>`0b` : Door unlocked<br>`1b` : Door physically locked / interlock engaged |
| `3` | `DOOR_CLOSED` | `R` | `0b` | **Door latch switch status**<br>`0b` : Door open (verified live: pressing `Start/Pause` with `bit 3 == 0` chirps piezo `~0.84 s` locally and sends zero `Cmd 0x61` frames)<br>`1b` : Door closed |
| `2` | `NO_WATER_H2O` | `R` | `0b` | **Recoverable No Water (`h2o`) warning flag (red crossed-faucet icon)**<br>Asserts (`0x18 → 0x1C`, `xor = 0x04`) simultaneously with auto-Pause (`S[2] = 0x20`) after 3 failed fill retries (`~94 s` dry fill); panel flashes `h2o` + red crossed-faucet icon and emits a `5.06 s` periodic piezo beep while `S[4..5]` remains `0000h`.<br>*Post-Cancel Latch Quirk:* After a 3 s Power Hold cancel (`B[7] = 0x03, B[10] = 0x01`), the panel turns `OFF` and clears the red No Water icon immediately, while the ACU keeps `S[1] = 0x1C` (`bit 2` + `bit 4`) latched across standby; decoders should gate `bit 2` on `!standby && S[2] != 0x00`.<br>`0b` : Water supply OK<br>`1b` : No Water (`h2o`) warning active |
| `1:0` | `RESERVED` | `R` | `00b` | *Unverified / Open* — always `00b` across all verified captures (`S[1]` combined bitwise OR = `0xBC`). Live mid-cycle `Water Filter Clogged` / `Call Service` wire flags remain *Unverified / Open* (during Autotest Last Fault playback, the UI lights the red `Call Service` wrench locally from `Cmd 0x3F 0x3194` without setting any `S[1]` bit). |

#### Table 4-2. Command `0x60` Byte Field Descriptions (`S[0..6]`)

| Byte | Field | Type | Reset | Description |
|---:|---|---|---|---|
| `S[0]` | `BASE_MODE` | `R` | `85h` | **ACU operating mode**<br>`00h` : First boot poll (all-zero payload)<br>`01h` : Initial boot transition (`~171–670 ms`)<br>`85h` : Powered ON / active ACU telemetry (unchanged during Autotest `S[2] = 1Ch`)<br>*(Individual bit meanings inside `0x85` remain Unverified / Open.)* |
| `S[1]` | `STATE_FLAGS` | `R` | `00h` | **Hardware interlock, No Water (`h2o`), FreshCare+ & timer-hold bitmask** — see Figure 4-2 and Table 4-1.<br>Observed values: `00h` (open), `08h` (closed), `18h` (closed + locked), `1Ch` (closed + locked + `h2o`), `38h` (closed + locked + FreshCare+), `98h` (closed + locked + timer-hold), `88h` (closed + Entrapment unlock gap). |
| `S[2]` | `RUN_STATE` | `R` | `00h` | **Active program / special mode / pause / cycle-complete state**<br>`00h` : Idle / Menu (or Power-Off Standby when `B[10] = 01h`; never Running even if `S[1] bit 4` is still cooling down from an abort)<br>`01h..10h` : Running dial program (or post-wash FreshCare+ when `S[1] bit 5 = 1`) — mirrors `B[9]`<br>`12h..14h` : Running **White (`0x02`) + Clean+** (`12h` Intensive, `13h` Daily, `14h` Fast; `14h` verified Running/Paused live)<br>`15h` : Running **ECO 40-60 (`0x04`) @ `<= 40 °C`** (`40/30/20/Cold`; verified Running live)<br>`17h..19h` : **Synthetics (`0x10`) + Clean+** (`17h` Intensive, `18h` Daily, `19h` Fast; verified via Idle `S[3]` / `B[6]`)<br>`1Ah` : **Recovery / Antifoam Sub-Cycle** — live-verified mid-rinse on `Mixed` (`0x01`): ACU suspends `S[2] = 01h / S[3] = 09h`, pushes `S[2] = 1Ah` (`S[3] = 00h→01h→02h`) for `12m 33s` with cold water flush (`27 → 21 °C`), pauses UI `Cmd 0x20` increments while preserving the `~60.76 s` tick phase, and auto-resumes the interrupted cycle (`S[2]/S[3]` & `STEP_MASK`) with zero faults (`S[1] = 18h`, matches WINDY Antifoam recovery)<br>`1Ch` : **Autotest / Service Mode (`At`)** — triggered via Big-Digit dial sequence + `Start/Pause` (`B[6] = 1Dh, B[7] = 02h`), locks door directly (skipping Entrapment `bit 7`), runs `18:88` lamp test, displays `At` (and stored Last Fault `🔧 Fxx` for `20.06 s` on `S[3] = 04h` via `Cmd 0x3F 0x3194`), ticks `Cmd 0x20` on the `~60.75 s` oscillator, and finishes into `S[2] = 1Fh, S[3] = 1Ch` (`End`)<br>`1Dh` : **Demo Mode Active (`dOn`)** — auto-starts on 10 s `Power + Start/Pause` dual hold (`B[6] = 1Eh, B[7] = 02h`), locks door directly (skipping Entrapment `bit 7`), alternates `dOn` ↔ preview time, steps `S[3]` every `30 s` (`00h` Wash → `01h` Rinse), zero `Cmd 0x20` / `Cmd 0x3F` during active execution; exit (`dOF`) is UI-local with zero I²C traffic<br>`1Eh` : **Start Delay Active** — door stays unlocked (`S[1] = 08h`), `Cmd 0x20` does not tick, and ACU decrements `S[4..5]` every `~60.0 s`<br>`1Fh` : **Cycle Complete (`End`)** — `S[3]` reverts to completed effective cycle ID (`B[6] - 1`), UI displays `End` and chimes 3× upon unlock<br>`20h` : **Paused** — universal pause state for washes (`S[3] = effective cycle ID`, e.g., `14h` verified on White Fast), Start Delay (holding `S[4..5]` steady), and Demo Mode (`S[3] = 1Dh`; Resume restores prior `S[3]`)<br>*(Values `11h`, `16h`, `1Bh`, and `21h..FFh` remain Unverified / Open.)* |
| `S[3]` | `SUB_PHASE` | `R` | `<slot>` | **Program-relative sub-cycle phase (or paused/idle/completed effective cycle ID `B[6] - 1`)**<br>**Universal Paused/Idle/Complete Rule:** When `S[2] = 00h`, `1Eh`, `1Fh`, or `20h`, `S[3]` holds the active/paused/completed effective ACU cycle ID **`B[6] - 1`** (`01h` Mixed, `09h` Spin & Drain, `12h..15h` / `17h..19h` option-remapped slots, `1Ch` Autotest, `1Dh` Demo Mode; `00h` during standby cooldown).<br>**Recovery / Antifoam (`1Ah`):** `00h` entry (`~3 s`) → `01h` recovery pause + cold flush/tumble (`~12m 29s`) → `02h` exit drain (`~1 s`) before auto-resuming interrupted wash cycle (`S[2]`/`S[3]`).<br>**Autotest (`1Ch`):** `00h` Lamp Test (`18:88`) & init, `01h–02h` Pre-Check (`At`), `04h` Last Fault Memory Playback (`20.06 s`, `Cmd 0x3F 0x3194`/`0x27F0` + `Cmd 0x5F 01 04`), restart `00h→02h` → `03h` Actuator Sequence (`~9.5 min`) → `1Fh / 1Ch` (`End`).<br>**Demo Mode (`1Dh`):** `00h` Demo Wash (`30.0 s`), `01h` Demo Rinse (preserved across Pause/Resume; steps `>= 02h` *Unverified / Open*).<br>**Mixed (`01h`):** `00h..03h` Entrapment/Sensing/Fill (Wash), `04h..05h` Main Wash + heating (Wash), `06h` Wash Drain (Wash), `07h..0Ch` Rinsing (`0Ah` skipped), `0Dh` Final Spin/Drain, `0Eh` Coast Down, `0Fh..12h` FreshCare+ Tumbling (`S[1] = 38h`), `14h` Post-FreshCare+ Exit Finishing (`13h` skipped) → `End`.<br>**Spin & Drain (`09h`):** `00h` Draining/Startup, `01h–02h` Spinning/Drain, `03h` Final Spin/Drain, `04h` Coast Down.<br>**Rinse & Spin (`0Ah`):** `00h` Sensing/Fill, `01h–02h` Rinsing, `03h` Spinning/Drain, `04h` Coast Down.<br>**Duvet (`07h`):** `08h`, `0Bh` Rinsing (`STEP_MASK = 0x01FF` at `08h`), `0Dh` Final Spin/Drain (`STEP_MASK = 0x3FFF`; earlier/trailing steps *Unverified / Open*). |
| `S[4..5]` | `START_DELAY_MIN[15:0]` | `R` | `0000h` | **Start Delay remaining time (`uint16 BE`, minutes)**<br>`0000h` : Start Delay Off (`0 min`), normal running cycle, `h2o`, or Autotest.<br>`001Eh..0258h` : `30..600 min` (`0:30..10:00` in 30-min steps, matching `B[5] = 02h..15h`).<br>`0294h..05A0h` : `660..1440 min` (`11:00..24:00` in 60-min steps, matching `B[5] = 16h..23h`).<br>During active Start Delay (`S[2] = 1Eh`), the ACU decrements `S[4..5]` once per minute (`~60.0 s`), and freezes it when Paused (`S[2] = 20h`).<br>*Warm-Wake Retention Quirk:* After aborting a Start Delay via 3 s Power Hold (`B[7] = 03h`), the ACU retains the prior `S[4..5]` value across standby until `~0.6 s` into the next power-on even though `B[5]` is already `01h`; decoders should gate `S[4..5]` on `B[5] > 01h \|\| S[2] == 1Eh`. |
| `S[6]` | `WATER_TEMP` | `R` | `18h` | **Sump NTC water/drum temperature (`uint8`, integer `°C`)**<br>`00h` : Initial boot placeholder (ignore until non-zero)<br>`01h..FFh` : Live sump NTC temperature in `°C` (e.g., `17h = 23 °C`, `28h = 40 °C`). |

---

### 4.2 Command `0x61` / `0x62` — Configuration & Menu Register (`Node 0x01`, `LEN = 0x0B`)

The UI writes the 11-byte configuration block via **`Cmd 0x61`** whenever the user changes the dial/options or presses Start/Pause/Power Off, and continuously reads back the ACU's mirrored copy via **`Cmd 0x62`** (`~0.64 s` cadence). Both commands share the exact same 11-byte payload layout `B[0..10]`.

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
| `B[0]` | `TEMP` | `R/W` | `04h` | **Selected water temperature**<br>`01h` : Cold (panel `--`) · `02h` : `20 °C` · `03h` : `30 °C` · `04h` : `40 °C`<br>`05h` : `50 °C` · `06h` : `60 °C` · `07h` : `70 °C` · `08h` : `90 °C` |
| `B[1]` | `SPIN` | `R/W` | `08h` | **Selected spin speed**<br>`01h` : `0 RPM` (No Spin) · `02h` : `400 RPM` · `03h` : `500 RPM` · `04h` : `600 RPM`<br>`05h` : `700 RPM` · `06h` : `800 RPM` · `07h` : `1000 RPM` · `08h` : `1200 RPM` |
| `B[2]` | `RINSE` | `R/W` | `01h` | **Intensive Rinse level**<br>`01h` : Off · `02h` : Level 1 · `03h` : Level 2 · `04h` : Level 3 |
| `B[3]` | `CLEAN+` | `R/W` | `01h` | **Clean+ soil level**<br>`01h` : Off · `02h` : Light (Fast) · `03h` : Medium (Daily) · `04h` : Intensive |
| `B[4]` | `FRESHCARE` | `R/W` | `01h` | **FreshCare+ steam tumble**<br>`01h` : Off · `02h` : ON |
| `B[5]` | `START_DELAY` | `R/W` | `01h` | **Start Delay selection (35 steps)**<br>`01h` : Off (`0.0 h`, `S[4..5] = 0000h`)<br>`02h..15h` : `0:30..10:00` in `0:30` steps (`S[4..5] = 001Eh..0258h`, display `0:30..10:00`)<br>`16h..23h` : `11:00..24:00` in `1:00` steps (`S[4..5] = 0294h..05A0h`, display `11h..24h`), wrapping to `01h` after `23h`. |
| `B[6]` | `ACU_SLOT` | `R/W` | `S[2]+1` | **Authoritative 1-based ACU program / special-mode slot (`ACU_STATE + 1`)**<br>`00h` : Transient first boot `0x61`<br>`01h` : Power-off / standby cooldown (`B[10] = 01h`, maps to `S[2] = 00h`)<br>`02h..11h` : Default wash programs (`B[9] + 1`; `White 90 °C` remains `03h` with zero remapping)<br>`13h..15h` : **White (`0x02`) + Clean+** alternate slots (`13h` Intensive, `14h` Daily, `15h` Fast)<br>`16h` : **ECO 40-60 (`0x04`) @ `≤ 40 °C`** alternate slot (`Cold..40 °C`; `50/60 °C` use `05h`)<br>`18h..1Ah` : **Synthetics (`0x10`) + Clean+** alternate slots (`18h` Intensive, `19h` Daily, `1Ah` Fast)<br>`1Dh` : **Autotest / Service Mode (`At`)** — independent of rotary dial `B[9]`, commanding `S[2] = 1Ch`<br>`1Eh` : **Demo Mode (`dOn`)** — independent of rotary dial `B[9]`, commanding `S[2] = 1Dh` |
| `B[7]` | `ACTION` | `R/W` | `01h` | **Transient cycle command trigger** *(echoes briefly in `0x62` then returns to `01h`)*<br>`01h` : Idle / Normal<br>`02h` : **Start / Resume / Mode Auto-Start / Running Option Update** (Start cycle or Start Delay, auto-start Autotest/Demo Mode, Resume from Pause, or cancel FreshCare+ `B[4]: 02h→01h` mid-stage; not sent if door is open)<br>`03h` : **Power Off / 3 s Hold Cancel & Abort** (sent both when powering off from Idle/`End` and upon completing a 3 s Power Hold `3 → 2 → 1` abort, atomically writing `B[6]→01h, B[7]=03h, B[10]→01h`; short Power presses during `S[2] != 00h && S[2] != 1Fh` only display local `3`/`003` with zero I²C traffic)<br>`04h` : **Pause** (transitions `S[2] → 20h` within `~50 ms`) |
| `B[8]` | `KEY_LOCK` | `R/W` | `01h` | **Control panel Child Lock / Key Lock**<br>`01h` : Unlocked (Key icon OFF)<br>`02h` : Locked (Key icon ON after 3 s hold on `Clean+ / Lock`; locked panel presses beep locally and emit zero `Cmd 0x61` frames) |
| `B[9]` | `PROG_ID` | `R/W` | — | **Rotary selector program ID**<br>`01h` : Mixed · `02h` : White · `03h` : Cotton · `04h` : ECO 40-60<br>`06h` : Sport · `07h` : Duvet · `08h` : Steam Refresh · `09h` : Spin & Drain<br>`0Ah` : Rinse & Spin · `0Bh` : Rapid 30′ · `0Ch` : 20°C<br>`0Eh` : Wool · `0Fh` : Delicates · `10h` : Synthetics<br>*(Unused dial slots on 14-program models correspond to `05h` = Bed Linen and `0Dh` = Silk on 16-program WINDY models.)* |
| `B[10]` | `UI_MODE` | `R/W` | `02h` | **UI power / operational mode**<br>`01h` : **Booting / Power-Off Standby** (persists until `Cmd 0x5F 01 06` bus sleep)<br>`02h` : **Active ON** (menu, running, paused, and `End`) |

---

### 4.3 Command `0x20` — ACU RAM Write / Elapsed-Minute Register (`Node 0x01`, `LEN = 0x04`)

Writes a 16-bit big-endian value to an ACU RAM address. In all observed cycles, the UI writes its elapsed-minute counter to ACU RAM **`0x2F9E..0x2F9F`**.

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
| `0:1` | `RAM_ADDR[15:0]` | `W` | `2F9Eh` | **Target ACU RAM address (`uint16 LE`)** — `9E 2F` (`0x2F9E`, elapsed-minute field inside the 12-byte progress block). |
| `2:3` | `ELAPSED[15:0]` | `W` | `0000h` | **UI elapsed-minute counter (`uint16 BE`, minutes)**<br>`0000h` : Pre-start reset written at boot/idle.<br>`0001h..FFFFh` : Driven by a free-running **`~60.76 s`** UI oscillator; display shows `max(1, nominal - elapsed)`. Increments are **suppressed** (without shifting phase) whenever `S[1] bit 7` (`TIMER_HOLD`), `S[1] bit 5` (`FRESHCARE_ACTIVE`), or a pushed recovery sub-cycle (`S[2] = 1Ah`) is active. Also written **`~3–44 ms` after** any `Cmd 0x3F` adaptive jump — both **downward** (increasing `elapsed`) and **upward** (decreasing `elapsed`) — while preserving the unbroken `60.76 s` tick phase. |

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

#### Table 4-5. Observed `Cmd 0x3F` Memory Ranges

| Range (`LE` Request Bytes) | `LEN` | Request Frame | Observed Response Payload | Role |
|---|---:|---|---|---|
| `0x6012..0x6015` (`12 60 15 60`) | `0x04` | `A5 EE 01 3F 04 12 60 15 60 BF B4` | `19 E8 00 60` (`CRC: CF D6`) | Boot read #1 inside `0x6000` Setting File header: `word[9] = 0x19E8` (word-offset `×2` to Setting File 16-bit checksum at **`0x6000 + 2 * 0x19E8 = 0x93D0`**) and `word[10] = 0x0060` (word-offset to Setting File Table `#10` at `0x60C0`). |
| `0x93D0..0x93D1` (`D0 93 D1 93`) | `0x02` | `A5 EE 01 3F 04 D0 93 D1 93 5E 96` | `E2 C0` (`CRC: D5 57`) | Boot read #2: Setting File 16-bit checksum/CRC located via `word[9]` (`0x6012..0x6013`), allowing the UI to verify Setting File parity with the ACU. |
| `0x2F1A..0x2F1B` (`1A 2F 1B 2F`) | `0x02` | `A5 EE 01 3F 04 1A 2F 1B 2F 91 CF` | `2F 94` (`CRC: AF 2E`) | Progress-block pointer (`uint16 BE = 0x2F94`), located at `LookupTable[40]` (`Cmd 0x49 +10..+11` `0x2ECA + 40 * 2 = 0x2F1A`); read at boot and on every `S[3]` phase transition. |
| `0x2F94..0x2F9F` (`94 2F 9F 2F`) | `0x0C` | `A5 EE 01 3F 04 94 2F 9F 2F 39 F1` | 12-byte progress block `P[0..11]` | Cycle-progress & completed-step bitmask block (see Figure 4-6 & Table 4-6). |
| **`0x3194..0x3194` (`94 31 94 31`)** | `0x01` | `A5 EE 01 3F 04 94 31 94 31 4E 96` | `14` (`CRC: A6 39`) | **Stored Last Fault Code (`Fxx` direct decimal, e.g., `0x14 = 20 → F20`)** — head of the Confirmed Fault History buffer advertised by `Cmd 0x49 ID[26..27] = 31 94`. Read by UI on Autotest `S[3] = 0x04` to drive `20.06 s` `🔧 Fxx` playback. |
| **`0x27F0..0x27F0` (`F0 27 F0 27`)** | `0x01` | `A5 EE 01 3F 04 F0 27 F0 27 99 6F` | `00` (`CRC: F4 8C`) | **Active / Companion Fault Byte** — address advertised by `Cmd 0x49 ID[28..29] = 27 F0` (sister-model static lead: 2-byte Current Active Displayed Fault `{code, subcode}`; *Unverified live on `FFB 8248 BV IL`* until non-zero observed). |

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
0x2F96..0x2F97 (Upper 16 bits, uint16 BE — bits 31..16):
Bit    | 31..24 | 23 | 22 | 21 | 20 | 19 | 18 | 17 | 16 |
-------+--------+----+----+----+----+----+----+----+----+
Field  |  RES   |S23 |S22 |S21 |S20 |S19 |S18 |S17 |S16 |

0x2F94..0x2F95 (Lower 16 bits, uint16 BE — bits 15..0):
Bit    | 15 | 14 | 13 | 12 | 11 | 10 |  9 |  8 |  7 |  6 |  5 |  4 |  3 |  2 |  1 |  0 |
-------+----+----+----+----+----+----+----+----+----+----+----+----+----+----+----+----+
Field  |S15 |S14 |S13 |S12 |S11 |S10 | S9 | S8 | S7 | S6 | S5 | S4 | S3 | S2 | S1 | S0 |
```

#### Table 4-6. 12-Byte Cycle-Progress Block Field Descriptions (`0x2F94..0x2F9F`)

| Offset (RAM) | Field | Type | Reset | Description |
|---|---|---|---|---|
| `0:1` (`2F94h..2F95h`) | `STEP_MASK[15:0]` | `R` | `0000h` | **Lower 16 bits of 32-bit completed-step bitmask (`uint16 BE`)**<br>Bits accumulate from LSB upward as internal ACU stages finish (e.g., `0003h → 0007h → 000Fh → ... → FFFFh`). Specific `(program, step_mask)` milestones trigger UI adaptive time jumps (both upward and downward), echoed back via `Cmd 0x20` within `~3–44 ms`. |
| `2:3` (`2F96h..2F97h`) | `STEP_MASK[31:16]` | `R` | `0000h` | **Upper 16 bits of 32-bit completed-step bitmask (`uint16 BE`)**<br>Combined as `mask32 = (BE16(P[2..3]) << 16) | BE16(P[0..1])`. Advances into bits `16..20` during long multi-step stages such as `Mixed` post-wash FreshCare+ (`0001h → 0003h → 0007h → 0017h`). |
| `4` (`2F98h`) | `PROG_ID` | `R` | `00h` | **Active program / mode ID** — mirrors `S[2]` (`01h` Mixed, `09h` Spin & Drain, `0Bh` Rapid 30′, `1Ch` Autotest, `1Dh` Demo Mode). Persists across power-off until the next cycle starts. |
| `5:9` (`2F99h..2F9Dh`) | `RESERVED` | `R` | `00h` | *Unverified live on `FFB 8248 BV IL`* — always `00 00 00 00 00` across all verified captures (sister-model static lead: `P[5]` alignment pad + `P[6..9]` = `STEP_MASK[63:32]`). |
| `10:11` (`2F9Eh..2F9Fh`) | `ELAPSED_ECHO[15:0]` | `R/W` | `0000h` | **Last UI-written `Cmd 0x20` elapsed minutes (`uint16 BE`)** — echoes the value written via `Cmd 0x20`. |

---

### 4.5 Command `0x49` — Startup Identification Descriptor (`Node 0x00`, `LEN = 0x28`)

Exchanged twice identically at power-on before any `Node 0x01` commands. Uses a **1-byte additive checksum (`SUM8 = sum(bytes) & 0xFF`)** rather than CRC-16.

* **Request (`UI → ACU`, `7 B`):** `A5 EE 00 49 01 30 | 0D` (`sum = 0x20D & 0xFF = 0x0D`)
* **Response (`ACU → UI`, `46 B`):** `5A A5 EE 00 49 28 | ID[0..39] | 13` (`sum & 0xFF = 0x13`)

#### Figure 4-8. Observed 40-Byte Identification Payload (`ID[0..39]`)

```text
Offset | +0  +1  +2  +3  +4  +5  +6  +7  | Notes
-------+---------------------------------+---------------------------------------------------------
0x00   | E1  02  2D  35  01  10  00  00  | +03..+05 = 35 01 10 -> ACU FW2: 35.01.10 (BCD, verified)
0x08   | 60  00  2E  CA  89  5C  40  00  | +08..+09 = 0x6000 (Setting File base), +0A..+0B = 0x2ECA (LookupTable base), +0D = 0x5C (IMP lock)
0x10   | 30  91  03  07  01  A7  00  00  | +10..+11 = 0x3091 (Stats ptr*), +12..+13 = 0x0307 (Backup size*), +14..+15 = 0x01A7 (423 B stats size*)
0x18   | 00  00  31  94  27  F0  44  00  | +1A..+1B = 0x3194 (Fault History addr), +1C..+1D = 0x27F0 (Active Fault addr*)
0x20   | 00  00  00  00  A8  00  01  00  | Trailing flags; followed by SUM8 = 0x13 (*sister-model static lead)
```

#### Table 4-7. Command `0x49` Payload Field Descriptions (`ID[0..39]`)

| Offset | Field | Type | Observed Value | Description |
|---:|---|---|---|---|
| `+00..+02` | `HEADER_DESC` | `R` | `E1h 02h 2Dh` | Static platform / architecture descriptor prefix (`0xE1` WINDY/Arcadia family, `0x02` RX 32-bit BE; **`+02` bit 3 (`0x08`) = CRC-16 capability flag**, `0x2D & 0x08 != 0` switches post-boot framing to `ch = 0x01` CRC-16). |
| `+03..+05` | `ACU_FW2_BCD[2:0]` | `R` | `35h 01h 10h` | **ACU Main Application Firmware Version (`FW2`, packed BCD)** — matches `HeT` ACU label `FW2: 35.01.10` (`0x35.0x01.0x10`). Neither motor DSP `FW1` nor UI `FW1` appears in this reply. |
| `+06..+07` | `RESERVED` | `R` | `00h 00h` | Observed zero. |
| `+08..+09` | `SETTING_BASE[15:0]` | `R` | `6000h` | **Setting-file / parameter table logical base address (`uint16 BE`)** — corroborated by boot `Cmd 0x3F` read #1 at `0x6012..0x6015` → `0x93D0..0x93D1`. |
| `+10..+11` | `LOOKUP_TBL_ADDR[15:0]` | `R` | `2ECAh` | **Diagnostic Lookup Table base address (`uint16 BE`)** — corroborated live by `Cmd 0x3F 0x2F1A..0x2F1B → 0x2F94` (`0x2ECA + 40 * 2 = 0x2F1A`, `LookupTable[40]` = 12-byte Progress Block). |
| `+12..+15` | `CAP_FLAGS[3:0]` | `R` | `89h 5Ch 40h 00h` | **Hardware / protocol capability flags** — `+13 = 5Ch` matches IMP fast-lock firmware (`5Ah` on standard PTC lock sister model); individual bits in `+12` and `+14..+15` remain *Unverified live*. |
| `+16..+21` | `STATS_BACKUP_DESC[5:0]` | `R` | `30h 91h 03h 07h 01h A7h` | *Static-Analysis Lead (sister model):* `+16..+17` (`0x3091`) = Lifetime Statistics Block RAM ptr, `+18..+19` (`0x0307 = 775 B`) = Backup RAM payload size, `+20..+21` (`0x01A7 = 423 B`) = Statistics Block size. |
| `+22..+25` | `RESERVED` | `R` | `00h 00h 00h 00h` | Observed zero. |
| `+26..+27` | `LAST_FAULT_ADDR[15:0]` | `R` | `3194h` | **ACU RAM address of Confirmed Fault History head (`uint16 BE`)** — dynamically read by the UI via `Cmd 0x3F 94 31 94 31` during Autotest `S[3] = 0x04` (sister-model static lead: 15-byte `5 × {code, subcode, count}` FIFO). |
| `+28..+29` | `ACTIVE_FAULT_ADDR[15:0]` | `R` | `27F0h` | **ACU RAM address of Active / Companion Fault field (`uint16 BE`)** — dynamically read by the UI via `Cmd 0x3F F0 27 F0 27` immediately after `0x3194` (sister-model static lead: 2-byte Current Active Displayed Fault `{code, subcode}`; *Unverified live on `FFB 8248 BV IL`*). |
| `+30..+39` | `TRAILING_EXT[9:0]` | `R` | `44h 00h ... 01h 00h` | *Unverified / Open* — trailing static bytes. No ASCII model, part, or serial numbers are transmitted in `ID[0..39]`. |

---

### 4.6 Command `0x5F` — Power-Down, Warm-Wake & Service Signaling (`Node 0x01`, `LEN = 0x02`)

Three 2-byte payloads travel on `Cmd 0x5F`:

* **Autotest Service Signal (`UI → ACU`):** `A5 EE 01 5F 02 01 04 50 AC` → `[Sr] 0x48(R)+ 5A!` — sent `+1 ms` after reading `0x3194` & `0x27F0` on Autotest `S[3] = 0x04` while the bus stays ON (`B[10] = 0x02`).
* **Sleep / Bus Power-Down (`UI → ACU`):** `A5 EE 01 5F 02 01 06 70 EE` → `[Sr] 0x48(R)+ 5A!` — sent `~30.7–30.8 s` after Power Off (`B[7] = 0x03, B[10] = 0x01`) **and** door unlock (`S[1] bit 4 = 0`), immediately before the I²C bus goes silent.
* **Warm Wake / Sleep-Cancel (`UI → ACU`):** `A5 EE 01 5F 02 01 07 60 CF` → `[Sr] 0x48(R)+ 5A!` — sent when powering the UI back ON shortly (`~2–8 s`) after `01 06` while the bus remains active (`B[10] = 0x02`).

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
| `0:1` | `PWR_CMD[1:0]` | `W` | `01h 04h`<br>`01h 06h`<br>`01h 07h` | **`01h 04h` (`CRC 50 AC`):** Autotest Last-Fault service signal (bus stays ON; must **not** reset state to `Off / Standby`).<br>**`01h 06h` (`CRC 70 EE`):** Final UI → ACU unlock-gated bus sleep command (clears active state to `Off / Standby`).<br>**`01h 07h` (`CRC 60 CF`):** Warm wake / sleep-cancel command (bus stays ON; must **not** reset state to `Off / Standby`). |

---

### 4.7 Official Arcadia & WINDY Fault Reference

> [!NOTE]
> **Wire Transport Status:**
> - **Verified — `h2o` (No Water Warning):** Carried in **`Cmd 0x60 S[1] bit 2`** (`0x04`, `18h → 1Ch`) alongside auto-Pause (`S[2] = 0x20`) and `5.06 s` periodic piezo beeps, with `S[4..5] = 0000h`. Gate on `!standby && S[2] != 0x00` because the ACU retains `S[1] bit 2` across post-cancel standby.
> - **Verified — `F12` (UI–ACU Communication Fault):** Generated **locally by the UI MCU** after `~1 min` of unanswered `0x48(W)!` I²C NACK polls when the ACU is unreachable. **No `0x0C` fault byte travels on I²C**; on a passive sniffer, `F12` manifests as repeated NACKed/silent bus traffic rather than a decoded frame.
> - **Verified — Autotest Stored Last Fault Read (Historical Only):** During Autotest `S[3] = 0x04`, the UI fetches stored fault history via **`Cmd 0x3F` from ACU RAM `0x3194`** (`1 B` direct decimal `Fxx`, e.g., `0x14 = 20 → F20`; advertised in `Cmd 0x49 ID[26..27]`) and companion byte **`0x27F0`** (`0x00`; advertised in `ID[28..29]`), lighting the red `Call Service` wrench locally on the UI without modifying `S[1]` or `S[4..5]`. Reading stored fault memory in Autotest does **not** prove live mid-cycle fault transport.
> - **Unverified / Open — Live Mid-Cycle ACU Hard Faults (`F01–F11`, `F13–F19`, `F20`) & `Water Filter Clogged`:** Wire transport for live mid-cycle ACU faults (`S[0] bit 6`, `S[1] bits 6/1/0`, `S[2]` Fault Cycle, and `0x27F0`) remains **Unverified live on `FFB 8248 BV IL`**. The complete 68-entry official Whirlpool Arcadia & WINDY fault table (`docs/reference/whirlpool-freshcare-windy-technical-presentation.pdf`, pp. 52–70) is included below as decoding reference (`F20` = water-intake / no-water fault sits immediately above `F19`).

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
| **`F12`** (`0Ch`) | `01h` | Communication error between power PCB (ACU) and interface PCB (UI) *(UI-local after `~1 min` of `0x48(W)!` NACKs; no `0x0C` wire packet)* | All |
| **`F13`** (`0Dh`) | `01h` | NTC dryer sensor open/short, fan motor jammed, condenser or blower clogged | Washer-Dryer |
| `F13` (`0Dh`) | `02h` | NTC dryer sensor open circuit | Washer-Dryer |
| **`F15`** (`0Fh`) | `01h` | Dryer heater / diverter relay / drain pump / prewash solenoid valve fault | Washer-Dryer / All |
| `F15` (`0Fh`) | `02h` | Diverter relay sticking on dryer heater side / dryer heater ground fault | Washer-Dryer |
| **`F16`** (`10h`) | `01h` | Drum lock triac open / drum lock feedback fault | Top-loader |
| **`F18`** (`12h`) | `01h` | No UART communication between motor DSP and Main PCB | Inverter |
| **`F19`** (`13h`) | `01h` | Fan motor not wired / triac short / switch relay sticking / feedback short to Vcc | Washer-Dryer |

---

## 5. End-to-End Protocol Lifecycle & Timing Reference

### 5.1 How the UI Talks to the ACU and Vice Versa

The **UI board** owns the remaining-time display and elapsed-minute oscillator (`~60.76 s`), while the **ACU** owns hardware actuators, phase transitions (`S[3]`), completed-step progress (`STEP_MASK`), and live Start Delay countdown (`S[4..5]`):

* **UI → ACU:**
  1. **Boot Handshake (`Cmd 0x49` + `Cmd 0x3F`):** Reads the 40-byte `Node 0x00` identification descriptor (`0x49`) twice, reads boot memory ranges (`0x6012..0x6015`, `0x93D0..0x93D1`, `0x2F1A..0x2F1B`, `0x2F94..0x2F9F`), and resets `0x2F9E..0x2F9F` to `0x0000` via `Cmd 0x20`.
  2. **Configuration & Action Triggers (`Cmd 0x61`, 11 B write):** Writes `B[0..10]` on any dial/option change or Key Lock toggle (`B[8]`), sending transient action triggers in `B[7]` (`0x02` Start/Resume/Option-Update, `0x03` Power Off / 3 s Hold Abort, `0x04` Pause).
  3. **Continuous Polling (`Cmd 0x60` & `Cmd 0x62`, `~0.64 s` cadence):** Polls ACU live status (`0x60`) and configuration loopback (`0x62`).
  4. **Elapsed-Minute Counter (`Cmd 0x20`, every `~60.76 s` + `~3–44 ms` post-jump):** Increments `elapsed` on its free-running `~60.76 s` oscillator whenever `S[1]` bits `7` and `5` are clear and `S[2] != 0x1A`, displays `max(1, nominal - elapsed)`, and writes `elapsed` to `0x2F9E..0x2F9F`. During active Start Delay (`S[2] = 0x1E`), `Cmd 0x20` does not tick — the ACU decrements `S[4..5]` directly once per minute.
* **ACU → UI:**
  1. **Live State & Phase Signaling (`Cmd 0x60`, 7 B read):** Reports door closed (`S[1] bit 3`), door locked (`S[1] bit 4`), FreshCare+ active (`S[1] bit 5`), timer-hold / Entrapment / rebalance (`S[1] bit 7`), `h2o` No Water (`S[1] bit 2`), run/special mode (`S[2]`), sub-phase or paused/completed ID (`S[3]`), live Start Delay remaining minutes (`S[4..5]`), and sump NTC temperature (`S[6]`).
  2. **Bidirectional Adaptive Time Jumps (`S[3]` + `Cmd 0x3F` + `Cmd 0x20`):** On every `S[3]` change, the UI reads pointer `0x2F1A..0x2F1B` (`→ 0x2F94`) and the 12-byte progress block `0x2F94..0x2F9F`. At program-specific `(PROG_ID, STEP_MASK)` milestones, the UI jumps the display upward or downward and writes the adjusted `elapsed` count via `Cmd 0x20` within `~3–44 ms` while preserving its `~60.76 s` tick phase.
  3. **Completion & Unlock-Gated Shutdown (`S[2] = 0x1F` → `B[10] = 0x01` → `Cmd 0x5F`):** Upon completion, `S[2] = 0x1F` (`End`) and `S[1] bit 4` clears on unlock. After Power Off (`B[7] = 0x03, B[10] = 0x01`), the bus cools down for `~30.8 s` *after* door unlock and terminates with `Cmd 0x5F 01 06` (immediate re-power emits warm-wake `Cmd 0x5F 01 07`).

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
    Note over UI,ACU: ~30.8 s unlock-gated standby polling (B[10]=0x01)
    UI->>ACU: Cmd 0x5F (W): 01 06 (final bus sleep)
```

---

### 5.2 Nominal Program Durations Reference (`FFB 8248 BV IL`)

Because the WINDY protocol transmits **elapsed minutes** (`Cmd 0x20`) rather than remaining minutes, passive decoders compute `remaining = max(1, nominal - elapsed)` from the UI's local temperature and option duration tables (`Spin` `B[1]` and `FreshCare+` `B[4]` do **not** alter program duration; `Clean+` `B[3]` affects only `White` and `Synthetics`):

| Program | I²C `B[9]` | Base Durations by Temperature (`Cold → 90 °C`, default in bold) | Intensive Rinse (`B[2]`) & `Clean+` (`B[3]`) |
|---|---|---|---|
| Mixed | `0x01` | **`60`** (`1:00` across `Cold..40°C`) | Rinse **Lvl 1 = `+10`** (`Lvl 2–3` disabled); `Clean+` none |
| White | `0x02` | `Cold=95, 20=105, 30=110, 40=125, 50=140,` **`60=155`**, `70=170, 90=185` | Off/Intensive: **`+14` / lvl**; `Clean+ Fast=60`, `Daily=100` *(both `+10/+28/+42` Rinse)*, `Intensive=+80` *(capped `235` at `60–90°C`)* |
| Cotton | `0x03` | `Cold=225, 20=235, 30=240,` **`40=255`**, `50=270, 60=285` | Disabled (`0`) |
| ECO 40-60 | `0x04` | `Cold=225, 20=235, 30=240, 40=255, 50=215,` **`60=230`** | Disabled (`0`) |
| Sport | `0x06` | **`95`** (`1:35` across `Cold..40°C`) | Rinse **Lvl 1 = `+10`** (`Lvl 2–3` disabled); `Clean+` none |
| Duvet | `0x07` | `Cold=75, 20=85,` **`30=90`** | Rinse **Lvl 1 = `+14`** (`Lvl 2–3` disabled); `Clean+` none |
| Steam Refresh | `0x08` | **`20`** (`0:20`, no temperature selection) | Disabled (`0`) |
| Spin & Drain | `0x09` | **`10`** (`0:10`, no temperature selection) | Disabled (`0`) |
| Rinse & Spin | `0x0A` | **`55`** (`0:55`, no temperature selection) | Rinse **`+14` / lvl** (`+14, +28, +42`); `Clean+` none |
| Rapid 30′ | `0x0B` | **`30`** (`0:30` across `Cold..30°C`) | Disabled (`0`) |
| 20°C | `0x0C` | `Cold=100,` **`20=110`** | Rinse **`+14` / lvl** (`+14, +28, +42`); `Clean+` none |
| Wool | `0x0E` | **`85`** (`1:25` across `Cold..40°C`) | Rinse **Lvl 1 = `+10`** (`Lvl 2–3` disabled); `Clean+` none |
| Delicates | `0x0F` | `Cold=68, 20=69,` **`30=70`** | Disabled (`0`) |
| Synthetics | `0x10` | `Cold=160, 20=165, 30=170,` **`40=175`**, `50=180, 60=190` | Off/Intensive: **`+12` / lvl**; `Clean+ Fast=60`, `Daily=90` *(both `+10/+28/+42` Rinse)*, `Intensive=-30` *(`40°C`: `160, 172, 169, 181`)* |
