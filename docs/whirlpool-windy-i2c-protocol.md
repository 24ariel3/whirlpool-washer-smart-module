# Whirlpool / Indesit WINDY Platform I²C Protocol Specification

## 1\. Overview & Physical Architecture

This document details the reverse-engineered I²C protocol used for inter-board communication between the **User Interface (UI) board** (driven by an NXP/Freescale `MCF51AG96` microcontroller) and the **Main Appliance Control Unit (ACU)** (driven by a Renesas `RX130` microcontroller) on Whirlpool WINDY platform washing machines (e.g., 8kg Inverter models).

* **Bus Topology:** Multi-master / master-slave I²C bus tapped non-invasively via an ESP32 microcontroller (using high-impedance input pins `GPIO34` for SCL and `GPIO35` for SDA) powered via the main board's `C46 '+'` (12.7V–13.5V) DC rail through a Mini560 buck converter.  
* **Bus Quirks:** The ACU heavily utilizes **clock-stretching** on `SCL`. During clock-stretching transitions, slow rise times can cause edge-triggered GPIO interrupts to falsely register bit-level transitions or false Repeated Starts (`[Sr]`). This is robustly handled in our firmware via anti-glitch ISR double-sampling and automatic 1-bit clock-stretch shift recovery.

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
| **`S[0]`** | Base Mode | `0x85` | Machine active / powered ON status flag. |
| **`S[1]`** | State Flags | `Bit 3 (0x08)`  `Bit 4 (0x10)`  `Bit 7 (0x80)` | • **Door Closed:** `1` \= Closed, `0` \= Open • **Cycle Running / Active:** `1` \= Running, `0` \= Idle/Menu • **Paused / Door Locked:** `1` \= Paused / Locked |
| **`S[2]`** | Active Program / Pause | `0x00`  `0x01`  `0x09`  `0x20` | `0x00` in idle examples. During runs, `0x01` for Mixed and `0x09` for Spin & Drain match program ID `B[9]`. `0x20` indicates pause in the observed captures. Other programs still need verification. |
| **`S[3]`** | Sub-Cycle Phase | `0x00`–`0x05`, `0x0B` | Current firmware labels while running: `0x00` \= Sensing / Fill, `0x01` \= Washing / Active, `0x02` \= Rinsing, `0x03` \= Spinning / Drain. Mixed also shows `0x04`, `0x05`, and `0x0B`, whose meanings are open (section 4). |
| **`S[4]`** | Fault Code | `0x00`  `0x01`  `0x03`  `0x05`  `0x06`  `0x08`  `0x09`  `0x12`  `0x18` | • `0x00` \= No Fault (None) • `F01` \= Water Inlet / Relay • `F03` \= NTC Temp Sensor • `F05` \= Drain Pump / Water Filter Clogged • `F06` \= Door Lock / Motor Tach • `F08` \= Heating Element • `F09` \= Water Overflow • `F12` \= UI/ACU Communication Error • `F18` \= Excess Foam / Suds |
| **`S[5]`** | Fault Sub-Code | `0x00` onwards | Detailed diagnostic sub-code associated with `S[4]`. |
| **`S[6]`** | Undecoded Status Byte | Varies | In the Mixed capture this byte rose from `0x21` to `0x26` and fell to `0x23` before the log gap. It also alternated between adjacent values within seconds. Its meaning remains open. |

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
| **`B[6]`** | **Sub-Program Variant** | Program variant ID (shifts when options modify cycle profile) |
| **`B[7..8]`** | **Reserved Flags** | Typically `0x01 0x01` |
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

### C. Command `0x20` (ACU Elapsed / Sub-Cycle Timer Frame)

* **Format:** `A5 EE 01 20 04 9E 2F [HI] [LO] [CRC_HI] [CRC_LO]`  
* **Current interpretation:** The trailing word may represent elapsed cycle minutes. The logged `9E 2F 00 04` write appears 239 seconds after the first recovered running status in `cycle-start-pause-i2c-log.txt`. The Rapid 30′ capture contains only a pre-Start `9E 2F 00 00` write.
* **Firmware estimate:** The local countdown starts at the first running status of the cycle and advances after each full minute of active time. Pause freezes the clock. During the observed Rapid 30′ startup gap, `S[2]=0x0B` and `S[3]=0x00` keep the countdown, Running state, and Sensing / Fill phase after the first active status. The `0x1F` completion marker clears the estimate. ESPHome labels the basis in `Remaining Time Source`.
* **Elapsed diagnostic:** A CRC-valid node `0x01` sample with prefix `9E 2F` must arrive while the cycle clock is running. The numeric diagnostic stays unavailable until then and resets between cycles. A progressing sample can advance the estimate within the nominal duration. Duplicate or regressive values cannot rewind the countdown. Synchronized panel observations are still needed to explain adaptive remaining time.

