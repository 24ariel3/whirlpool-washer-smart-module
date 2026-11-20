# Whirlpool / Indesit WINDY Platform I²C Protocol Specification

## 1\. Overview & Physical Architecture

This document details the reverse-engineered I²C protocol used for inter-board communication between the **User Interface (UI) board** (driven by an NXP/Freescale `MCF51AG96` microcontroller) and the **Main Appliance Control Unit (ACU)** (driven by a Renesas `RX130` microcontroller) on Whirlpool WINDY platform washing machines (e.g., 8kg Inverter models).

* **Bus Topology:** Multi-master / master-slave I²C bus tapped non-invasively via an ESP32 microcontroller (using high-impedance input pins `GPIO34` for SCL and `GPIO35` for SDA) powered via the main board's `C46 '+'` (12.7V–13.5V) DC rail through a Mini560 buck converter.  
* **Bus Quirks:** The ACU heavily utilizes **clock-stretching** on `SCL`, and measured inter-edge `SCL` intervals can dip as low as `~1.2 µs` under burst/ISR jitter (nominal bus clock `~85 kHz`, `~11.8 µs` period). During clock-stretching and normal data setup, edge-triggered `SDA` interrupts can race with `SCL` rising edges and falsely register Repeated Starts (`[Sr]`) or STOPs (`[P]`). The firmware handles this with a dedicated Core-1 IRAM Level-3 GPIO ISR (`gpio_isr_register`, with non-I²C GPIO binary sensors polled via `use_interrupt: false`), immediate `GPIO_IN1_REG` sampling before `W1TC`, `SCL`-first arbitration that trusts the hardware-latched `POSEDGE` flag in `GPIO_STATUS1_REG` (with a `~0.5 µs` / `120`-cycle spike filter instead of requiring `SCL == 1` after ISR latency), a `~0.5 µs` `CCOUNT` stability filter on `SDA`, byte-boundary `(curr_byte & 1)` `[Sr]`/`[P]` validation, a `2048`-entry atomic ring buffer drained every `10 ms`, per-segment 1-bit shift recovery, and an `I2C Sniffer Diagnostics` telemetry sensor.

---

## 2\. Frame Structure & Checksum Algorithm

Every valid command frame transmitted between the UI and the Main ACU follows a strict packet layout:

```text
A5 EE | NODE | CMD | LEN | PAYLOAD (LEN bytes) | CRC_HI CRC_LO
```

`NODE` identifies the protocol node or channel, `CMD` identifies the command,
and `LEN` gives the payload length in bytes.

* **Sync Header:** Always `0xA5 0xEE`.  
* **Checksum (CRC-16):** Calculated over all bytes from the start of the frame (`A5 EE`) up to the end of the payload (`LEN` bytes) using **CRC-16/CCITT-FALSE** (`poly = 0x1021`, `init = 0xFFFF`). Valid frames satisfy `crc16_ccitt(frame) == 0` when checking the 16-bit appended checksum.  
* **ACK / Read Prefixes:** When the UI performs a read (`0x48(R)`), the ACU prefixes the stream with an `ACK` byte (`0x5A`) immediately preceding the `A5 EE` magic header.

---

## 3\. Decoded Command Registers & Byte Meanings

### A. Command `0x60` (7-Byte Live Machine State & Telemetry Frame)

Polled continuously during operation and menu navigation.

* **Request (`UI -> ACU`):** `A5 EE 01 60 01 07 F6 94`  
* **Response (`ACU -> UI`):** `5A A5 EE 01 60 07` \| `S[0]` `S[1]` `S[2]` `S[3]` `S[4]` `S[5]` `S[6]` \| `CRC_HI CRC_LO`

