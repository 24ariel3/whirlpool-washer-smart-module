# Whirlpool / Indesit WINDY Platform I²C Protocol Specification

## 1\. Overview & Physical Architecture

This document details the reverse-engineered I²C protocol used for inter-board communication between the **User Interface (UI) board** (driven by an NXP/Freescale `MCF51AG96` microcontroller) and the **Main Appliance Control Unit (ACU)** (driven by a Renesas `RX130` microcontroller) on Whirlpool WINDY platform washing machines (e.g., 8kg Inverter models).

* **Bus Topology:** Multi-master / master-slave I²C bus tapped non-invasively via an ESP32 microcontroller (using high-impedance input pins `GPIO34` for SCL and `GPIO35` for SDA) powered via the main board's `C46 '+'` (12.7V–13.5V) DC rail through a Mini560 buck converter.  
* **Bus Quirks:** The ACU heavily utilizes **clock-stretching** on `SCL`. During clock-stretching transitions, slow rise times can cause edge-triggered GPIO interrupts to falsely register bit-level transitions or false Repeated Starts (`[Sr]`). This is robustly handled in our firmware via anti-glitch ISR double-sampling and automatic 1-bit clock-stretch shift recovery.

---

## 2\. Frame Structure & Checksum Algorithm

Every valid command frame transmitted between the UI and the Main ACU follows a strict packet layout:

\$\$\\text{Packet} \= \\underbrace{\\texttt{A5 EE}}\_{\\text{Sync Header}} ;\|; \\underbrace{\\texttt{NODE}}\_{\\text{Node/Ch}} ;\|; \\underbrace{\\texttt{CMD}}\_{\\text{Command ID}} ;\|; \\underbrace{\\texttt{LEN}}\_{\\text{Payload Length}} ;\|; \\underbrace{\\text{Payload Bytes \[0}\\dots\\text{LEN-1}\]}\_{\\text{Data Bytes}} ;\|; \\underbrace{\\texttt{CRC\_HI CRC\_LO}}\_{\\text{CRC-16}}\$\$

![\\text{Packet} = \\underbrace{\\texttt{A5 EE}}\_{\\text{Sync Header}} ;\|; \\underbrace{\\texttt{NODE}}\_{\\text{Node/Ch}} ;\|; \\underbrace{\\texttt{CMD}}\_{\\text{Command ID}} ;\|; \\underbrace{\\texttt{LEN}}\_{\\text{Payload Length}} ;\|; \\underbrace{\\text{Payload Bytes \[0}\\dots\\text{LEN-1}\]}\_{\\text{Data Bytes}} ;\|; \\underbrace{\\texttt{CRC\_HI CRC\_LO}}\_{\\text{CRC-16}}][image1] 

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
| **`S[2]`** | Initial Runtime / Pause | `0x00`  `0x09`  `0x20` | • `0x00` \= Idle / Menu • Initial nominal runtime minutes when Start is pressed (e.g., `0x09` \= 9 min for Spin & Drain) • `0x20` \= Paused state indicator |
| **`S[3]`** | Sub-Cycle Phase | `0x00`  `0x01`  `0x02`  `0x03` | • `0x00` \= Sensing / Fill • `0x01` \= Washing / Active • `0x02` \= Rinsing • `0x03` \= Spinning / Final Drain phase |
| **`S[4]`** | Fault Code | `0x00`  `0x01`  `0x03`  `0x05`  `0x06`  `0x08`  `0x09`  `0x12`  `0x18` | • `0x00` \= No Fault (None) • `F01` \= Water Inlet / Relay • `F03` \= NTC Temp Sensor • `F05` \= Drain Pump / Water Filter Clogged • `F06` \= Door Lock / Motor Tach • `F08` \= Heating Element • `F09` \= Water Overflow • `F12` \= UI/ACU Communication Error • `F18` \= Excess Foam / Suds |
| **`S[5]`** | Fault Sub-Code | `0x00` onwards | Detailed diagnostic sub-code associated with `S[4]`. |
| **`S[6]`** | Sync / Frame Counter | Increments / Varies | Internal protocol framing sync counter. |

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
| **`B[9]`** | **Primary Program ID** | `0x01` \= Mixed, `0x02` \= White, `0x03` \= Cotton, `0x04` \= ECO 40-60, `0x06` \= Sport, `0x07` \= Duvet, `0x08` \= Steam Refresh, `0x09` \= Spin & Drain, `0x0A` \= Rinse & Spin, `0x0C` \= Rapid 30', `0x0D` \= 20°C, `0x0E` \= Wool, `0x0F` \= Delicates, `0x10` \= Synthetics |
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
| Rapid 30' | `0x0C` | 0:30 | 30 |
| 20°C | `0x0D` | 1:50 | 110 |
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
| Rapid 30' | `0x0C` | Passed | Operator report |
| 20°C | `0x0D` | Passed | Operator report |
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
* **Current interpretation:** The firmware treats `(HI << 8) | LO` as elapsed cycle minutes and uses it to adjust its local countdown. Recovered examples include `9E 2F 00 00` and `9E 2F 00 04`. Synchronized panel observations are needed to verify the timer semantics and its relationship to adaptive remaining time.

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
2. **Additional Option Button Bitmasks:**  
   * *Status:* Options such as prewash, temperature profiles, and child lock have been tested on specific programs, but their exact individual bit flags inside `0x62` bytes `B[7]` and `B[8]` are not fully isolated across all 14 programs.  
3. **Advanced ACU Diagnostic Sub-Codes:**  
   * *Status:* Major error codes (`F01`–`F18`) are fully decoded, but minor manufacturer diagnostic sub-codes in `S[5]` for rare internal hardware faults (e.g., specific inverter driver overcurrent thresholds) lack a complete official documentation cross-reference.

[image1]: <data:image/png;base64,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>