### D. Command `0x3F` (Undecoded Exchange)

Earlier logs showed `0x3F` around startup. The Mixed run capture also contains
CRC-valid `0x3F` writes with payloads `1A 2F 1B 2F` and `94 2F 9F 2F` at
`22:25:00`, near the move from phase `0x04` to `0x05`. The first write has a
CRC-valid `0x3F` reply with payload `2F 94`, also seen at startup. The second
reply is damaged in this capture.

The write payloads resemble pairs of little-endian addresses. The first would
span `0x2F1A` through `0x2F1B`, matching the two-byte reply length. The second
would span `0x2F94` through `0x2F9F`, which includes `0x2F9E`, the value suggested
by the `9E 2F` prefix in `0x20`. This is a hypothesis to test with a complete
second reply and timestamped panel readings. The field meanings remain open.

#### Mixed run video comparison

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
multiple internal codes. The exact Rinse entry code and timing packet remain
unverified.

---

## 4\. Opens (Unknowns, Unmapped Bits, & Future Research)

While the core telemetry, state flags, program mapping, and option registers are fully operational, the following items remain unmapped or open for future exploration:

1. **Exact 7-Segment Digit / `HH:MM` Stream:**  
   * *Status:* A direct preview-duration or remaining-time field has not been
     established. In `washing-machine-logs_temperature_sweep.txt`, the 14 recovered
     configuration payloads vary only in `B[0]`, while all 25 recovered `0x60`
     status responses are identical. Configuration byte `B[6]` stays `0x11`.
     The paired Synthetics sweep above confirms that panel preview duration
     varies with temperature even when the other recovered fields stay fixed.
     The firmware now uses the observed previews as its Synthetics baseline.
     Where the panel calculates its preview and whether other bus traffic
     contributes to it still require verification.
   * *Resolution Path:* For each available program/temperature setting, pair an
     image of the selected temperature with an image of the settled duration
     after the menu closes. Record absolute displayed minutes, program ID,
     temperature code, spin, option states, and CRC-valid packets. Hold spin and
     options fixed within each program's sweep, record any automatic setting
     changes, and repeat the initial setting as a consistency check. Capture
     startup through the settled preview as well. Older startup `0x49` messages
     declare a 40-byte payload but are incomplete in the raw logs, and the current
     raw text accumulation limit is 220 characters. The firmware marks clipped
     records with `[truncated]` before `[P]` and tracks repeated starts
     independently of that text limit. Obtain complete startup
     messages before drawing conclusions about the full bus contents. Use the
     paired observations to test candidate timing fields or calibrate a
     program/temperature-based preview model.
   * *Running evidence:* The Mixed log `washing-machine-logs_program_run.txt`
     spans `22:23:37` to `22:44:57` with a dashboard reconnect gap of 17 minutes
     41 seconds. The 163 recovered configuration replies are identical. ESPHome
     reports `0:29` down to `0:26` on minute ticks while its elapsed sensor
     stays at `20 min`. After reconnect those values are `0:14` and `44 min`.
     These are firmware readings. The retained raw log yields no CRC-valid
     `0x20` frame. The video places the Rinse transition and `0:21` to `0:24`
     increase inside the gap. Capture the panel and bus continuously across
     this transition, including auxiliary replies.
2. **Additional Option Button Bitmasks:**  
   * *Status:* Options such as prewash, temperature profiles, and child lock have been tested on specific programs, but their exact individual bit flags inside `0x62` bytes `B[7]` and `B[8]` are not fully isolated across all 14 programs.  
3. **Advanced ACU Diagnostic Sub-Codes:**  
   * *Status:* Major error codes (`F01`–`F18`) are fully decoded, but minor manufacturer diagnostic sub-codes in `S[5]` for rare internal hardware faults (e.g., specific inverter driver overcurrent thresholds) lack a complete official documentation cross-reference.
4. **Wash phase meanings and cycle completion**
   * *Status:* Running captures contain `0x60 S[3]` codes `0x00` through `0x05`
     and `0x0B`. The exact boundaries and meanings remain provisional. `0x02`
     appeared briefly during Spin & Drain, and `0x03` followed with spin set to
     0 RPM. In Mixed, the panel still showed Main Wash across `0x04` and `0x05`
     and showed Rinse during the later `0x0B`. The log gap hides Rinse entry.
     Separate drain, spin, and cycle-complete indications remain unverified.
   * *Resolution path:* Record a full wash from start through completion. Align
     CRC-valid status frames with the panel indicators and observed fill,
     wash, rinse, drain, and spin transitions.