| Byte Index | Name | Bitmask / Values | Meaning |
| :---- | :---- | :---- | :---- |
| **`S[0]`** | Base Mode | `0x01`, `0x85` | Initial boot reply reports `0x01`, transitioning `~171 ms` later to `0x85` (powered ON / active). |
| **`S[1]`** | State Flags | `Bit 3 (0x08)`  `Bit 4 (0x10)`  `Bit 7 (0x80)` | • **Door Closed (`0x08`):** `1` \= Closed, `0` \= Open • **Door Locked / Interlock Active (`0x10`):** `1` \= Locked (red door-lock icon ON), `0` \= Unlocked (icon OFF). Verified `96/96` (`100%`) across Spin & Drain, including temporarily clearing (`0x98 -> 0x88`) during the startup gap while the red lock turns OFF, remaining set through `End` onset, and clearing (`0x18 -> 0x08`) at final unlock. • **Startup / Pre-Run Flag (`0x80`):** Set only during the initial startup window (`S[3] = 0x00`, e.g., `~35 s` on Spin & Drain) and clear during steady-state running while the door remains physically locked (previously misattributed to Door Locked). |
| **`S[2]`** | Active Program / Pause / End | `0x00`, `<prog_id>`, `0x1F`, `0x20` | `0x00` \= Idle / Menu. While running, mirrors active program ID `B[9]` (`0x01` Mixed, `0x09` Spin & Drain, `0x0B` Rapid 30'). `0x20` \= Paused. **`0x1F` \= Cycle Complete (`End`)**, confirmed across both Rapid 30' (`85 18 1F 0B`) and Spin & Drain (`85 18 1F 09`), with `S[3]` reverting to the program ID. |
| **`S[3]`** | Sub-Cycle Phase (Program-Relative) | `0x00`–`0x05`, `0x0B` (or `<prog_id>` in Idle/`End`) | In Idle (`S[2]=0x00`) and Complete (`S[2]=0x1F`), mirrors the selected program ID. While running, codes are **program-relative**: wash programs use `0x00` \= Sensing / Fill, `0x01` \= Washing / Active, `0x02` \= Rinsing, `0x03` \= Spinning / Drain (Mixed also shows `0x04`, `0x05`, `0x0B`); Spin & Drain (`0x09`) steps `0x00` (startup) -> `0x01` (main spin/drain, `~7m 14s`) -> `0x02` (`1.9 s`) -> `0x03` (final spin/drain, `~90 s`, triggers `0:03 -> 0:02` jump) -> `0x04` (coast-down, `~10 s`) while only the Spin icon is lit on the panel. |
| **`S[4]`** | Fault Code | `0x00`  `0x01`  `0x03`  `0x05`  `0x06`  `0x08`  `0x09`  `0x12`  `0x18` | • `0x00` \= No Fault (None) • `F01` \= Water Inlet / Relay • `F03` \= NTC Temp Sensor • `F05` \= Drain Pump / Water Filter Clogged • `F06` \= Door Lock / Motor Tach • `F08` \= Heating Element • `F09` \= Water Overflow • `F12` \= UI/ACU Communication Error • `F18` \= Excess Foam / Suds |
| **`S[5]`** | Fault Sub-Code | `0x00` onwards | Detailed diagnostic sub-code associated with `S[4]`. |
| **`S[6]`** | Drum / Water Temperature (NTC Telemetry) | `0x17`–`0x26` (`23`–`38` °C); `0x00` at initial boot | Integer `°C` sump NTC telemetry (exposed as `Water Temperature` in ESPHome, filtering `!reg60_valid` and the transient `0x00` boot sample): initializes `0x00 -> 0x18` (`24 °C`) `0.6 s` after power-on; on Cold Spin & Drain drifts `23 -> 25 °C`; on 30 °C Rapid 30′ climbs `23 -> 31 °C` during heating (`S[3]=0x04`) and drops `30 -> 26 °C` in `34 s` on cold-rinse refill (`S[3]=0x05`); on 40 °C Mixed rises `33 -> 38 °C`, cools to `35 °C`, and drops to `25 °C` in rinse. |

---

### B. Command `0x61` / `0x62` (11-Byte Configuration & Menu Loopback Frame)

Exchanged whenever options, temperatures, spin speeds, or rotary programs are adjusted in the menu.

* **Request (`UI -> ACU`):** `A5 EE 01 62 01 0B 59 78`  
* **Response (`ACU -> UI`):** `5A A5 EE 01 62 0B` \| `B[0]` `B[1]` `B[2]` `B[3]` `B[4]` `B[5]` `B[6]` `B[7]` `B[8]` `B[9]` `B[10]` \| `CRC_HI CRC_LO`

| Byte Index | Parameter | Decoded Values & Mappings |
| :---- | :---- | :---- |
| **`B[0]`** | **Water Temperature** | `0x01` \= Cold (panel `--`), `0x02` \= `20°C`, `0x03` \= `30°C`, `0x04` \= `40°C`, `0x05` \= `50°C`, `0x06` \= `60°C`, `0x07` \= `70°C`, `0x08` \= `90°C` |
| **`B[1]`** | **Spin Speed** | `0x01` \= `0 RPM (No Spin)`, `0x02` \= `400 RPM`, `0x03` \= `500 RPM`, `0x04` \= `600 RPM`, `0x05` \= `700 RPM`, `0x06` \= `800 RPM`, `0x07` \= `1000 RPM`, `0x08` \= `1200 RPM` |
| **`B[2]`** | **Intensive Rinse** | `0x01` \= Off, `0x02` \= Level 1, `0x03` \= Level 2, `0x04` \= Level 3 |
| **`B[3]`** | **Clean+ (Soil Level)** | `0x01` \= Off, `0x02` \= Light, `0x03` \= Medium, `0x04` \= Intensive |
| **`B[4]`** | **FreshCare+** | `0x01` \= Off, `0x02` \= ON |
| **`B[5]`** | **Start Delay** | `0x01` \= Off, Value `> 0x01` \= Active Delay hours (`Value - 1`) |
| **`B[6]`** | **Program Mirror / Variant** | `B[9] + 1` (settled); `0x00` on initial boot `0x61` | Tracks `B[9] + 1` across settled dial selections (`0x0D/0x0C` 20°C, `0x0C/0x0B` Rapid 30', `0x0B/0x0A` Rinse & Spin, `0x0A/0x09` Spin & Drain, `0x11/0x10` Synthetics). On initial boot `0x61`, UI sends `0x00` before ACU echoes `B[9] + 1`. |
| **`B[7]`** | **Cycle Start Trigger** | `0x01` \= Idle/Normal, `0x02` \= Start Cycle Command | Verified in Spin & Drain (`L1026`): UI transiently sends `B[7] = 0x02` in `Cmd 0x61` upon Start press (`47 ms` before debounced physical button state), while ACU `Cmd 0x62` loopback stays `0x01`. |
| **`B[8]`** | **Reserved Flag** | `0x01` | Constant `0x01` in all observed menu and running captures. |
| **`B[9]`** | **Primary Program ID** | `0x01` \= Mixed, `0x02` \= White, `0x03` \= Cotton, `0x04` \= ECO 40-60, `0x06` \= Sport, `0x07` \= Duvet, `0x08` \= Steam Refresh, `0x09` \= Spin & Drain, `0x0A` \= Rinse & Spin, `0x0B` \= Rapid 30', `0x0C` \= 20°C, `0x0E` \= Wool, `0x0F` \= Delicates, `0x10` \= Synthetics |
| **`B[10]`** | **UI Mode / Status** | `0x01` \= Booting, `0x02` \= Active Menu / Ready |

---

#### Temperature decoding evidence and validation

The local capture `logs/washing-machine-logs_temperature_sweep.txt` contains
14 CRC-valid configuration frames for Synthetics (`B[9] = 0x10`). Their temperature
sequence is `0x04 -> 0x03 -> 0x02 -> 0x01 -> 0x06 -> 0x05 -> 0x04`. The operator
observed `40 -> 30 -> 20 -> -- -> 60 -> 50 -> 40` on the panel. These observations
establish `B[0]` values `0x01` through `0x06`. The Cold selection also appears in a valid
`0x61` frame. Both `0x61` and `0x62` configuration frames update this register.

The earlier decoder omitted 50°C and incorrectly assigned 60°C to `0x05` and
90°C to `0x06`. The corrected firmware decodes the received temperature byte
directly. Packet excerpts and the extracted C++ temperature lambda are covered
by regression tests, including arbitrary code order and invalid/unknown values.

The operator has since validated the temperature sweep on the updated firmware,
including `0x07 = 70°C` and `0x08 = 90°C`. These assignments are now recorded as
operator-confirmed. Archived packet fixtures cover the original Synthetics
sweep, and byte-input regressions also exercise the two high-temperature codes.
Other unrecognized codes are shown in hexadecimal. For future regression runs,
record the selected program ID, raw temperature code, visible value, and ESPHome
value for every available setting.

#### Nominal program durations

The firmware's local base-duration table uses these operator-supplied preview
times. The duration calculator applies rinse and Clean+ adjustments to the base
value. Tests execute the actual C++ calculator with both options off and check
all 14 entries.

| Program | I2C program ID `B[9]` | Base duration | Minutes |
|---|---|---|---|
| Mixed | `0x01` | 1:00 | 60 |
| White | `0x02` | 2:35 | 155 |
| Cotton | `0x03` | 4:15 | 255 |
| ECO 40-60 | `0x04` | 3:50 | 230 |
| Sport | `0x06` | 1:35 | 95 |
| Duvet | `0x07` | 1:30 | 90 |
| Steam Refresh | `0x08` | 0:20 | 20 |
| Spin & Drain | `0x09` | 0:10 | 10 |
| Rinse & Spin | `0x0A` | 0:55 | 55 |
| Rapid 30' | `0x0B` | 0:30 | 30 |
| 20°C | `0x0C` | 1:50 | 110 |
| Wool | `0x0E` | 1:25 | 85 |
| Delicates | `0x0F` | 1:10 | 70 |
| Synthetics | `0x10` | 2:55 | 175 |

##### Synthetics preview by temperature

The panel readings paired with `logs/washing-machine-logs_temperature_sweep_time.txt`
establish the following estimates for Synthetics (`B[9] = 0x10`) at 1200 RPM
with rinse, Clean+, FreshCare+, and delay off. Returning to 40°C reproduced `2:55`.

| Temperature | I2C temperature code `B[0]` | Panel preview | Difference from 40°C |
|---|---|---|---|
| Cold | `0x01` | 2:40 | −15 min |
| 20°C | `0x02` | 2:45 | −10 min |
| 30°C | `0x03` | 2:50 | −5 min |
| 40°C | `0x04` | 2:55 | 0 min |
| 50°C | `0x05` | 3:00 | +5 min |
| 60°C | `0x06` | 3:10 | +15 min |

Across 44 CRC-valid configuration responses, only `B[0]` varies. All 31
recovered status responses are identical. The trace contains no recovered
auxiliary command frames. The pre-update ESPHome estimate stays at `2:55`
throughout the sweep.

The firmware selects the measured base estimate using the received program
and temperature codes. Synthetics uses `2:55` for temperatures outside the
measured range. Existing option adjustments apply on top of the base estimate.
Their accuracy in combination with temperature changes, and the accuracy of
the countdown during a running cycle, need separate panel validation.

#### Spin decoding evidence and validation

The Synthetics panel sweep in the local capture
`logs/washing-machine-logs_spin_sweep.txt` contains 23 CRC-valid configuration
responses. Combined with the operator's panel observations, these establish the
`B[1]` enumeration above, including 700, 600, 500, and 400 RPM. The earlier
interpretations of `0x02` through `0x05` were incorrect. The original Git revision
already contained those assignments, with no independent panel evidence for them.

The decoder reads `B[1]` from CRC-valid `0x61` or `0x62` frames whose payload
length is `0x0B`. A one-byte poll request does not supply a selected speed.
Normal and one-bit-recovered byte streams are both scanned because a valid poll
can precede a shifted response in the same transaction. Unknown speed codes are
reported in hexadecimal. `0x03` is verified as 500 RPM on Synthetics. Evidence
for a separate Rinse Hold representation remains open.

The operator has confirmed that the corrected spin readings match the panel on
every program. This matrix records that reported completion. Archived packet
excerpts cover the original Synthetics sweep. Program IDs below remain the
current firmware interpretations.

| Program | I2C program ID `B[9]` | Panel/ESPHome sweep | Evidence provenance |
|---|---|---|---|
| Mixed | `0x01` | Passed | Operator report |
| White | `0x02` | Passed | Operator report |
| Cotton | `0x03` | Passed | Operator report |
| ECO 40-60 | `0x04` | Passed | Operator report |
| Sport | `0x06` | Passed | Operator report |
| Duvet | `0x07` | Passed | Operator report |
| Steam Refresh | `0x08` | Passed | Operator report |
| Spin & Drain | `0x09` | Passed | Operator report |
| Rinse & Spin | `0x0A` | Passed | Operator report |
| Rapid 30' | `0x0B` | Passed | Operator report |
| 20°C | `0x0C` | Passed | Operator report |
| Wool | `0x0E` | Passed | Operator report |
| Delicates | `0x0F` | Passed | Operator report |
| Synthetics | `0x10` | Passed | Operator report and initial packet fixtures |

For future regression runs, record each program's initial displayed spin, sweep every
available setting back to the initial setting, and repeat once. Record a baseline
for fixed-speed and spin-unavailable programs. Retain the actual program ID,
panel value, CRC-valid frame, speed byte, ESPHome value, image or observation
reference, and match/mismatch verdict for every setting. Keep detailed captures
under ignored `tmp/sessions/` and summarize coverage in this matrix.

Any unexplained mismatch keeps cross-program verification pending. If one code
repeatedly corresponds to different displayed speeds, capture the program and
variant fields before introducing context-dependent decoding. Only meanings
supported by panel and packet evidence should be added.

### C. Command `0x20` & Command `0x3F` (Shared-RAM Remaining-Time & Progress Architecture)

Synchronized video + I²C captures of **Spin & Drain** (`10 min`) and **Rapid 30′** (`30 min`) prove that neither `0x60` nor `0x62` carries a remaining-time field (identical CRC-valid `0x60`/`0x62` payloads repeat across all 10 displayed minutes on Spin & Drain). Instead, remaining time is coordinated through a **12-byte ACU RAM block at `0x2F94..0x2F9F`** using two complementary commands:

#### 1. Command `0x20` — UI → ACU Elapsed-Minute Write (`0x2F9E..0x2F9F`)

* **Format (`UI -> ACU`):** `A5 EE 01 20 04 9E 2F [HI] [LO] [CRC_HI] [CRC_LO]` followed by single-byte ACU ACK (`[Sr] 0x48(R)+ 5A!`).
* **Verified behavior:**
  * Before cycle start, the UI writes `9E 2F 00 00` to reset ACU RAM `0x2F9E..0x2F9F` to `0`.
  * While running, the **UI** runs an internal phase-locked **`~60.76 s`** minute ticker (`60.765 s ± 0.032 s` across all 9 Spin & Drain intervals). On each tick, the UI increments its elapsed-minute counter, updates the 7-segment display to **`max(1, nominal - elapsed)`** (holding `0:01` once `elapsed >= nominal` until `0x60 S[2] = 0x1F`), and writes the new elapsed count to `0x2F9E..0x2F9F` via `Cmd 0x20`.
  * Because the UI owns this counter, any adaptive jump recomputed by the UI after a `Cmd 0x3F` read propagates straight into the very next `60.76 s` `Cmd 0x20` write (e.g., on Spin & Drain, after jumping `0:03 -> 0:02` at `19:56:21`, the UI skipped `00 08` and wrote `9E 2F 00 09` `13.3 s` later at `19:56:34`, right on its unbroken `60.76 s` tick cadence!).
* **Firmware tracking:** ESPHome starts from the program's nominal preview duration, preserves the running clock across the startup lock-off gap (`S[2] != 0x00/0x1F/0x20 && S[3] == 0x00`) and across pauses (`S[2] == 0x20`), uses the measured `60.76 s` tick cadence as fallback, and **bidirectionally anchors** `remaining_minutes = max(1, nominal - elapsed)` and the sub-minute tick phase whenever any CRC-valid in-cycle `Cmd 0x20` (`elapsed > 0`) arrives. When `S[2] == 0x1F`, ESPHome transitions to `Complete` / `Complete / End` (`0:00`).

#### 2. Command `0x3F` — UI ↔ ACU Memory Range Reads (`0x6012..0x6015`, `0x2F1A..0x2F1B`, `0x2F94..0x2F9F`)

* **Request (`UI -> ACU`):** `A5 EE 01 3F 04 [START_LO] [START_HI] [END_LO] [END_HI] [CRC_HI] [CRC_LO]` (little-endian inclusive start/end addresses; reply length = `END - START + 1`).
* **Observed address ranges:**
  1. **Boot read `0x6012..0x6015` (4 bytes):** `A5 EE 01 3F 04 12 60 15 60 BF B4` — newly discovered CRC-valid read at power-on (`Spin & Drain L331`). Reply suffered mid-frame bit-slip and awaits a clean boot capture.
  2. **Progress-block pointer `0x2F1A..0x2F1B` (2 bytes):** `A5 EE 01 3F 04 1A 2F 1B 2F 91 CF` → CRC-valid reply `A5 EE 01 3F 02 2F 94 AF 2E` (big-endian pointer `0x2F94`). Read at boot and immediately whenever `0x60 S[3]` changes phase.
  3. **12-byte Cycle-Progress Block `0x2F94..0x2F9F`:** `A5 EE 01 3F 04 94 2F 9F 2F 39 F1` → 12-byte reply `A5 EE 01 3F 0C | P[0..11] | CRC`:

| Offset | ACU RAM | Field | Verified Values & Role |
|---:|---|---|---|
| `0..1` | `0x2F94..0x2F95` | **Completed-Step Bitmask** (`uint16 BE`) | Set by ACU as internal steps complete. Spin & Drain: `0x0007` at `S[3]=0x02` (holds `0:03`) -> **`0x000F`** at `S[3]=0x03` (UI immediately drops **`0:03 -> 0:02`**). Rapid 30′ (`L40675`, CRC-valid `A5 EE 01 3F 0C 07 FF 00 00 0B 00 00 00 00 00 00 13 6E 1C`): **`0x07FF`** (11 steps) triggers immediate **`0:11 -> 0:05`** jump! |
| `2..3` | `0x2F96..0x2F97` | Reserved / Zero | `00 00` in all observed captures. |
| `4` | `0x2F98` | **Active Program ID** | Mirrors `B[9]` (`0x09` Spin & Drain, `0x0B` Rapid 30′). |
| `5..9` | `0x2F99..0x2F9D` | Reserved / Zero | `00 00 00 00 00` in all observed captures. |
| `10..11` | `0x2F9E..0x2F9F` | **Elapsed-Minute Echo** (`uint16 BE`) | Echoes the **last UI-written `Cmd 0x20` value** (`0x0007` in both Spin & Drain `S[3]=0x02/0x03` reads; `0x0013` = `19` in Rapid 30′ `L40675` right before the UI jumped `0:11 -> 0:05`). Proves the ACU does not write remaining minutes directly; the UI recalculates remaining time locally from `(program, step_bitmask)` and preserves its `60.76 s` tick phase. |

* **Firmware decoding:** ESPHome decodes CRC-valid 12-byte `0x3F` replies into the diagnostic entity `ACU Step Bitmask (Cmd 0x3F)` (`0xMMMM (Pxx, Eyy)`) for cross-program mapping and applies verified instant adaptive jumps (`Spin & Drain 0x000F -> 2 min`, `Rapid 30' 0x07FF -> 5 min`) while preserving sub-minute tick phase.

#### 3. How the UI Talks to the ACU and Vice Versa (End-to-End Lifecycle)

On the I²C bus, the **UI board is the master** and the **ACU is the slave at `0x48`**. The ACU never initiates an I²C transfer on its own and never transmits a direct "remaining minutes" value—instead, every exchange is driven by UI polls and writes:

* **UI → ACU (commands, polling, and elapsed time):**
  1. **Configuration & Start (`Cmd 0x61`, 11B write):** Whenever the user turns the dial or changes options, the UI writes the 11-byte configuration frame (`B[0..10]`). Pressing Start transiently sends `B[7] = 0x02` (`0x01` while idle).
  2. **Continuous Polling (`Cmd 0x60` & `Cmd 0x62`, ~`0.64 s` cadence):** The UI continuously polls ACU live status (`0x60`) and configuration loopback (`0x62`) with write-then-repeated-start-read transactions.
  3. **Elapsed-Minute Counter (`Cmd 0x20`, every `~60.76 s`):** Before Start, the UI resets ACU RAM `0x2F9E..0x2F9F` to `0x0000`. While running, the UI runs its own internal `~60.76 s` minute ticker, updates the 7-segment display to `max(1, nominal - elapsed)`, and writes the updated `elapsed` count back into ACU RAM `0x2F9E..0x2F9F` (`A5 EE 01 20 04 9E 2F [HI] [LO] [CRC]` → ACU replies `5A!`).
* **ACU → UI (hardware state, adaptive jumps, and cycle completion):**
  1. **Live State & Phase Signaling (`Cmd 0x60`, 7B read):** The ACU reports door closed (`S[1] bit 3`), door locked (`S[1] bit 4`), active/paused/complete state (`S[2] = <prog>`, `0x20`, or `0x1F`), current program-relative phase (`S[3]`), faults (`S[4..5]`), and NTC temperature (`S[6]`).
  2. **Adaptive Remaining-Time Adjustments (`Cmd 0x60 S[3]` + `Cmd 0x3F 0x2F94..0x2F9F`):** When the ACU finishes an internal stage faster (or differently) than nominal, it updates its **completed-step bitmask** in ACU RAM `0x2F94..0x2F95` and advances `0x60 S[3]`. Seeing `S[3]` change, the UI reads pointer `0x2F1A..0x2F1B` (`→ 0x2F94`) and fetches the 12-byte progress block `0x2F94..0x2F9F`. Inside that block, `0x2F9E..0x2F9F` still echoes the **old** elapsed value the UI wrote earlier—only the step bitmask `0x2F94..0x2F95` changed. The UI looks up `(program, step_bitmask)` in its own internal table, immediately jumps the 7-segment display (e.g., Spin & Drain `0x000F → 0:02`; Rapid 30′ `0x07FF → 0:05`) and adjusts its internal `elapsed` counter **without** resetting its `60.76 s` tick phase. On the very next `60.76 s` tick, the UI writes its jumped `elapsed` count back to the ACU via `Cmd 0x20` (e.g., Spin & Drain skipped `00 08` and wrote `00 09` `13.3 s` after the jump).
  3. **Cycle End (`Cmd 0x60 S[2] = 0x1F`):** Once `elapsed >= nominal`, the UI holds `0:01` until the ACU sets `S[2] = 0x1F` (and reverts `S[3]` to `<prog>`), signaling the UI to display `End`, sound the completion beeps, and wait for `S[1] bit 4` to clear as the door unlocks.

```mermaid
sequenceDiagram
    participant UI as UI Board (I2C Master / Display)
    participant ACU as ACU Main Board (I2C Slave 0x48)

    Note over UI,ACU: 1. Setup & Cycle Start
    UI->>ACU: Cmd 0x61 (W): program, temp, spin, options (B[7]=0x01)
    UI->>ACU: Cmd 0x20 (W): 9E 2F 00 00 (reset RAM 0x2F9E = 0)
    UI->>ACU: Cmd 0x61 (W): Start trigger (B[7]=0x02)
    ACU-->>UI: Cmd 0x60 (R): S[1] bit 4=1 (Locked), S[2]=prog, S[3]=0x00

    Note over UI,ACU: 2. Regular Countdown (UI owns clock, ~60.76 s cadence)
    loop Every ~60.76 s while running
        UI->>UI: elapsed += 1; display = max(1, nominal - elapsed)
        UI->>ACU: Cmd 0x20 (W): 9E 2F 00 [elapsed]
        ACU-->>UI: 5A! (ACK)
    end

    Note over UI,ACU: 3. Adaptive Time Adjustment (ACU signals progress -> UI recalculates)
    ACU-->>UI: Cmd 0x60 (R): S[3] advances to new phase
    UI->>ACU: Cmd 0x3F (W): 1A 2F 1B 2F -> R: 2F 94 (pointer)
    UI->>ACU: Cmd 0x3F (W): 94 2F 9F 2F (read 12-byte progress block)
    ACU-->>UI: 0x2F94..95 = new step_bitmask, 0x2F98 = prog, 0x2F9E..9F = old elapsed
    UI->>UI: Lookup(prog, step_bitmask) -> jump display & internal elapsed (keep 60.76 s phase)
    UI->>ACU: Next 60.76 s tick -> Cmd 0x20 (W): 9E 2F 00 [adjusted_elapsed + 1]

    Note over UI,ACU: 4. Completion & Door Unlock
    ACU-->>UI: Cmd 0x60 (R): S[2]=0x1F, S[3]=prog -> UI shows "End"
    ACU-->>UI: Cmd 0x60 (R): S[1] bit 4=0 -> Red lock icon OFF
```

*(Note: Downward adaptive jumps via `0x2F94..0x2F95` + `Cmd 0x20` are fully verified. Whether mid-cycle time **increases**—such as unbalanced-load or extra-rinse extensions on longer wash programs—decrement `0x2F9E` directly or use another byte in `0x2F94..0x2F9F` remains to be confirmed with a continuous wash capture.)*

### D. Command `0x49` (Startup Identification / Handshake on Node `0x00`)

At power-on (`Spin & Drain L327`), the UI queries node `0x00` with `A5 EE 00 49 01 30 0D` and receives a 40-byte reply (`A5 EE 00 49 28 ...`) twice in succession. Under the expanded 520-character raw log buffer, the full 40-byte payload was captured without truncation for the first time, though a late-frame bit-slip prevented CRC verification; a clean CRC-valid capture is pending with the relaxed `handle_scl_rise` ISR fix.

#### Mixed run video comparison (historical reference)

Targeted frames from `photos/washing-machine-logs_program_run.mkv` were aligned
approximately with the local log clock using the recording's file timestamps.
The file span and video duration agree to about one second. The camera has no
visible wall clock, so the log times below are approximate.

| Video position | Approximate local time | Panel | Recovered phase near this time |
|---|---|---|---|
| `11:40` | `22:23:41` | Main Wash, `0:29` | `0x04` |
| `15:00` | `22:27:01` | Main Wash, `0:26` | `0x05` |
| `20:38` | `22:32:39` | Main Wash, `0:21` | Log gap |
| `20:39` | `22:32:40` | Rinse, `0:21` | Log gap |
| `20:40` | `22:32:41` | Rinse, `0:21` | Log gap |
| `20:41.5` | `22:32:43` | Rinse, `0:24` | Log gap |
| `32:54` | `22:44:55` | Rinse, `0:14` | `0x0B` |

The panel's three-minute increase occurred well inside the dashboard log gap.
The captured `0x3F` exchange near `22:25:00` was about 7 minutes 42 seconds
earlier, with the Main Wash indicator still lit. The two observed Main Wash
phase codes and the later Rinse phase code show that a panel stage can span
multiple internal codes. The exact Rinse entry code and `(program, step_mask)`
entry for Mixed remain to be recorded continuously.

---

## 4\. Opens (Unknowns, Unmapped Bits, & Future Research)

While core telemetry, state flags (`S[1]` Bit 4 door lock, `S[2] = 0x1F` cycle completion), program/temperature/spin decoding, Start trigger (`0x61 B[7]`), and the remaining-time shared-RAM architecture (`0x20` + `0x3F 0x2F94..0x2F9F`) are now established, the following items remain open for future captures:

1. **Cross-Program `(Program, 0x2F94 Step Bitmask)` & Preview-Duration Tables:**
   * *Status:* The runtime remaining-time mechanism (`Cmd 0x20` every `~60.76 s` + `Cmd 0x3F` `0x2F94..0x2F95` step bitmask) is solved and automatically corrects ESPHome within at most one minute on any program via `Cmd 0x20`. However, instantaneous adaptive jump mappings in `0x2F94..0x2F95` are only verified for `Spin & Drain` (`0x000F -> 2 min`) and `Rapid 30'` (`0x07FF -> 5 min`), and temperature-dependent preview durations are only mapped for `Synthetics` (`0x10`).
   * *Resolution Path:* Use the new `ACU Step Bitmask (Cmd 0x3F)` diagnostic sensor alongside sparse video captures on Mixed, Cotton, ECO 40-60, and Rinse & Spin to populate remaining `(program, step_mask)` jump entries and temperature-preview tables.
2. **Clean Boot Payloads (`0x3F 0x6012..0x6015` and `0x49` Node `0x00`):**
   * *Status:* Both the newly discovered boot read `0x3F 12 60 15 60` (`L331`) and the full 40-byte `0x49` startup reply (`L327`) had mid/tail bit-slips prior to the `handle_scl_rise` ISR fix.
   * *Resolution Path:* Record a short power-on capture with the updated ISR to obtain CRC-valid replies and decode their payload fields.
3. **Additional Option Byte `B[8]` & Extended Option Combinations:**
   * *Status:* `B[7]` is now verified as the Start trigger (`0x01 -> 0x02` in `0x61`). `B[8]` remained `0x01` in all captures so far; any rare option flags (e.g., Prewash or Rinse Hold on other models/programs) remain to be isolated.
4. **Advanced ACU Diagnostic Sub-Codes (`S[5]`):**
   * *Status:* Major error codes (`F01`–`F18`) in `S[4]` are decoded, but manufacturer diagnostic sub-codes in `S[5]` lack a full cross-reference.
5. **Multi-Stage Wash `S[3]` Phase Codes Beyond `0x03`:**
   * *Status:* Spin & Drain (`0x09`) phases `0x00`–`0x04` and cross-program completion (`S[2] = 0x1F`) are verified. On multi-stage wash programs (e.g., Mixed), `S[3]` codes `0x04`, `0x05`, and `0x0B` were observed before and after a dashboard gap and still need continuous panel-aligned verification.
