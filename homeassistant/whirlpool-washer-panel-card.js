/**
 * Whirlpool Washer Panel Card (FFB 8248 BV IL — FreshCare+ Big Digit / WINDY)
 * Zero-dependency Home Assistant Lovelace Custom Card (ES Module + Shadow DOM + Inline SVG)
 *
 * Mirrors the physical Whirlpool FFB 8248 BV IL front fascia with an adaptive
 * Hybrid Smart Fascia layout, live ESPHome I2C telemetry, and hardware-safe
 * 2-step hold confirmations.
 */

export const CARD_VERSION = "1.1.6";
export const CARD_TAG = "whirlpool-washer-panel-card";

/**
 * Authoritative ESPHome entity definitions matching firmware/washer-smart-module.yaml.
 * Every entity ID is resolved as `${domain}.${entity_prefix}${suffix}` unless overridden
 * via `config.entities[key]`.
 */
export const ENTITY_DEFINITIONS = Object.freeze({
  // Core cycle sensors
  cycle_state: { domain: "sensor", suffix: "cycle_state" },
  program: { domain: "sensor", suffix: "program" },
  washing_phase: { domain: "sensor", suffix: "washing_phase" },
  remaining_time_formatted: { domain: "sensor", suffix: "remaining_time_formatted" },
  remaining_time: { domain: "sensor", suffix: "remaining_time" },
  program_runtime: { domain: "sensor", suffix: "program_runtime" },
  cycle_progress: { domain: "sensor", suffix: "cycle_progress" },
  start_delay_remaining_formatted: { domain: "sensor", suffix: "start_delay_remaining_formatted" },
  start_delay_remaining: { domain: "sensor", suffix: "start_delay_remaining" },
  start_delay: { domain: "sensor", suffix: "start_delay" },
  temperature: { domain: "sensor", suffix: "temperature" },
  spin_speed: { domain: "sensor", suffix: "spin_speed" },
  intensive_rinse: { domain: "sensor", suffix: "intensive_rinse" },
  clean_soil_level: { domain: "sensor", suffix: "clean_soil_level" },
  water_temperature: { domain: "sensor", suffix: "water_temperature" },
  fault_code: { domain: "sensor", suffix: "fault_code" },

  // Binary indicators
  door_closed: { domain: "binary_sensor", suffix: "door_closed" },
  door_locked: { domain: "binary_sensor", suffix: "door_locked" },
  freshcare: { domain: "binary_sensor", suffix: "freshcare" },
  freshcare_running: { domain: "binary_sensor", suffix: "freshcare_running" },
  start_delay_active: { domain: "binary_sensor", suffix: "start_delay_active" },
  key_lock: { domain: "binary_sensor", suffix: "key_lock" },
  fault_active: { domain: "binary_sensor", suffix: "fault_active" },
  no_water: { domain: "binary_sensor", suffix: "no_water" },
  water_filter_clogged: { domain: "binary_sensor", suffix: "water_filter_clogged" },
  piezo_buzzer_active: { domain: "binary_sensor", suffix: "piezo_buzzer_active" },
  timer_hold_or_rebalancing: { domain: "binary_sensor", suffix: "timer_hold_or_rebalancing" },
  controller_online: { domain: "binary_sensor", suffix: "controller_online" },
  i2c_bus_active: { domain: "binary_sensor", suffix: "i2c_bus_active" },

  // Interactive momentary control buttons
  btn_power_toggle: { domain: "button", suffix: "power_toggle" },
  btn_cancel_cycle: { domain: "button", suffix: "cancel_cycle_3s_power_hold" },
  btn_start_pause: { domain: "button", suffix: "start_pause" },
  btn_temperature: { domain: "button", suffix: "temperature" },
  btn_spin_speed: { domain: "button", suffix: "spin_speed" },
  btn_intensive_rinse: { domain: "button", suffix: "intensive_rinse" },
  btn_freshcare: { domain: "button", suffix: "freshcare" },
  btn_start_delay: { domain: "button", suffix: "start_delay" },
  btn_cancel_start_delay: { domain: "button", suffix: "cancel_start_delay" },
  btn_clean_soil_level: { domain: "button", suffix: "clean_soil_level" },
  btn_child_lock: { domain: "button", suffix: "child_lock_toggle_3s_hold" },
  buzzer_melody: { domain: "select", suffix: "buzzer_melody" },
  btn_play_melody: { domain: "button", suffix: "play_melody" },

  // Diagnostic sensors & buttons
  acu_firmware_version: { domain: "sensor", suffix: "acu_firmware_version" },
  last_stored_fault: { domain: "sensor", suffix: "last_stored_fault" },
  unverified_alert_flag: { domain: "binary_sensor", suffix: "unverified_alert_flag" },
  protocol_anomaly_latch: { domain: "sensor", suffix: "protocol_anomaly_latch" },
  remaining_time_source: { domain: "sensor", suffix: "remaining_time_source" },
  acu_elapsed_time: { domain: "sensor", suffix: "acu_elapsed_time_cmd_0x20" },
  acu_step_bitmask: { domain: "sensor", suffix: "acu_step_bitmask_cmd_0x3f" },
  i2c_sniffer_diagnostics: { domain: "sensor", suffix: "i2c_sniffer_diagnostics" },
  wifi_signal: { domain: "sensor", suffix: "wi_fi_signal" },
  uptime: { domain: "sensor", suffix: "uptime" },
  btn_demo_enter: { domain: "button", suffix: "demo_mode_dual_hold_10s" },
  btn_demo_exit: { domain: "button", suffix: "demo_mode_exit_hold_3_5s" },
  btn_reset_i2c: { domain: "button", suffix: "reset_i2c_diagnostics" },
  btn_restart: { domain: "button", suffix: "restart_controller" },
});

/**
 * Physical 14-program rotary dial map (0 deg = 12 o'clock, clockwise) matching
 * the real Whirlpool FFB 8248 BV IL front fascia geometry and horizontal leader lines.
 */
const DIAL_PROGRAMS = Object.freeze([
  { name: "Mixed", angle: 0, side: "top", y: 24, phases: [1, 1, 1], accent: false },
  { name: "White", angle: 22.5, side: "right", y: 42, phases: [1, 1, 1], accent: false },
  { name: "Cotton", angle: 45, side: "right", y: 69, phases: [1, 1, 1], accent: false },
  { name: "ECO 40-60", angle: 67.5, side: "right", y: 97, phases: [1, 1, 1], accent: false },
  { name: "Sport", angle: 112.5, side: "right", y: 159, phases: [1, 1, 1], accent: false },
  { name: "Duvet", angle: 135, side: "right", y: 187, phases: [1, 1, 1], accent: false },
  { name: "Steam Refresh", angle: 157.5, side: "right", y: 215, phases: [1, 0, 0], accent: true },
  { name: "Spin & Drain", angle: 180, side: "bottom", y: 240, phases: [0, 0, 1], accent: false },
  { name: "Rinse & Spin", angle: 202.5, side: "left", y: 215, phases: [0, 1, 1], accent: false },
  { name: "Rapid 30'", angle: 225, side: "left", y: 187, phases: [1, 1, 1], accent: false },
  { name: "20°C", angle: 247.5, side: "left", y: 159, phases: [1, 1, 1], accent: false },
  { name: "Wool", angle: 292.5, side: "left", y: 97, phases: [1, 1, 1], accent: false },
  { name: "Delicates", angle: 315, side: "left", y: 69, phases: [1, 1, 0], accent: false },
  { name: "Synthetics", angle: 337.5, side: "left", y: 42, phases: [1, 1, 1], accent: false },
]);

const PROGRAM_BY_NAME = Object.freeze(
  Object.fromEntries(DIAL_PROGRAMS.map((p) => [p.name, p]))
);

/**
 * 7-segment bitmaps: [a, b, c, d, e, f, g]
 *  aaa
 * f   b
 *  ggg
 * e   c
 *  ddd
 */
const SEG7_MAP = Object.freeze({
  "0": [1, 1, 1, 1, 1, 1, 0],
  "1": [0, 1, 1, 0, 0, 0, 0],
  "2": [1, 1, 0, 1, 1, 0, 1],
  "3": [1, 1, 1, 1, 0, 0, 1],
  "4": [0, 1, 1, 0, 0, 1, 1],
  "5": [1, 0, 1, 1, 0, 1, 1],
  "6": [1, 0, 1, 1, 1, 1, 1],
  "7": [1, 1, 1, 0, 0, 0, 0],
  "8": [1, 1, 1, 1, 1, 1, 1],
  "9": [1, 1, 1, 1, 0, 1, 1],
  "A": [1, 1, 1, 0, 1, 1, 1],
  "E": [1, 0, 0, 1, 1, 1, 1],
  "F": [1, 0, 0, 0, 1, 1, 1],
  "n": [0, 0, 1, 0, 1, 0, 1],
  "d": [0, 1, 1, 1, 1, 0, 1],
  "O": [1, 1, 1, 1, 1, 1, 0],
  "o": [0, 0, 1, 1, 1, 0, 1],
  "h": [0, 0, 1, 0, 1, 1, 1],
  "t": [0, 0, 0, 1, 1, 1, 1],
  "-": [0, 0, 0, 0, 0, 0, 1],
  " ": [0, 0, 0, 0, 0, 0, 0],
});

const WASH_PHASES = new Set([
  "Entrapment / Startup",
  "Sensing / Fill",
  "Washing / Main Wash",
  "Washing / Drain",
  "Washing / Active",
  "Demo Mode (Wash)",
]);

const RINSE_PHASES = new Set([
  "Rinsing",
  "Demo Mode (Rinse)",
]);

const SPIN_PHASES = new Set([
  "Spinning / Drain",
  "Final Spin / Drain",
  "Coast Down",
  "Draining / Startup",
]);

const ACTIVE_CANCELABLE_STATES = new Set([
  "Running",
  "Paused",
  "Start Delay",
  "FreshCare+",
  "Demo Mode",
  "Autotest / Service",
  "Fault",
]);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function isUnavailable(stateObj) {
  if (!stateObj) return true;
  const s = String(stateObj.state ?? "").toLowerCase();
  return s === "unavailable" || s === "unknown" || s === "";
}

function buildSeg7DigitSvg(xOffset, ch) {
  const segs = SEG7_MAP[ch] || SEG7_MAP[" "];
  const cls = (idx) => (segs[idx] ? "seg on" : "seg");
  return `
    <g transform="translate(${xOffset}, 0)">
      <polygon class="${cls(0)}" points="4,2 22,2 19,6 7,6"/>
      <polygon class="${cls(1)}" points="23,3 25,5 24,22 21,24 19,21 20,7"/>
      <polygon class="${cls(2)}" points="21,26 24,28 23,45 21,47 18,43 19,29"/>
      <polygon class="${cls(3)}" points="6,44 18,44 20,48 3,48"/>
      <polygon class="${cls(4)}" points="2,28 5,26 7,29 6,43 2,47 1,45"/>
      <polygon class="${cls(5)}" points="3,5 5,3 8,7 7,21 4,24 2,22"/>
      <polygon class="${cls(6)}" points="5,25 8,23 19,23 21,25 18,27 7,27"/>
    </g>`;
}

function renderSeg7Display(text, showColon, powered) {
  const clean = String(text ?? "    ").slice(0, 4).padStart(4, " ");
  const chars = [clean[0], clean[1], clean[2], clean[3]];
  const colonCls = showColon ? "seg on" : "seg";
  return `
    <svg class="seg7-svg ${powered ? "powered" : "off"}" viewBox="0 0 124 50" role="img" aria-label="${escapeHtml(text || "Off")}">
      ${buildSeg7DigitSvg(2, chars[0])}
      ${buildSeg7DigitSvg(30, chars[1])}
      <circle class="${colonCls}" cx="62" cy="17" r="2.5"/>
      <circle class="${colonCls}" cx="62" cy="34" r="2.5"/>
      ${buildSeg7DigitSvg(68, chars[2])}
      ${buildSeg7DigitSvg(96, chars[3])}
    </svg>`;
}

function renderDialSvg(activeProgramName, continuousAngleDeg, isPowered) {
  const cx = 194;
  const cy = 128;
  const dotR = 54;

  const itemsSvg = DIAL_PROGRAMS.map((p) => {
    const rad = ((p.angle - 90) * Math.PI) / 180;
    const dx = cx + dotR * Math.cos(rad);
    const dy = cy + dotR * Math.sin(rad);
    const isActive = isPowered && activeProgramName === p.name;
    const cls = [
      "dial-item",
      isActive ? "active" : "",
      p.accent ? "teal" : "",
    ]
      .filter(Boolean)
      .join(" ");

    let linePath = "";
    let labelX = cx;
    let labelY = p.y;
    let anchor = "middle";

    if (p.side === "top") {
      linePath = `M ${dx.toFixed(1)},${dy.toFixed(1)} L ${cx},${p.y + 8}`;
      labelX = cx;
      labelY = p.y;
      anchor = "middle";
    } else if (p.side === "bottom") {
      linePath = `M ${dx.toFixed(1)},${dy.toFixed(1)} L ${cx},${p.y - 12}`;
      labelX = cx;
      labelY = p.y;
      anchor = "middle";
    } else if (p.side === "right") {
      const targetX = 286;
      const kneeX = dx + 4;
      linePath = `M ${dx.toFixed(1)},${dy.toFixed(1)} L ${kneeX.toFixed(1)},${p.y} L ${targetX},${p.y}`;
      labelX = targetX + 6;
      labelY = p.y + 3.5;
      anchor = "start";
    } else {
      const targetX = 102;
      const kneeX = dx - 4;
      linePath = `M ${dx.toFixed(1)},${dy.toFixed(1)} L ${kneeX.toFixed(1)},${p.y} L ${targetX},${p.y}`;
      labelX = targetX - 6;
      labelY = p.y + 3.5;
      anchor = "end";
    }

    return `
      <g class="${cls}" data-dial-prog="${escapeHtml(p.name)}">
        <path class="dial-leader" d="${linePath}"/>
        <circle class="dial-dot" cx="${dx.toFixed(1)}" cy="${dy.toFixed(1)}" r="${isActive ? "3.2" : "2.1"}"/>
        <text class="dial-label" x="${labelX}" y="${labelY}" text-anchor="${anchor}">${escapeHtml(p.name)}</text>
      </g>`;
  }).join("");

  return `
    <svg class="dial-svg" viewBox="0 0 388 254" role="img" aria-label="Program selector dial (read-only): ${escapeHtml(activeProgramName || "None")}">
      <defs>
        <radialGradient id="whirlpool-knob-face" cx="42%" cy="35%" r="68%">
          <stop offset="0%" stop-color="#f3f5f8"/>
          <stop offset="32%" stop-color="#d5dbe3"/>
          <stop offset="68%" stop-color="#a7b0bc"/>
          <stop offset="100%" stop-color="#7c8591"/>
        </radialGradient>
        <linearGradient id="whirlpool-knob-sheen" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="rgba(255,255,255,0.65)"/>
          <stop offset="45%" stop-color="rgba(255,255,255,0.0)"/>
          <stop offset="60%" stop-color="rgba(0,0,0,0.08)"/>
          <stop offset="100%" stop-color="rgba(255,255,255,0.35)"/>
        </linearGradient>
        <radialGradient id="whirlpool-knob-collar" cx="50%" cy="50%" r="50%">
          <stop offset="76%" stop-color="#191d24"/>
          <stop offset="92%" stop-color="#2b313c"/>
          <stop offset="100%" stop-color="#0b0d11"/>
        </radialGradient>
        <filter id="whirlpool-knob-shadow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="3" stdDeviation="3.5" flood-color="#000000" flood-opacity="0.32"/>
        </filter>
      </defs>

      ${itemsSvg}

      <!-- Flanking button connector guide ticks (9:00 Power, 3:00 Start/Pause) -->
      <circle cx="${cx}" cy="${cy}" r="45" fill="url(#whirlpool-knob-collar)" filter="url(#whirlpool-knob-shadow)"/>
      <circle cx="${cx}" cy="${cy}" r="40" fill="url(#whirlpool-knob-face)" stroke="rgba(255,255,255,0.55)" stroke-width="1"/>
      <circle cx="${cx}" cy="${cy}" r="39" fill="url(#whirlpool-knob-sheen)"/>
      <circle cx="${cx}" cy="${cy}" r="36.5" fill="none" stroke="rgba(0,0,0,0.12)" stroke-width="0.7"/>

      <!-- Rotating brushed-silver indicator notch -->
      <g class="dial-rotor" data-slot="dial-rotor" style="transform: rotate(${continuousAngleDeg}deg); transform-origin: ${cx}px ${cy}px;">
        <rect x="${cx - 1.8}" y="${cy - 36}" width="3.6" height="14.5" rx="1.6" fill="#2c333d" stroke="rgba(255,255,255,0.55)" stroke-width="0.5"/>
        <circle data-slot="dial-rotor-dot" cx="${cx}" cy="${cy - 32.5}" r="1.1" fill="${isPowered ? "#38bdf8" : "#4b5563"}"/>
      </g>
    </svg>`;
}

const ICONS = Object.freeze({
  power: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"><path d="M12 3.2v8.2"/><path d="M6.4 6.6a8.2 8.2 0 1 0 11.2 0"/></svg>`,
  startPause: `<svg viewBox="0 0 28 20" fill="currentColor"><polygon points="3,2.5 16.5,10 3,17.5"/><rect x="19" y="3.2" width="2.5" height="13.6" rx="0.8"/><rect x="23.5" y="3.2" width="2.5" height="13.6" rx="0.8"/></svg>`,
  temp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 14.76V5a2 2 0 0 0-4 0v9.76a4 4 0 1 0 4 0Z"/><circle cx="12" cy="17.5" r="1.4" fill="currentColor" stroke="none"/></svg>`,
  spin: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 12c0-1.1.9-2 2-2 1.7 0 3 1.3 3 3 0 2.5-2 4.5-4.5 4.5C9.3 17.5 7 15.2 7 12.2 7 8.4 10.1 5.5 14 5.5c4.1 0 7 3 7 6.8 0 4.5-3.7 8.2-8.5 8.2-5 0-9-3.9-9-8.8 0-3.2 1.7-6.1 4.4-7.7"/></svg>`,
  rinse: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M8 5h8"/><path d="M12 5v2"/><path d="M10 9.5l-1.5 3M14 9.5l1.5 3M12 9.5v3.2M7.5 14.5l-1.5 3.2M10.5 15l-.8 3.2M13.5 15l.8 3.2M16.5 14.5l1.5 3.2"/></svg>`,
  delay: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.8 11.5A8 8 0 1 0 12 20"/><path d="M12 7.5v4.6l3 1.7"/><text x="15.2" y="21" font-size="8.2" font-weight="700" fill="currentColor" stroke="none" font-family="system-ui,sans-serif">h</text></svg>`,
  cancelX: `<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"><path d="M3.2 3.2l7.6 7.6M10.8 3.2l-7.6 7.6"/></svg>`,
  clean: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M8 5l2.2 1.3a3.5 3.5 0 0 0 3.6 0L16 5l3.5 2.6-1.8 3.2-1.7-.9V19H8V9.9l-1.7.9-1.8-3.2L8 5Z"/><path d="M12 9.8l.6 1.5 1.5.6-1.5.6-.6 1.5-.6-1.5-1.5-.6 1.5-.6.6-1.5Z" fill="currentColor" stroke="none"/></svg>`,
  key: `<svg viewBox="0 0 24 14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="17.5" cy="7" r="3.6"/><path d="M13.8 7H2.5M5.2 7v3M8.2 7v2.3"/></svg>`,
  phaseWash: `<svg viewBox="0 0 26 22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 5l2 13h16l2-13"/><path d="M4.2 9.5c2 1.4 3.8 1.4 5.8 0 2 1.4 4 1.4 6 0 2 1.4 3.8 1.4 5.8 0"/><circle cx="9.5" cy="14" r="1.3" fill="currentColor" stroke="none"/><circle cx="15.5" cy="13.5" r="1.8"/></svg>`,
  phaseRinse: `<svg viewBox="0 0 26 22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M11 3h4"/><path d="M9.5 7l-1.5 3M13 7v3.2M16.5 7l1.5 3M7.5 12.5l-2 4M11 13l-1 4M15 13l1 4M18.5 12.5l2 4"/></svg>`,
  phaseSpin: `<svg viewBox="0 0 26 22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4v11a4 4 0 0 0 4 4h8a4 4 0 0 0 4-4V4"/><path d="M13 11.5c0-.9.7-1.6 1.6-1.6 1.3 0 2.3 1 2.3 2.3 0 1.8-1.5 3.3-3.4 3.3-2.3 0-4-1.7-4-3.9 0-2.6 2.1-4.6 4.8-4.6"/></svg>`,
  doorLock: `<svg viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4.5" y="9.5" width="13" height="9.5" rx="2"/><path d="M7.5 9.5V6.8a3.5 3.5 0 0 1 7 0v2.7"/><circle cx="11" cy="14.2" r="1.2" fill="currentColor" stroke="none"/></svg>`,
  noWater: `<svg viewBox="0 0 24 22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 10h9a3 3 0 0 1 3 3v1.5"/><path d="M10 10V6.5M8 6.5h4"/><path d="M17 17.5c0 1.2-1 2-1.8 2s-1.8-.8-1.8-2c0-.9 1.8-2.8 1.8-2.8s1.8 1.9 1.8 2.8Z"/><path d="M4 4l16 14" stroke-width="2"/></svg>`,
  freshcare: `<svg viewBox="0 0 24 22" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 9.5A7.8 7.8 0 0 0 5.3 6.6M4.5 12.5a7.8 7.8 0 0 0 14.2 2.9"/><polyline points="19.8 5.5 19.6 9.7 15.6 9.3"/><polyline points="4.2 16.5 4.4 12.3 8.4 12.7"/><path d="M9.5 8.5l2.5 1 2.5-1 1.5 1.8-1.2 1.2v3.5h-5.6v-3.5L8 10.3l1.5-1.8Z"/></svg>`,
  filter: `<svg viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><rect x="4" y="4" width="14" height="14" rx="2"/><path d="M8 4v14M14 4v14M4 9h14M4 13h14"/></svg>`,
  service: `<svg viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 4.3a4 4 0 0 0-5.1 5.1L4.5 14.5a1.8 1.8 0 0 0 2.5 2.5l5.1-5.1a4 4 0 0 0 5.1-5.1l-2.3 2.3-2.5-2.5 2.3-2.3Z"/></svg>`,
  music: `<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 15V5l8-1.5V13.5"/><circle cx="6" cy="15" r="2.2"/><circle cx="14" cy="13.5" r="2.2"/></svg>`,
  chevron: `<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 8 10 12 14 8"/></svg>`,
});

const STYLES = `
:host {
  display: block;
  --wwp-card-bg: var(--ha-card-background, var(--card-background-color, #ffffff));
  --wwp-text: var(--primary-text-color, #1e242b);
  --wwp-muted: var(--secondary-text-color, #5f6c7b);
  --wwp-border: var(--divider-color, rgba(127, 138, 150, 0.24));
  --wwp-radius: var(--ha-card-border-radius, 14px);
  --wwp-accent: var(--primary-color, #0284c7);
  --wwp-teal: #0097a7;
  --wwp-red: #ff3b30;
  --wwp-amber: #f59e0b;
  --wwp-green: #22c55e;
  --wwp-glass-bg: #080a0e;
  --wwp-btn-bg: linear-gradient(180deg, #1b1f27 0%, #0f1218 100%);
  --wwp-btn-hover: linear-gradient(180deg, #272d38 0%, #161a22 100%);
  --wwp-btn-active: linear-gradient(180deg, #101319 0%, #1d222b 100%);
  font-family: var(--paper-font-body1_-_font-family, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif);
  color: var(--wwp-text);
  box-sizing: border-box;
}

*, *::before, *::after { box-sizing: border-box; }

ha-card, .card-shell {
  display: block;
  background: var(--wwp-card-bg);
  color: var(--wwp-text);
  border-radius: var(--wwp-radius);
  border: 1px solid var(--wwp-border);
  overflow: hidden;
  box-shadow: var(--ha-card-box-shadow, 0 2px 10px rgba(0,0,0,0.08));
}

.card-inner {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* Optional card title */
.card-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 4px;
  border-bottom: 1px solid var(--wwp-border);
}

.card-title {
  font-size: 1rem;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.state-badge {
  font-size: 0.72rem;
  font-weight: 600;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(127, 138, 150, 0.14);
  color: var(--wwp-muted);
  white-space: nowrap;
}
.state-badge.running { background: rgba(2, 132, 199, 0.16); color: #0ea5e9; }
.state-badge.freshcare { background: rgba(0, 151, 167, 0.18); color: #06b6d4; }
.state-badge.paused { background: rgba(245, 158, 11, 0.18); color: #d97706; }
.state-badge.alert { background: rgba(255, 59, 48, 0.18); color: var(--wwp-red); }
.state-badge.complete { background: rgba(34, 197, 94, 0.16); color: var(--wwp-green); }

/* Compact header bar (< 640px or show_dial: never) */
.compact-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.program-pill {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 12px;
  border-radius: 12px;
  background: rgba(127, 138, 150, 0.1);
  border: 1px solid var(--wwp-border);
  cursor: default;
}

.mini-dial-badge {
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, #edf0f4, #9ca6b3 72%, #6b7480);
  border: 2px solid #232830;
  position: relative;
  box-shadow: inset 0 1px 1px rgba(255,255,255,0.6), 0 1px 3px rgba(0,0,0,0.28);
}

.mini-dial-notch {
  position: absolute;
  inset: 0;
  transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
}
.mini-dial-notch::after {
  content: "";
  position: absolute;
  top: 2px;
  left: 50%;
  width: 2.4px;
  height: 9px;
  transform: translateX(-50%);
  border-radius: 2px;
  background: #1f252e;
}

.program-meta {
  min-width: 0;
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.program-name {
  font-size: 0.92rem;
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.program-name.teal { color: var(--wwp-teal); }

.program-sub {
  font-size: 0.69rem;
  color: var(--wwp-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Main Fascia Grid */
.fascia-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
  align-items: center;
}

.fascia-grid.wide {
  grid-template-columns: minmax(295px, 1.04fr) minmax(305px, 1fr);
  gap: 14px;
}

/* Left Rotary Dial Zone (Wide mode) */
.dial-zone {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 4px 2px 2px;
  border-radius: 12px;
  background: rgba(127, 138, 150, 0.05);
  border: 1px solid var(--wwp-border);
  user-select: none;
}

.dial-stage {
  position: relative;
  width: 100%;
  max-width: 392px;
}

.dial-svg {
  width: 100%;
  height: auto;
  display: block;
  cursor: default;
}

.dial-rotor {
  transition: transform 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

.dial-leader {
  fill: none;
  stroke: var(--wwp-muted);
  stroke-width: 0.9;
  opacity: 0.38;
  transition: opacity 0.25s, stroke 0.25s, stroke-width 0.25s;
}

.dial-dot {
  fill: var(--wwp-muted);
  opacity: 0.45;
  transition: opacity 0.25s, fill 0.25s;
}

.dial-label {
  font-size: 9.8px;
  font-weight: 500;
  fill: var(--wwp-muted);
  opacity: 0.78;
  transition: opacity 0.25s, fill 0.25s;
}

.dial-item.teal .dial-label {
  fill: var(--wwp-teal);
  opacity: 0.92;
}

.dial-item.active .dial-leader {
  stroke: var(--wwp-accent);
  stroke-width: 1.5;
  opacity: 1;
}
.dial-item.active .dial-dot {
  fill: var(--wwp-accent);
  opacity: 1;
}
.dial-item.active .dial-label {
  fill: var(--wwp-text);
  font-weight: 700;
  opacity: 1;
}
.dial-item.teal.active .dial-leader { stroke: var(--wwp-teal); }
.dial-item.teal.active .dial-dot { fill: var(--wwp-teal); }
.dial-item.teal.active .dial-label { fill: var(--wwp-teal); }

.dial-readonly-tag {
  font-size: 0.64rem;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--wwp-muted);
  opacity: 0.72;
  margin-top: -2px;
  margin-bottom: 3px;
}

/* Physical Flanking Buttons (Power 9:00 & Start/Pause 3:00) */
.hw-btn {
  appearance: none;
  border: 1px solid var(--wwp-border);
  background: linear-gradient(180deg, rgba(255,255,255,0.09) 0%, rgba(127,138,150,0.08) 100%);
  color: var(--wwp-text);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.1s ease, background 0.18s ease, box-shadow 0.2s ease, border-color 0.2s ease, opacity 0.2s ease;
  -webkit-tap-highlight-color: transparent;
}

.hw-btn:hover:not(:disabled) {
  border-color: rgba(148, 163, 184, 0.55);
  background: linear-gradient(180deg, rgba(255,255,255,0.16) 0%, rgba(127,138,150,0.14) 100%);
}

.hw-btn:active:not(:disabled), .hw-btn.pressed {
  transform: scale(0.95);
}

.hw-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.hw-btn.flank {
  position: absolute;
  top: 50.4%;
  transform: translateY(-50%);
  width: 22.5%;
  height: 15.8%;
  border-radius: 7px;
  background: var(--wwp-card-bg);
  box-shadow: 0 1px 4px rgba(0,0,0,0.16), inset 0 1px 0 rgba(255,255,255,0.22);
}

.hw-btn.flank:active:not(:disabled), .hw-btn.flank.pressed {
  transform: translateY(-50%) scale(0.95);
}

.hw-btn.flank.power {
  left: 14.5%;
  border-top-right-radius: 16px;
  border-bottom-right-radius: 16px;
}

.hw-btn.flank.start-pause {
  right: 14.5%;
  border-top-left-radius: 16px;
  border-bottom-left-radius: 16px;
}

.hw-btn.compact-action {
  width: 46px;
  height: 42px;
  border-radius: 11px;
  flex-shrink: 0;
  box-shadow: 0 1px 3px rgba(0,0,0,0.12);
}

.hw-btn svg {
  width: 20px;
  height: 20px;
  display: block;
}

.hw-btn.power.cancel-mode {
  border-color: rgba(255, 59, 48, 0.5);
  color: var(--wwp-red);
}

/* Backlit white Start/Pause LED */
.hw-btn.start-pause.led-solid {
  background: #141922;
  border-color: rgba(255, 255, 255, 0.48);
  color: #ffffff;
  box-shadow: 0 0 12px rgba(255, 255, 255, 0.35), inset 0 0 8px rgba(255, 255, 255, 0.16);
}

.hw-btn.start-pause.led-blink {
  background: #141922;
  border-color: rgba(255, 255, 255, 0.35);
  color: #ffffff;
  animation: wwp-start-blink 1.4s ease-in-out infinite;
}

.hw-btn.start-pause.led-off {
  color: var(--wwp-muted);
}

@keyframes wwp-start-blink {
  0%, 100% {
    box-shadow: 0 0 12px rgba(255, 255, 255, 0.42), inset 0 0 8px rgba(255, 255, 255, 0.18);
    color: #ffffff;
  }
  50% {
    box-shadow: 0 0 2px rgba(255, 255, 255, 0.08);
    color: rgba(255, 255, 255, 0.32);
  }
}

/* Right Zone: Iconic Chrome-Trimmed Glossy Black Bezel */
.bezel-column {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bezel-frame {
  padding: 2.5px;
  border-radius: 13px;
  background: linear-gradient(145deg, #e2e8f0 0%, #94a3b8 38%, #64748b 65%, #cbd5e1 100%);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.7);
}

.bezel-grid {
  display: grid;
  grid-template-columns: 74px 1fr 76px;
  min-height: 194px;
  border-radius: 10.5px;
  overflow: hidden;
  background: var(--wwp-glass-bg);
}

.bezel-col {
  display: grid;
  grid-template-rows: repeat(3, 1fr);
  background: #06080b;
  gap: 1px;
}

.bezel-col.left {
  border-right: 1px solid rgba(255, 255, 255, 0.11);
}

.bezel-col.right {
  border-left: 1px solid rgba(255, 255, 255, 0.11);
}

.bezel-btn {
  appearance: none;
  border: 0;
  background: var(--wwp-btn-bg);
  color: rgba(255, 255, 255, 0.9);
  padding: 5px 4px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  position: relative;
  transition: background 0.15s ease, opacity 0.15s ease;
  -webkit-tap-highlight-color: transparent;
}

.bezel-btn:hover:not(:disabled) {
  background: var(--wwp-btn-hover);
}

.bezel-btn:active:not(:disabled), .bezel-btn.pressed {
  background: var(--wwp-btn-active);
  box-shadow: inset 0 0 0 1px rgba(56, 189, 248, 0.32), inset 0 2px 6px rgba(0, 0, 0, 0.55);
}

.bezel-btn:active:not(:disabled) svg, .bezel-btn.pressed svg {
  transform: scale(0.93);
}

.bezel-btn:disabled {
  opacity: 0.48;
  cursor: not-allowed;
}

.bezel-btn.locked-cue {
  opacity: 0.52;
}

.bezel-btn svg {
  width: 21px;
  height: 21px;
  display: block;
  color: rgba(255, 255, 255, 0.92);
  transition: transform 0.1s ease;
}

.bezel-val {
  font-size: 0.66rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: rgba(255, 255, 255, 0.56);
  line-height: 1.05;
  text-align: center;
  max-width: 68px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bezel-btn.active-opt .bezel-val {
  color: #38bdf8;
}

.bezel-btn.freshcare-running .bezel-val {
  color: #22d3ee;
  animation: wwp-pulse-opacity 1s ease-in-out infinite;
}

.fc-box {
  border: 1px solid rgba(255, 255, 255, 0.72);
  border-radius: 3px;
  padding: 1.5px 4px;
  font-size: 0.54rem;
  font-weight: 800;
  line-height: 1.05;
  letter-spacing: 0.04em;
  text-align: center;
  color: #ffffff;
}

.bezel-btn.active-opt .fc-box {
  border-color: #38bdf8;
  box-shadow: 0 0 8px rgba(56, 189, 248, 0.45);
}

/* Split Middle-Right Start Delay / Clear & Bottom-Right Clean+ / Key Lock (3 sec) Cells */
.delay-cancel-cell,
.clean-lock-cell {
  display: flex;
  flex-direction: column;
  background: var(--wwp-btn-bg);
}

.delay-cancel-cell .bezel-btn.delay-main,
.clean-lock-cell .bezel-btn.clean-main {
  flex: 1;
  padding: 3px 4px 2px;
  gap: 1px;
}

.delay-cancel-cell .bezel-btn.delay-main svg,
.clean-lock-cell .bezel-btn.clean-main svg {
  width: 18px;
  height: 18px;
}

.delay-cancel-subbtn,
.keylock-subbtn {
  appearance: none;
  border: 0;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.04);
  color: rgba(255, 255, 255, 0.76);
  padding: 3px 4px;
  font-size: 0.6rem;
  font-weight: 700;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  transition: background 0.15s ease, color 0.15s ease, opacity 0.15s ease;
  -webkit-tap-highlight-color: transparent;
}

.delay-cancel-subbtn:hover:not(:disabled),
.keylock-subbtn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.14);
  color: #ffffff;
}

.delay-cancel-subbtn:disabled {
  opacity: 0.28;
  color: rgba(255, 255, 255, 0.45);
  cursor: default;
}

.delay-cancel-subbtn.hold-disabled:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.delay-cancel-subbtn.armed-idle {
  background: rgba(245, 158, 11, 0.22);
  color: #fbbf24;
}

.delay-cancel-subbtn.armed-idle:hover:not(:disabled) {
  background: rgba(245, 158, 11, 0.34);
  color: #fde68a;
}

.delay-cancel-subbtn.armed-active {
  background: rgba(255, 59, 48, 0.22);
  color: #ff6b63;
}

.delay-cancel-subbtn.armed-active:hover:not(:disabled) {
  background: rgba(255, 59, 48, 0.34);
  color: #ff9a94;
}

.delay-cancel-subbtn.locked-cue {
  opacity: 0.42;
}

.delay-cancel-subbtn svg {
  width: 9px;
  height: 9px;
  flex-shrink: 0;
}

.keylock-subbtn.locked {
  background: rgba(245, 158, 11, 0.24);
  color: #fbbf24;
}

.keylock-subbtn:disabled {
  opacity: 0.48;
  cursor: not-allowed;
}

.slot-empty:empty {
  display: none;
}

.keylock-subbtn svg {
  width: 14px;
  height: 9px;
}

/* Center Glossy Black Glass Screen */
.glass-screen {
  position: relative;
  background: radial-gradient(circle at 50% 44%, #131720 0%, #07090d 72%, #040507 100%);
  padding: 10px 10px 8px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  align-items: center;
  overflow: hidden;
  user-select: none;
}

.glass-screen::before {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(125deg, rgba(255, 255, 255, 0.075) 0%, rgba(255, 255, 255, 0.015) 36%, transparent 38%);
  pointer-events: none;
}

.glass-screen.fault-glow {
  box-shadow: inset 0 0 22px rgba(255, 59, 48, 0.28);
}

/* Real FFB 8248 BV IL Glass Layout (confirmed by Session D 18:88 lamp test):
   Top row: [Service🔧] [Wash] [Rinse] [Spin] [DoorLock🔒] [NoWater🚰] [FreshCare+]
   Mid row: [Filter#]  |  18:88 Big Digits  |  [KeyLock🔑 / StartDelay🕒]
   Bottom : Subtitle */
.glass-top-row {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  min-height: 22px;
  z-index: 1;
}

.glass-top-group {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.glass-mid-row {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 2px 0;
  z-index: 1;
}

.glass-side-col {
  width: 18px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
}

.glass-side-col.left {
  align-self: flex-start;
  padding-top: 4px;
}

.phase-ico {
  width: 20px;
  height: 17px;
  color: rgba(255, 255, 255, 0.09);
  transition: color 0.25s ease, filter 0.25s ease;
}

.phase-ico.lit {
  color: #f8fafc;
  filter: drop-shadow(0 0 5px rgba(255, 255, 255, 0.65));
}

.phase-ico.active-pulse {
  color: #ffffff;
  filter: drop-shadow(0 0 7px rgba(255, 255, 255, 0.85));
  animation: wwp-pulse-opacity 1.5s ease-in-out infinite;
}

/* Big Digit 7-Segment SVG */
.digits-wrap {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px 0;
  z-index: 1;
}

.digits-wrap.blink .seg7-svg {
  animation: wwp-digit-blink 1.05s steps(2, start) infinite;
}

.seg7-svg {
  width: 100%;
  max-width: 142px;
  height: auto;
  display: block;
}

.seg7-svg .seg {
  fill: rgba(255, 255, 255, 0.032);
  transition: fill 0.18s ease;
}

.seg7-svg.off .seg {
  fill: rgba(255, 255, 255, 0.018);
}

.seg7-svg .seg.on {
  fill: #f8fbff;
  filter: drop-shadow(0 0 4px rgba(226, 240, 255, 0.72));
}

.digits-wrap.alert-red .seg7-svg .seg.on {
  fill: #ff5247;
  filter: drop-shadow(0 0 6px rgba(255, 59, 48, 0.85));
}

.digits-wrap.offline .seg7-svg .seg.on {
  fill: rgba(148, 163, 184, 0.45);
  filter: none;
}

/* Glass LED Status Icons */
.glass-led {
  width: 16px;
  height: 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: rgba(255, 255, 255, 0.08);
  transition: color 0.2s ease, filter 0.2s ease;
}

.glass-led svg {
  width: 100%;
  height: 100%;
  display: block;
}

.glass-led.red-on {
  color: var(--wwp-red);
  filter: drop-shadow(0 0 6px rgba(255, 59, 48, 0.9));
}

.glass-led.red-blink {
  color: var(--wwp-red);
  filter: drop-shadow(0 0 7px rgba(255, 59, 48, 0.95));
  animation: wwp-digit-blink 0.9s steps(2, start) infinite;
}

.glass-led.white-on {
  color: #f8fafc;
  filter: drop-shadow(0 0 5px rgba(255, 255, 255, 0.7));
}

.glass-led.cyan-blink {
  color: #22d3ee;
  filter: drop-shadow(0 0 6px rgba(34, 211, 238, 0.9));
  animation: wwp-pulse-opacity 1.1s ease-in-out infinite;
}

.glass-led.amber-on {
  color: #fbbf24;
  filter: drop-shadow(0 0 5px rgba(251, 191, 36, 0.75));
}

/* Prefix / Missing-Entity Notice Banner */
.config-notice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 11px;
  border-radius: 10px;
  font-size: 0.76rem;
  font-weight: 600;
  line-height: 1.3;
  background: rgba(245, 158, 11, 0.14);
  border: 1px solid rgba(245, 158, 11, 0.45);
  color: var(--wwp-text);
}
.config-notice.error {
  background: rgba(255, 59, 48, 0.12);
  border-color: rgba(255, 59, 48, 0.44);
}
.config-notice code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.72rem;
  background: rgba(127, 138, 150, 0.16);
  padding: 1px 5px;
  border-radius: 4px;
}

.diag-v.warn {
  color: #d97706;
}

.phase-subtitle {
  font-size: 0.67rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: rgba(226, 232, 240, 0.78);
  text-align: center;
  max-width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  z-index: 1;
}
.phase-subtitle.alert { color: #ff6b63; }
.phase-subtitle.muted { color: rgba(148, 163, 184, 0.45); }

/* Printed Brand Footer under Bezel (wide mode) */
.brand-strip {
  display: flex;
  align-items: baseline;
  justify-content: flex-end;
  gap: 12px;
  padding: 0 4px;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--wwp-muted);
  user-select: none;
}
.brand-steam { color: var(--wwp-teal); }
.brand-kg { font-size: 0.78rem; color: var(--wwp-text); letter-spacing: 0.01em; }
.brand-sense { margin-right: auto; font-style: italic; font-weight: 600; letter-spacing: 0.02em; opacity: 0.8; }

/* Inline 2-Step Confirm & ESP32 Hold Progress Pill */
.safety-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 10px;
  background: rgba(245, 158, 11, 0.14);
  border: 1px solid rgba(245, 158, 11, 0.48);
  position: relative;
  overflow: hidden;
}

.safety-banner.danger {
  background: rgba(255, 59, 48, 0.13);
  border-color: rgba(255, 59, 48, 0.48);
}

.safety-banner.holding {
  background: rgba(2, 132, 199, 0.14);
  border-color: rgba(2, 132, 199, 0.48);
}

.safety-text {
  font-size: 0.8rem;
  font-weight: 600;
  line-height: 1.25;
}

.safety-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.safety-btn {
  appearance: none;
  border: 1px solid var(--wwp-border);
  border-radius: 8px;
  padding: 5px 11px;
  font-size: 0.76rem;
  font-weight: 700;
  cursor: pointer;
  background: var(--wwp-card-bg);
  color: var(--wwp-text);
}

.safety-btn.confirm {
  background: var(--wwp-red);
  border-color: var(--wwp-red);
  color: #ffffff;
}

.safety-btn.confirm.warn {
  background: #d97706;
  border-color: #d97706;
  color: #ffffff;
}

.safety-bar-track {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 3px;
  background: rgba(127, 138, 150, 0.2);
}

.safety-bar-fill {
  height: 100%;
  width: 100%;
  background: var(--wwp-amber);
  transform-origin: left center;
}

.safety-banner.danger .safety-bar-fill { background: var(--wwp-red); }
.safety-banner.holding .safety-bar-fill { background: var(--wwp-accent); }

/* Smart Telemetry Bar */
.telemetry-bar {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 9px 11px;
  border-radius: 10px;
  background: rgba(127, 138, 150, 0.08);
  border: 1px solid var(--wwp-border);
}

.progress-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.progress-track {
  flex: 1;
  height: 7px;
  border-radius: 999px;
  background: rgba(127, 138, 150, 0.22);
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #0284c7, #38bdf8);
  transition: width 0.5s ease;
}

.progress-fill.complete {
  background: linear-gradient(90deg, #16a34a, #4ade80);
}

.progress-fill.freshcare {
  background: linear-gradient(90deg, #0891b2, #22d3ee);
}

.progress-fill.alert {
  background: linear-gradient(90deg, #dc2626, #f87171);
}

.progress-pct {
  font-size: 0.76rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  min-width: 34px;
  text-align: right;
}

.chips-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  background: rgba(127, 138, 150, 0.13);
  color: var(--wwp-text);
}

.chip .chip-lbl {
  color: var(--wwp-muted);
  font-weight: 500;
}

.chip.warn {
  background: rgba(245, 158, 11, 0.18);
  color: #d97706;
}

.chip.info {
  background: rgba(2, 132, 199, 0.16);
  color: #0ea5e9;
}

.chip.alert {
  background: rgba(255, 59, 48, 0.16);
  color: var(--wwp-red);
}

.chip.anomaly-chip {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chip.anomaly-chip code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.69rem;
  font-weight: 700;
}

/* Piezo Buzzer Melody Bar */
.melody-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 8px 11px;
  border-radius: 10px;
  background: rgba(127, 138, 150, 0.06);
  border: 1px solid var(--wwp-border);
}

.melody-lbl {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--wwp-muted);
  white-space: nowrap;
}

.melody-lbl svg {
  width: 15px;
  height: 15px;
  color: var(--wwp-accent);
}

.melody-select {
  flex: 1 1 180px;
  min-width: 0;
  appearance: auto;
  border: 1px solid var(--wwp-border);
  border-radius: 8px;
  background: var(--wwp-card-bg);
  color: var(--wwp-text);
  padding: 5px 8px;
  font-size: 0.75rem;
  font-weight: 600;
  cursor: pointer;
}
.melody-select:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.melody-play-btn {
  appearance: none;
  border: 1px solid var(--wwp-border);
  border-radius: 8px;
  background: var(--wwp-card-bg);
  color: var(--wwp-text);
  padding: 5px 11px;
  font-size: 0.74rem;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.15s, transform 0.08s;
}
.melody-play-btn:hover:not(:disabled) {
  border-color: var(--wwp-accent);
}
.melody-play-btn.pressed {
  transform: scale(0.97);
  border-color: var(--wwp-accent);
}
.melody-play-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* Collapsible Diagnostics Drawer */
.diag-drawer {
  border-radius: 10px;
  border: 1px solid var(--wwp-border);
  overflow: hidden;
  background: rgba(127, 138, 150, 0.05);
}

.diag-toggle {
  appearance: none;
  width: 100%;
  border: 0;
  background: transparent;
  color: var(--wwp-text);
  padding: 8px 11px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 0.76rem;
  font-weight: 600;
}

.diag-toggle:hover {
  background: rgba(127, 138, 150, 0.09);
}

.diag-summary {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--wwp-muted);
  font-weight: 500;
}

.diag-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #64748b;
  display: inline-block;
}
.diag-dot.ok { background: var(--wwp-green); box-shadow: 0 0 6px rgba(34, 197, 94, 0.65); }
.diag-dot.warn { background: var(--wwp-amber); box-shadow: 0 0 6px rgba(245, 158, 11, 0.7); }

.diag-badge-warn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 0.67rem;
  font-weight: 700;
  background: rgba(245, 158, 11, 0.2);
  color: #d97706;
}

.diag-chevron {
  width: 16px;
  height: 16px;
  transition: transform 0.2s ease;
  color: var(--wwp-muted);
}
.diag-drawer.open .diag-chevron {
  transform: rotate(180deg);
}

.diag-body {
  border-top: 1px solid var(--wwp-border);
  padding: 10px 11px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.diag-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
  gap: 6px;
}

.diag-kv {
  padding: 6px 8px;
  border-radius: 8px;
  background: rgba(127, 138, 150, 0.08);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.diag-k {
  font-size: 0.64rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--wwp-muted);
}

.diag-v {
  font-size: 0.76rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  word-break: break-word;
}

.diag-mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.68rem;
  padding: 6px 8px;
  border-radius: 8px;
  background: rgba(127, 138, 150, 0.1);
  color: var(--wwp-muted);
  word-break: break-all;
  user-select: text;
}

.diag-anomaly-box {
  padding: 7px 9px;
  border-radius: 8px;
  background: rgba(127, 138, 150, 0.08);
  border: 1px solid transparent;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.diag-anomaly-box.latched {
  background: rgba(245, 158, 11, 0.14);
  border-color: rgba(245, 158, 11, 0.48);
}

.diag-anomaly-val {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.72rem;
  font-weight: 600;
  word-break: break-all;
  user-select: text;
  color: var(--wwp-text);
}

.diag-anomaly-box.latched .diag-anomaly-val {
  color: #d97706;
}

.diag-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.diag-btn {
  appearance: none;
  border: 1px solid var(--wwp-border);
  border-radius: 8px;
  background: var(--wwp-card-bg);
  color: var(--wwp-text);
  padding: 5px 9px;
  font-size: 0.72rem;
  font-weight: 600;
  cursor: pointer;
}
.diag-btn:hover:not(:disabled) {
  border-color: var(--wwp-accent);
}
.diag-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* Animations */
@keyframes wwp-digit-blink {
  0%, 49% { opacity: 1; }
  50%, 100% { opacity: 0.16; }
}

@keyframes wwp-pulse-opacity {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.35; }
}

@media (max-width: 390px) {
  .bezel-grid {
    grid-template-columns: 64px 1fr 68px;
  }
  .card-inner {
    padding: 10px;
  }
}
`;

export class WhirlpoolWasherPanelCard extends HTMLElement {
  static getStubConfig() {
    return {
      entity_prefix: "washing_machine_",
      show_dial: "auto",
      show_telemetry_bar: true,
      show_diagnostics: false,
    };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = WhirlpoolWasherPanelCard.getStubConfig();
    this._hass = null;
    this._isWide = false;
    this._diagOpen = false;
    this._demoShowDon = true;
    this._demoTimer = null;
    this._resizeObserver = null;
    this._lastRenderKey = "";
    this._lastStructKey = "";
    this._lastDigitsKey = "";
    this._lastNoticeKey = "";
    this._lastBannerKey = "";
    this._lastTelemetryKey = "";
    this._lastMelodyKey = "";
    this._lastDiagKey = "";
    this._dialAngle = 0;

    // Prefix auto-detection & missing-entity / guard notice state
    this._configuredPrefix = null; // null when omitted or "auto"
    this._resolvedPrefix = "washing_machine_";
    this._prefixWarning = "";
    this._missingBtnNotice = "";
    this._missingBtnIsError = true;
    this._missingBtnTimer = null;

    // Hardware safety interlock state (mirrors ESP32 button_busy + 2-step confirm)
    this._busyUntil = 0;
    this._busyTimer = null;
    this._activeHold = null; // { label, durationMs, startedAt }
    this._pendingConfirm = null; // { key, label, danger, entityKey, holdMs, expiresAt }
    this._confirmTimer = null;
    this._pressedAction = null;
    this._pressedTimer = null;

    this._onClick = this._onClick.bind(this);
    this._onChange = this._onChange.bind(this);
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Invalid Whirlpool Washer Panel Card configuration.");
    }
    const showDial = ["auto", "always", "never"].includes(config.show_dial)
      ? config.show_dial
      : "auto";
    const rawPrefix =
      typeof config.entity_prefix === "string" ? config.entity_prefix.trim() : "";
    const isAutoOrOmitted = !rawPrefix || rawPrefix.toLowerCase() === "auto";
    this._configuredPrefix = isAutoOrOmitted ? null : rawPrefix;
    this._resolvedPrefix = this._configuredPrefix || "washing_machine_";
    this._prefixWarning = "";

    this._config = {
      entity_prefix: this._resolvedPrefix,
      entities:
        config.entities && typeof config.entities === "object"
          ? { ...config.entities }
          : {},
      show_dial: showDial,
      show_telemetry_bar: config.show_telemetry_bar !== false,
      show_diagnostics: Boolean(config.show_diagnostics),
      confirm_start_delay: Boolean(config.confirm_start_delay),
      title: typeof config.title === "string" ? config.title : "",
    };
    this._resolvePrefix();
    this._lastRenderKey = "";
    this._lastStructKey = "";
    this._render(true);
  }

  set hass(hass) {
    this._hass = hass;
    this._resolvePrefix();
    this._syncSweepCompletion();
    this._syncDemoAlternator();
    this._render(false);
  }

  getCardSize() {
    return this._diagOpen ? 7 : 5;
  }

  getGridOptions() {
    return {
      columns: 12,
      min_columns: 6,
      rows: "auto",
      min_rows: 4,
    };
  }

  connectedCallback() {
    this.shadowRoot.addEventListener("click", this._onClick);
    this.shadowRoot.addEventListener("change", this._onChange);
    if (typeof ResizeObserver !== "undefined") {
      this._resizeObserver = new ResizeObserver((entries) => {
        const width = entries[0]?.contentRect?.width || 0;
        const nextWide = width >= 640;
        if (nextWide !== this._isWide) {
          this._isWide = nextWide;
          this._render(true);
        }
      });
      this._resizeObserver.observe(this);
    }
    this._render(true);
  }

  disconnectedCallback() {
    this.shadowRoot.removeEventListener("click", this._onClick);
    this.shadowRoot.removeEventListener("change", this._onChange);
    if (this._resizeObserver) {
      this._resizeObserver.disconnect();
      this._resizeObserver = null;
    }
    this._clearTimers();
  }

  _clearTimers() {
    if (this._demoTimer) {
      clearInterval(this._demoTimer);
      this._demoTimer = null;
    }
    if (this._confirmTimer) {
      clearTimeout(this._confirmTimer);
      this._confirmTimer = null;
    }
    if (this._busyTimer) {
      clearTimeout(this._busyTimer);
      this._busyTimer = null;
    }
    if (this._pressedTimer) {
      clearTimeout(this._pressedTimer);
      this._pressedTimer = null;
    }
    if (this._missingBtnTimer) {
      clearTimeout(this._missingBtnTimer);
      this._missingBtnTimer = null;
    }
  }

  _countMatchedEntities(prefix) {
    const states = this._hass?.states;
    if (!states) return 0;
    let count = 0;
    for (const [key, def] of Object.entries(ENTITY_DEFINITIONS)) {
      const override = this._config.entities && this._config.entities[key];
      const id = override || `${def.domain}.${prefix}${def.suffix}`;
      if (id in states) count++;
    }
    return count;
  }

  _resolvePrefix() {
    const states = this._hass?.states;
    const basePrefix = this._configuredPrefix || "washing_machine_";
    if (!states || typeof states !== "object") {
      this._resolvedPrefix = basePrefix;
      this._prefixWarning = "";
      return;
    }

    if (this._countMatchedEntities(basePrefix) > 0) {
      this._resolvedPrefix = basePrefix;
      this._prefixWarning = "";
      return;
    }

    const canAutoDetect =
      this._configuredPrefix === null || this._configuredPrefix === "washing_machine_";

    if (canAutoDetect) {
      const keys = Object.keys(states);
      const fromCycle = new Set();
      const fromPower = new Set();
      for (const eid of keys) {
        const mc = /^sensor\.(.+)cycle_state$/.exec(eid);
        if (mc) fromCycle.add(mc[1]);
        const mp = /^button\.(.+)power_toggle$/.exec(eid);
        if (mp) fromPower.add(mp[1]);
      }
      const candidates = fromCycle.size > 0 ? [...fromCycle] : [...fromPower];
      if (candidates.length === 1) {
        this._resolvedPrefix = candidates[0];
        this._prefixWarning = "";
        return;
      }
      this._resolvedPrefix = basePrefix;
      if (candidates.length > 1) {
        this._prefixWarning = `Multiple washers detected (${candidates.join(", ")}) — set entity_prefix in card config.`;
      } else {
        this._prefixWarning = `No washer entities matched prefix '${basePrefix}' — check entity_prefix.`;
      }
      return;
    }

    this._resolvedPrefix = basePrefix;
    this._prefixWarning = `No washer entities matched prefix '${basePrefix}' — check entity_prefix.`;
  }

  _showMissingBtnNotice(message, isError = true) {
    this._missingBtnNotice = message;
    this._missingBtnIsError = Boolean(isError);
    if (this._missingBtnTimer) clearTimeout(this._missingBtnTimer);
    this._missingBtnTimer = setTimeout(() => {
      this._missingBtnNotice = "";
      this._missingBtnIsError = true;
      this._missingBtnTimer = null;
      this._render(true);
    }, 4000);
    this._render(true);
  }

  _entityId(key) {
    if (this._config.entities && this._config.entities[key]) {
      return this._config.entities[key];
    }
    const def = ENTITY_DEFINITIONS[key];
    if (!def) return "";
    return `${def.domain}.${this._resolvedPrefix}${def.suffix}`;
  }

  _stateObj(key) {
    const id = this._entityId(key);
    return this._hass?.states?.[id] || null;
  }

  _stateStr(key, fallback = "") {
    const obj = this._stateObj(key);
    if (isUnavailable(obj)) return fallback;
    return String(obj.state);
  }

  _isOn(key) {
    const obj = this._stateObj(key);
    return Boolean(obj && String(obj.state).toLowerCase() === "on");
  }

  _isControllerOnline() {
    const obj = this._stateObj("controller_online");
    if (!obj) return true;
    const val = String(obj.state).toLowerCase();
    return val !== "off" && val !== "unavailable" && val !== "unknown";
  }

  _syncDemoAlternator() {
    const cycleState = this._stateStr("cycle_state");
    const phase = this._stateStr("washing_phase");
    const inDemo = cycleState === "Demo Mode" || phase === "Paused (Demo Mode)";
    if (inDemo && !this._demoTimer) {
      this._demoShowDon = true;
      this._demoTimer = setInterval(() => {
        this._demoShowDon = !this._demoShowDon;
        this._render(true);
      }, 4000);
    } else if (!inDemo && this._demoTimer) {
      clearInterval(this._demoTimer);
      this._demoTimer = null;
      this._demoShowDon = true;
    }
  }

  _delayStepIndex() {
    const hours = parseFloat(this._stateStr("start_delay", "0"));
    if (Number.isFinite(hours) && hours > 0) {
      return hours <= 10
        ? Math.max(1, Math.round(hours * 2))
        : Math.min(34, Math.round(hours) + 10);
    }
    const remMins = parseFloat(this._stateStr("start_delay_remaining", "0"));
    if (Number.isFinite(remMins) && remMins > 0) {
      return remMins <= 600
        ? Math.max(1, Math.ceil(remMins / 30))
        : Math.min(34, 20 + Math.ceil((remMins - 600) / 60));
    }
    return 0;
  }

  _estimateDelaySweep(cycleState, phase) {
    const k = this._delayStepIndex();
    const isActiveOrPaused =
      cycleState === "Start Delay" || phase === "Paused (Start Delay)";
    const steps = isActiveOrPaused
      ? Math.max(1, k || 1)
      : Math.max(1, k > 0 ? 35 - k : 34);
    const estMs = Math.min(22000, Math.max(2000, steps * 480 + 1500));
    const estSec = Math.max(1, Math.round((steps * 420) / 1000));
    return { steps, estMs, estSec };
  }

  _computeDelayCancelMode(m) {
    if (!m.powered) return "none";
    const hours = parseFloat(this._stateStr("start_delay", "0")) || 0;
    const remMins = parseFloat(this._stateStr("start_delay_remaining", "0")) || 0;
    const hasDelay =
      m.startDelayActive ||
      hours > 0 ||
      remMins > 0 ||
      m.cycleState === "Start Delay" ||
      m.phase === "Paused (Start Delay)";
    if (!hasDelay) return "none";
    if (m.cycleState === "Start Delay") return "active";
    if (m.phase === "Paused (Start Delay)") return "paused";
    if (m.cycleState === "Idle / Menu") return "idle";
    return "none";
  }

  _syncSweepCompletion() {
    if (!this._activeHold || this._activeHold.kind !== "cancel_start_delay") return;
    const cycleState = this._stateStr("cycle_state", "Off / Standby");
    const phase = this._stateStr("washing_phase", "Off");
    const delayActive = this._isOn("start_delay_active");
    const hours = parseFloat(this._stateStr("start_delay", "0")) || 0;
    const remMins = parseFloat(this._stateStr("start_delay_remaining", "0")) || 0;
    const cleared =
      (!delayActive &&
        hours <= 0 &&
        remMins <= 0 &&
        cycleState !== "Start Delay" &&
        phase !== "Paused (Start Delay)") ||
      cycleState === "Running" ||
      cycleState === "Off / Standby" ||
      cycleState === "Complete";
    if (!cleared) return;

    if (this._busyTimer) {
      clearTimeout(this._busyTimer);
      this._busyTimer = null;
    }
    this._activeHold = null;
    this._busyUntil = Date.now() + 300;
  }

  _isBusy() {
    return Date.now() < this._busyUntil;
  }

  _startCooldown(durationMs, holdLabel = null, holdKind = null) {
    this._busyUntil = Date.now() + durationMs;
    const hadHold = Boolean(this._activeHold);
    if (holdLabel) {
      this._activeHold = {
        label: holdLabel,
        kind: holdKind || null,
        durationMs,
        startedAt: Date.now(),
      };
    } else {
      this._activeHold = null;
    }
    if (this._busyTimer) clearTimeout(this._busyTimer);
    this._busyTimer = setTimeout(() => {
      const wasHold = Boolean(this._activeHold);
      this._busyUntil = 0;
      this._activeHold = null;
      this._busyTimer = null;
      // Only re-render when a visual multi-second hold finishes;
      // short-tap overlap cooldown clears silently without flickering buttons.
      if (wasHold) {
        this._render(true);
      }
    }, durationMs);
    if (holdLabel || hadHold) {
      this._render(true);
    }
  }

  _flashPressed(actionName) {
    if (this._pressedTimer) {
      clearTimeout(this._pressedTimer);
      this._pressedTimer = null;
    }
    if (this._pressedAction && this.shadowRoot) {
      const prev = this.shadowRoot.querySelector(`[data-action="${this._pressedAction}"]`);
      if (prev) prev.classList.remove("pressed");
    }
    this._pressedAction = actionName || null;
    if (actionName && this.shadowRoot) {
      const el = this.shadowRoot.querySelector(`[data-action="${actionName}"]`);
      if (el) el.classList.add("pressed");
    }
    if (actionName) {
      this._pressedTimer = setTimeout(() => {
        if (this._pressedAction && this.shadowRoot) {
          const el = this.shadowRoot.querySelector(`[data-action="${this._pressedAction}"]`);
          if (el) el.classList.remove("pressed");
        }
        this._pressedAction = null;
        this._pressedTimer = null;
      }, 160);
    }
  }

  _openConfirm({ key, label, danger, entityKey, holdMs, holdLabel, holdKind = null, actionName = null }) {
    if (this._confirmTimer) clearTimeout(this._confirmTimer);
    this._pendingConfirm = {
      key,
      label,
      danger: Boolean(danger),
      entityKey,
      holdMs,
      holdLabel: holdLabel || null,
      holdKind: holdKind || null,
      actionName: actionName || null,
      expiresAt: Date.now() + 4000,
    };
    this._confirmTimer = setTimeout(() => {
      this._pendingConfirm = null;
      this._render(true);
    }, 4000);
    this._render(true);
  }

  _dismissConfirm() {
    if (!this._pendingConfirm && !this._confirmTimer) return;
    if (this._confirmTimer) {
      clearTimeout(this._confirmTimer);
      this._confirmTimer = null;
    }
    this._pendingConfirm = null;
    this._render(true);
  }

  _pressButton(entityKey, cooldownMs = 300, holdLabel = null, actionName = null, holdKind = null) {
    if (!this._hass || this._isBusy()) return;
    const entityId = this._entityId(entityKey);
    if (!entityId) return;
    if (this._hass.states && !(entityId in this._hass.states)) {
      this._showMissingBtnNotice(`Button entity not found: ${entityId}`, true);
      return;
    }
    if (actionName && !holdLabel) {
      this._flashPressed(actionName);
    }
    this._startCooldown(cooldownMs, holdLabel, holdKind);
    try {
      this._hass.callService("button", "press", { entity_id: entityId });
    } catch (_err) {
      // Handled silently so UI recovers cleanly after cooldown.
    }
  }

  _onClick(ev) {
    const target = ev.target.closest("[data-action]");
    if (!target) return;
    const action = target.dataset.action;

    if (action === "toggle_diag") {
      this._diagOpen = !this._diagOpen;
      this._render(true);
      return;
    }

    if (action === "confirm_yes" && this._pendingConfirm) {
      const pending = this._pendingConfirm;
      this._dismissConfirm();
      this._pressButton(
        pending.entityKey,
        pending.holdMs,
        pending.holdLabel,
        pending.actionName,
        pending.holdKind
      );
      return;
    }

    if (action === "confirm_no") {
      this._dismissConfirm();
      return;
    }

    if (!this._isControllerOnline() || this._isBusy()) return;

    if (action === "play_melody") {
      this._dismissConfirm();
      this._pressButton("btn_play_melody", 300, null, "play_melody");
      return;
    }

    const cycleState = this._stateStr("cycle_state", "Off / Standby");
    const noWater = this._isOn("no_water");
    const phase = this._stateStr("washing_phase");

    if (action === "power") {
      const needsCancelConfirm =
        ACTIVE_CANCELABLE_STATES.has(cycleState) ||
        noWater ||
        phase === "Paused (No Water - h2o)";
      if (needsCancelConfirm) {
        this._openConfirm({
          key: "cancel_cycle",
          label: "Cancel active cycle? Holds Power for 3 s.",
          danger: true,
          entityKey: "btn_cancel_cycle",
          holdMs: 3500,
          holdLabel: "Holding Power (3 s) to cancel cycle...",
        });
      } else {
        this._dismissConfirm();
        this._pressButton("btn_power_toggle", 350, null, "power");
      }
      return;
    }

    if (action === "cancel_start_delay") {
      const m = this._computeDisplayModel();
      const mode = this._computeDelayCancelMode(m);
      if (mode === "none") return;
      if (m.keyLock) {
        this._dismissConfirm();
        this._showMissingBtnNotice(
          "Key Lock is ON — unlock panel (3 sec) before clearing Start Delay",
          false
        );
        return;
      }
      const { estMs, estSec } = this._estimateDelaySweep(cycleState, phase);
      const delayStr = this._formatDelayLabel(
        this._stateStr("start_delay", "0"),
        this._stateStr("start_delay_remaining_formatted", "0:00"),
        m.startDelayActive
      );
      if (mode === "active") {
        this._openConfirm({
          key: "cancel_start_delay",
          label: `Cancel Start Delay (${delayStr}) & start wash NOW? Steps delay to 0 and locks door.`,
          danger: true,
          entityKey: "btn_cancel_start_delay",
          holdMs: estMs,
          holdLabel: `Cancelling Start Delay (${delayStr})...`,
          holdKind: "cancel_start_delay",
        });
      } else if (mode === "paused") {
        this._openConfirm({
          key: "cancel_start_delay",
          label: `Clear paused Start Delay (${delayStr} → 0:00)?`,
          danger: false,
          entityKey: "btn_cancel_start_delay",
          holdMs: estMs,
          holdLabel: `Clearing Start Delay (${delayStr})...`,
          holdKind: "cancel_start_delay",
        });
      } else {
        this._openConfirm({
          key: "cancel_start_delay",
          label: `Clear Start Delay (${delayStr} → Off)? Keeps Temp/Spin/options (~${estSec} s sweep).`,
          danger: false,
          entityKey: "btn_cancel_start_delay",
          holdMs: estMs,
          holdLabel: `Clearing Start Delay (${delayStr})...`,
          holdKind: "cancel_start_delay",
        });
      }
      return;
    }

    if (action === "start_delay" && this._config.confirm_start_delay) {
      this._openConfirm({
        key: "start_delay_confirm",
        label: "Set native Start Delay? (Schedule via HA instead)",
        danger: false,
        entityKey: "btn_start_delay",
        holdMs: 300,
        holdLabel: null,
        actionName: "start_delay",
      });
      return;
    }

    if (action === "key_lock_3s") {
      const locked = this._isOn("key_lock");
      this._openConfirm({
        key: "child_lock",
        label: locked
          ? "Unlock panel Key Lock? Holds Clean+ for 3 s."
          : "Enable panel Key Lock? Holds Clean+ for 3 s.",
        danger: false,
        entityKey: "btn_child_lock",
        holdMs: 3500,
        holdLabel: locked
          ? "Holding Key Lock (3 s) to unlock..."
          : "Holding Key Lock (3 s) to lock...",
      });
      return;
    }

    if (action === "demo_enter") {
      this._openConfirm({
        key: "demo_enter",
        label: "Enter Demo Mode? Holds Power + Start for 10 s.",
        danger: false,
        entityKey: "btn_demo_enter",
        holdMs: 10800,
        holdLabel: "Holding Power + Start (10.5 s) for Demo Mode...",
      });
      return;
    }

    if (action === "demo_exit") {
      this._openConfirm({
        key: "demo_exit",
        label: "Exit Demo Mode? Holds Start + Power for 3.5 s.",
        danger: false,
        entityKey: "btn_demo_exit",
        holdMs: 3800,
        holdLabel: "Holding Demo Mode Exit (3.5 s)...",
      });
      return;
    }

    if (action === "restart_esp") {
      this._openConfirm({
        key: "restart_esp",
        label: "Restart ESP32 smart module controller?",
        danger: true,
        entityKey: "btn_restart",
        holdMs: 2500,
        holdLabel: "Restarting ESP32 controller...",
      });
      return;
    }

    const directMap = {
      start_pause: "btn_start_pause",
      temperature: "btn_temperature",
      spin_speed: "btn_spin_speed",
      intensive_rinse: "btn_intensive_rinse",
      freshcare: "btn_freshcare",
      start_delay: "btn_start_delay",
      clean_soil_level: "btn_clean_soil_level",
      reset_i2c: "btn_reset_i2c",
    };

    const entityKey = directMap[action];
    if (entityKey) {
      this._dismissConfirm();
      this._pressButton(entityKey, 300, null, action);
    }
  }

  _onChange(ev) {
    const target = ev.target?.closest?.('[data-action="melody_select"]');
    if (!target || !this._hass || !this._isControllerOnline() || this._isBusy()) return;
    const entityId = this._entityId("buzzer_melody");
    if (!entityId) return;
    if (this._hass.states && !(entityId in this._hass.states)) {
      this._showMissingBtnNotice(`Select entity not found: ${entityId}`, true);
      return;
    }
    this._startCooldown(250);
    try {
      this._hass.callService("select", "select_option", {
        entity_id: entityId,
        option: target.value,
      });
    } catch (_err) {
      // Handled silently so UI recovers cleanly after cooldown.
    }
  }

  _computeDialAngle(programName) {
    const item = PROGRAM_BY_NAME[programName];
    if (!item) return this._dialAngle;
    const target = item.angle;
    const currentMod = ((this._dialAngle % 360) + 360) % 360;
    let delta = target - currentMod;
    if (delta > 180) delta -= 360;
    if (delta < -180) delta += 360;
    this._dialAngle += delta;
    return this._dialAngle;
  }

  _computeDisplayModel() {
    const online = this._isControllerOnline();
    const cycleState = this._stateStr("cycle_state", "Off / Standby");
    const phase = this._stateStr("washing_phase", "Off");
    const program = this._stateStr("program", "None");
    const remFormatted = this._stateStr("remaining_time_formatted", "0:00");
    const delayFormatted = this._stateStr("start_delay_remaining_formatted", "0:00");
    const lastStoredFault = this._stateStr("last_stored_fault", "Unavailable");
    const faultCode = this._stateStr("fault_code", "None");
    const filterClogged = this._isOn("water_filter_clogged");
    const noWater = this._isOn("no_water") || phase === "Paused (No Water - h2o)";
    const faultActive = this._isOn("fault_active") || noWater || filterClogged;
    const unverifiedAlert = this._isOn("unverified_alert_flag");
    const anomalyRaw = this._stateStr("protocol_anomaly_latch", "").trim();
    const protocolAnomalyLatched = Boolean(anomalyRaw && anomalyRaw.toLowerCase() !== "none");
    const protocolAnomalyText = protocolAnomalyLatched ? anomalyRaw : "None";
    const doorLocked = this._isOn("door_locked");
    const doorClosed = this._stateObj("door_closed") ? this._isOn("door_closed") : true;
    const freshcareArmed = this._isOn("freshcare");
    const freshcareRunning = this._isOn("freshcare_running") || cycleState === "FreshCare+";
    const startDelayActive = this._isOn("start_delay_active");
    const keyLock = this._isOn("key_lock");
    const timerHold = this._isOn("timer_hold_or_rebalancing");
    const buzzer = this._isOn("piezo_buzzer_active");
    const powered = online && cycleState !== "Off / Standby";

    const isAutotest = powered && cycleState === "Autotest / Service";
    const isLampTest = isAutotest && phase === "Autotest (Lamp Test)";
    const isAutotestLastFault = isAutotest && phase === "Autotest (Last Fault)";
    const isPausedAutotest = powered && cycleState === "Paused" && phase === "Paused (Autotest)";
    const storedFaultMatch = /^(F\d{2})/i.exec(lastStoredFault.trim());
    const liveFaultMatch = /^(F\d{2})/i.exec(faultCode.trim());
    const isLiveHardFault =
      powered &&
      !isAutotest &&
      (cycleState === "Fault" || Boolean(liveFaultMatch) || filterClogged || (faultActive && !noWater));

    // Priority 1..11 matching MCF51AG96 UI (FUN_00011e1c) & entity-and-panel-map.md
    let digits = "    ";
    let showColon = false;
    let blinkDigits = false;
    let alertRedDigits = false;
    let subtitle = "";

    const formatHhmm = (str) => {
      const m = /^(\d{1,2}):(\d{2})$/.exec(str.trim());
      if (!m) return { digits: "000 ", colon: true };
      const hrs = m[1].padStart(2, " ");
      return { digits: `${hrs}${m[2]}`, colon: true };
    };

    if (this._prefixWarning) {
      digits = "----";
      subtitle = "Check entity_prefix";
    } else if (!online) {
      digits = "----";
      subtitle = "Controller Offline";
    } else if (cycleState === "Off / Standby") {
      digits = "    ";
      subtitle = doorLocked ? "Standby · Door Locked" : "Off / Standby";
    } else if (isLiveHardFault) {
      digits = liveFaultMatch ? ` ${liveFaultMatch[1].toUpperCase()}` : "  F-";
      showColon = false;
      blinkDigits = true;
      alertRedDigits = true;
      if (filterClogged) {
        subtitle = "Fault · Water Filter Clogged (F05)";
      } else if (liveFaultMatch) {
        subtitle = `Fault · Call Service (${liveFaultMatch[1].toUpperCase()})`;
      } else {
        subtitle = "Fault · Call Service";
      }
    } else if (noWater) {
      digits = " h2o";
      blinkDigits = true;
      alertRedDigits = true;
      subtitle = "Paused · No Water (h2o)";
    } else if (isAutotest) {
      if (isLampTest) {
        digits = "1888";
        showColon = true;
        subtitle = "Autotest · Lamp Test";
      } else if (isAutotestLastFault) {
        if (storedFaultMatch) {
          digits = ` ${storedFaultMatch[1].toUpperCase()}`;
          showColon = false;
        } else {
          digits = "  At";
          showColon = false;
        }
        subtitle = "Autotest · Last Fault";
      } else {
        digits = "  At";
        showColon = false;
        if (phase === "Autotest (Pre-Check)") subtitle = "Autotest · Pre-Check";
        else if (phase === "Autotest (Actuators)") subtitle = "Autotest · Actuators";
        else subtitle = phase || "Autotest / Service";
      }
    } else if (cycleState === "Complete") {
      digits = " End";
      subtitle = "Cycle Complete";
    } else if (cycleState === "Demo Mode") {
      if (this._demoShowDon) {
        digits = " dOn";
        showColon = false;
      } else {
        const f = formatHhmm(remFormatted);
        digits = f.digits;
        showColon = f.colon;
      }
      subtitle = phase || "Demo Mode";
    } else if (cycleState === "Start Delay" || phase === "Paused (Start Delay)") {
      const f = formatHhmm(delayFormatted);
      digits = f.digits;
      showColon = f.colon;
      blinkDigits = cycleState === "Paused" || phase === "Paused (Start Delay)";
      subtitle = blinkDigits ? "Paused · Start Delay" : "Waiting · Start Delay";
    } else if (cycleState === "Paused") {
      if (isPausedAutotest) {
        digits = "  At";
        showColon = false;
        blinkDigits = true;
        subtitle = "Paused · Autotest";
      } else if (phase === "Paused (Demo Mode)" && this._demoShowDon) {
        digits = " dOn";
        showColon = false;
        blinkDigits = true;
        subtitle = phase;
      } else {
        const f = formatHhmm(remFormatted);
        digits = f.digits;
        showColon = f.colon;
        blinkDigits = true;
        subtitle = phase || "Paused";
      }
    } else if (cycleState === "FreshCare+") {
      const f = formatHhmm(remFormatted === "0:00" ? "0:01" : remFormatted);
      digits = f.digits;
      showColon = f.colon;
      subtitle = "FreshCare+ Tumbling";
    } else {
      // Running or Idle / Menu
      const f = formatHhmm(remFormatted);
      digits = f.digits;
      showColon = f.colon;
      if (cycleState === "Idle / Menu") {
        subtitle = doorLocked ? "Idle · Door Lock Cooldown" : "Ready · Menu";
      } else {
        subtitle = phase || "Running";
      }
    }

    // Phase icon states: 0 = off, 1 = solid lit, 2 = active pulse
    let phaseStates = [0, 0, 0];
    if (isLampTest) {
      phaseStates = [1, 1, 1];
    } else if (powered && !isLiveHardFault && !noWater && !isAutotest && !isPausedAutotest && cycleState !== "Complete") {
      if (cycleState === "Idle / Menu") {
        const p = PROGRAM_BY_NAME[program];
        phaseStates = p ? [...p.phases] : [1, 1, 1];
      } else if (WASH_PHASES.has(phase)) {
        phaseStates = [cycleState === "Paused" ? 1 : 2, 0, 0];
      } else if (RINSE_PHASES.has(phase)) {
        phaseStates = [0, cycleState === "Paused" ? 1 : 2, 0];
      } else if (SPIN_PHASES.has(phase)) {
        phaseStates = [0, 0, cycleState === "Paused" ? 1 : 2];
      }
    }

    // Glass LED indicator states (confirmed against Session D 18:88 lamp test, F20 video, and dual-MCU fault decode)
    const serviceLed =
      isLampTest || (isAutotestLastFault && Boolean(storedFaultMatch))
        ? "red-on"
        : isLiveHardFault && !filterClogged
        ? "red-blink"
        : "";
    const filterLed = isLampTest ? "red-on" : filterClogged ? "red-blink" : "";
    const doorLockLed =
      isLampTest || (doorLocked && !isAutotest && !isPausedAutotest) ? "red-on" : "";
    const noWaterLed = isLampTest ? "red-on" : noWater ? "red-blink" : "";
    const freshcareLed = isLampTest
      ? "white-on"
      : powered && freshcareRunning
      ? "cyan-blink"
      : powered && freshcareArmed
      ? "white-on"
      : "";
    const keyLockLed = isLampTest ? "white-on" : powered && keyLock ? "amber-on" : "";
    const startDelayLed = isLampTest ? "white-on" : powered && startDelayActive ? "white-on" : "";

    // Start/Pause backlit white LED
    let startLed = "led-off";
    if (powered) {
      if (
        cycleState === "Running" ||
        cycleState === "Start Delay" ||
        cycleState === "Demo Mode" ||
        isAutotest
      ) {
        startLed = "led-solid";
      } else if (cycleState === "Idle / Menu" || (cycleState === "Paused" && !noWater)) {
        startLed = "led-blink";
      }
    }

    // State pill class
    let badgeClass = "";
    if (!online || noWater || faultActive || (isAutotestLastFault && Boolean(storedFaultMatch))) {
      badgeClass = "alert";
    } else if (
      cycleState === "Running" ||
      cycleState === "Start Delay" ||
      cycleState === "Demo Mode" ||
      isAutotest
    ) {
      badgeClass = "running";
    } else if (cycleState === "FreshCare+") {
      badgeClass = "freshcare";
    } else if (cycleState === "Paused") {
      badgeClass = "paused";
    } else if (cycleState === "Complete") {
      badgeClass = "complete";
    }

    return {
      online,
      powered,
      cycleState,
      phase,
      program,
      digits,
      showColon,
      blinkDigits,
      alertRedDigits,
      subtitle,
      phaseStates,
      startLed,
      badgeClass,
      noWater,
      faultActive,
      unverifiedAlert,
      protocolAnomalyLatched,
      protocolAnomalyText,
      doorLocked,
      doorClosed,
      freshcareArmed,
      freshcareRunning,
      startDelayActive,
      keyLock,
      timerHold,
      buzzer,
      isAutotest,
      isLampTest,
      serviceLed,
      filterLed,
      doorLockLed,
      noWaterLed,
      freshcareLed,
      keyLockLed,
      startDelayLed,
    };
  }

  _buildStateSignature() {
    const parts = [
      this._isWide ? "W" : "N",
      this._diagOpen ? "D1" : "D0",
      this._demoShowDon ? "M1" : "M0",
      this._resolvedPrefix,
      this._prefixWarning,
      this._missingBtnNotice,
      this._pendingConfirm ? `${this._pendingConfirm.key}:${this._pendingConfirm.expiresAt}` : "",
      this._activeHold ? `${this._activeHold.label}:${this._activeHold.startedAt}` : "",
      JSON.stringify(this._config),
    ];
    for (const [key, def] of Object.entries(ENTITY_DEFINITIONS)) {
      const obj = this._stateObj(key);
      if (def.domain === "button") {
        // Track only entity availability so HA button last-pressed ISO timestamps
        // never trigger spurious DOM re-renders on short taps.
        parts.push(obj ? "1" : "0");
      } else if (def.domain === "select") {
        const opts = Array.isArray(obj?.attributes?.options)
          ? obj.attributes.options.join(",")
          : "";
        parts.push(obj ? `${obj.state}:${opts}` : "∅");
      } else {
        parts.push(obj ? String(obj.state) : "∅");
      }
    }
    return parts.join("|");
  }

  _formatTempLabel(raw) {
    if (!raw || raw === "Unknown") return "--";
    if (raw === "Cold") return "--";
    return raw;
  }

  _formatSpinLabel(raw) {
    if (!raw || raw === "Unknown") return "--";
    return raw.replace(/\s*RPM$/i, "");
  }

  _formatRinseLabel(raw) {
    if (raw === "Level 1") return "+1";
    if (raw === "Level 2") return "+2";
    if (raw === "Level 3") return "+3";
    return "Off";
  }

  _formatDelayLabel(hoursStr, remFormatted, active) {
    if (active && remFormatted && remFormatted !== "0:00") return remFormatted;
    const h = parseFloat(hoursStr);
    if (!Number.isFinite(h) || h <= 0) return "Off";
    const whole = Math.floor(h);
    const mins = Math.round((h - whole) * 60);
    return `${whole}:${String(mins).padStart(2, "0")}`;
  }

  _renderSafetyBanner() {
    if (this._activeHold) {
      const elapsed = Math.max(0, Date.now() - this._activeHold.startedAt);
      const remaining = Math.max(100, this._activeHold.durationMs - elapsed);
      const startPct = Math.min(100, (elapsed / this._activeHold.durationMs) * 100);
      return `
        <div class="safety-banner holding" role="status" aria-live="polite">
          <div class="safety-text">${escapeHtml(this._activeHold.label)}</div>
          <div class="safety-bar-track">
            <div class="safety-bar-fill" style="transform: scaleX(${(startPct / 100).toFixed(2)}); transition: transform ${remaining}ms linear;" data-animate-fill="1"></div>
          </div>
        </div>`;
    }

    if (this._pendingConfirm) {
      const c = this._pendingConfirm;
      const remaining = Math.max(150, c.expiresAt - Date.now());
      const frac = Math.min(1, remaining / 4000);
      return `
        <div class="safety-banner ${c.danger ? "danger" : ""}" role="alert">
          <div class="safety-text">${escapeHtml(c.label)}</div>
          <div class="safety-actions">
            <button type="button" class="safety-btn" data-action="confirm_no">Dismiss</button>
            <button type="button" class="safety-btn confirm ${c.danger ? "" : "warn"}" data-action="confirm_yes">Confirm</button>
          </div>
          <div class="safety-bar-track">
            <div class="safety-bar-fill" style="transform: scaleX(${frac.toFixed(3)}); transition: transform ${remaining}ms linear;" data-animate-drain="1"></div>
          </div>
        </div>`;
    }
    return "";
  }

  _renderTelemetryBar(m) {
    if (!this._config.show_telemetry_bar) return "";
    const progressRaw = parseFloat(this._stateStr("cycle_progress", "0"));
    const progress = Number.isFinite(progressRaw)
      ? Math.max(0, Math.min(100, Math.round(progressRaw)))
      : 0;
    const runtime = this._stateStr("program_runtime", "00:00:00");
    const waterTemp = this._stateStr("water_temperature", "");
    const faultCode = this._stateStr("fault_code", "None");

    let fillClass = "";
    if (m.noWater || m.faultActive) fillClass = "alert";
    else if (m.cycleState === "Complete") fillClass = "complete";
    else if (m.cycleState === "FreshCare+") fillClass = "freshcare";

    const chips = [
      `<span class="chip"><span class="chip-lbl">Runtime</span> ${escapeHtml(runtime)}</span>`,
    ];

    if (waterTemp !== "") {
      chips.push(
        `<span class="chip"><span class="chip-lbl">Water</span> ${escapeHtml(waterTemp)}°C</span>`
      );
    }

    if (m.powered && !m.doorClosed) {
      chips.push(`<span class="chip warn">Door Open</span>`);
    }

    if (m.doorLocked && (m.cycleState === "Idle / Menu" || m.cycleState === "Off / Standby")) {
      chips.push(`<span class="chip alert">Door Lock Cooldown</span>`);
    } else if (m.doorLocked) {
      chips.push(`<span class="chip"><span class="chip-lbl">Door</span> Locked</span>`);
    }

    if (m.timerHold && m.powered) {
      chips.push(`<span class="chip info">Sensing / Rebalancing</span>`);
    }

    if (m.buzzer) {
      chips.push(`<span class="chip warn">Buzzer</span>`);
    }

    if (faultCode && faultCode !== "None") {
      chips.push(`<span class="chip alert">${escapeHtml(faultCode)}</span>`);
    }

    if (m.unverifiedAlert) {
      chips.push(`<span class="chip warn">Unverified Bus Alert</span>`);
    }

    if (m.protocolAnomalyLatched) {
      chips.push(
        `<span class="chip warn anomaly-chip" title="Protocol Anomaly Latch (read-only — clear via Reset I2C Diagnostics): ${escapeHtml(m.protocolAnomalyText)}">Protocol Anomaly: <code>${escapeHtml(m.protocolAnomalyText)}</code></span>`
      );
    }

    return `
      <div class="telemetry-bar">
        <div class="progress-row">
          <div class="progress-track" role="progressbar" aria-valuenow="${progress}" aria-valuemin="0" aria-valuemax="100">
            <div class="progress-fill ${fillClass}" style="width: ${progress}%;"></div>
          </div>
          <span class="progress-pct">${progress}%</span>
        </div>
        <div class="chips-row">${chips.join("")}</div>
      </div>`;
  }

  _renderMelodyBar(m) {
    const selObj = this._stateObj("buzzer_melody");
    const btnObj = this._stateObj("btn_play_melody");
    if (!selObj && !btnObj) return "";
    const holdBusy = Boolean(this._activeHold);
    const disabled = !m.online || holdBusy ? "disabled" : "";
    const fallbackOptions = [
      "The Real Slim Shady (Short, C minor)",
      "The Real Slim Shady (Long, C minor)",
      "The Real Slim Shady (Long, A minor)",
      "Stan (Short, G minor)",
      "Stan (Long, G minor)",
      "Stan (Long, E minor)",
    ];
    const options =
      Array.isArray(selObj?.attributes?.options) && selObj.attributes.options.length > 0
        ? selObj.attributes.options
        : fallbackOptions;
    const selected = this._stateStr("buzzer_melody", options[1] || options[0]);
    const optionsHtml = options
      .map((opt) => {
        const isSel = String(opt) === selected ? "selected" : "";
        return `<option value="${escapeHtml(opt)}" ${isSel}>${escapeHtml(opt)}</option>`;
      })
      .join("");
    const selectHtml = selObj
      ? `<select class="melody-select" data-action="melody_select" aria-label="Buzzer Melody" ${disabled}>${optionsHtml}</select>`
      : "";
    const playHtml = btnObj
      ? `<button type="button" class="melody-play-btn" data-action="play_melody" ${disabled} title="Play selected melody (press again to stop)">Play / Stop</button>`
      : "";
    return `
      <div class="melody-bar">
        <span class="melody-lbl">${ICONS.music}<span>Buzzer Melody</span></span>
        ${selectHtml}
        ${playHtml}
      </div>`;
  }

  _renderConfigNotices() {
    const out = [];
    if (this._prefixWarning) {
      out.push(`<div class="config-notice" role="alert">${escapeHtml(this._prefixWarning)}</div>`);
    }
    if (this._missingBtnNotice) {
      out.push(
        `<div class="config-notice ${this._missingBtnIsError ? "error" : ""}" role="alert">${escapeHtml(this._missingBtnNotice)}</div>`
      );
    }
    return out.join("");
  }

  _renderDiagnostics(m) {
    if (!this._config.show_diagnostics) return "";
    const acuFw = this._stateStr("acu_firmware_version", "—");
    const lastFault = this._stateStr("last_stored_fault", "Unavailable");
    const unverifiedAlert = this._isOn("unverified_alert_flag");
    const i2cActive = this._isOn("i2c_bus_active");
    const remSource = this._stateStr("remaining_time_source", "—");
    const acuElapsed = this._stateStr("acu_elapsed_time", "—");
    const stepMask = this._stateStr("acu_step_bitmask", "—");
    const sniffer = this._stateStr("i2c_sniffer_diagnostics", "Unavailable");
    const wifi = this._stateStr("wifi_signal", "—");
    const uptime = this._stateStr("uptime", "—");
    const holdBusy = Boolean(this._activeHold);
    const disabled = !m.online || holdBusy ? "disabled" : "";

    return `
      <div class="diag-drawer ${this._diagOpen ? "open" : ""}">
        <button type="button" class="diag-toggle" data-action="toggle_diag" aria-expanded="${this._diagOpen}">
          <span>Diagnostics</span>
          <span class="diag-summary">
            ${
              m.protocolAnomalyLatched
                ? `<span class="diag-badge-warn" title="Protocol Anomaly Latched"><span class="diag-dot warn"></span>Anomaly</span>`
                : ""
            }
            <span>ACU ${escapeHtml(acuFw)}</span>
            <span class="diag-dot ${i2cActive ? "ok" : ""}" title="${i2cActive ? "I2C Bus Active" : "I2C Bus Idle"}"></span>
            <span>${i2cActive ? "I2C OK" : "I2C Idle"}</span>
            <span class="diag-chevron">${ICONS.chevron}</span>
          </span>
        </button>
        ${
          this._diagOpen
            ? `<div class="diag-body">
                <div class="diag-grid">
                  <div class="diag-kv"><span class="diag-k">Card Version</span><span class="diag-v">v${CARD_VERSION}</span></div>
                  <div class="diag-kv"><span class="diag-k">ACU Firmware</span><span class="diag-v">${escapeHtml(acuFw)}</span></div>
                  <div class="diag-kv"><span class="diag-k">I2C Bus</span><span class="diag-v">${i2cActive ? "Active" : "Idle / Off"}</span></div>
                  <div class="diag-kv"><span class="diag-k">Last Stored Fault</span><span class="diag-v">${escapeHtml(lastFault)}</span></div>
                  <div class="diag-kv"><span class="diag-k">Unverified Alert Flag</span><span class="diag-v ${unverifiedAlert ? "warn" : ""}">${unverifiedAlert ? "ACTIVE (Unseen Bus Bit)" : "Off"}</span></div>
                  <div class="diag-kv"><span class="diag-k">Timer Source</span><span class="diag-v">${escapeHtml(remSource)}</span></div>
                  <div class="diag-kv"><span class="diag-k">ACU Elapsed (0x20)</span><span class="diag-v">${escapeHtml(acuElapsed)}${acuElapsed !== "—" ? " min" : ""}</span></div>
                  <div class="diag-kv"><span class="diag-k">Step Bitmask (0x3F)</span><span class="diag-v">${escapeHtml(stepMask)}</span></div>
                  <div class="diag-kv"><span class="diag-k">Wi-Fi / Uptime</span><span class="diag-v">${escapeHtml(wifi)}${wifi !== "—" ? " dBm" : ""} · ${escapeHtml(uptime)}${uptime !== "—" ? " s" : ""}</span></div>
                </div>
                <div class="diag-anomaly-box ${m.protocolAnomalyLatched ? "latched" : ""}">
                  <span class="diag-k">Protocol Anomaly Latch</span>
                  <span class="diag-anomaly-val">${escapeHtml(m.protocolAnomalyText)}</span>
                </div>
                <div class="diag-mono">${escapeHtml(sniffer)}</div>
                <div class="diag-actions">
                  <button type="button" class="diag-btn" data-action="reset_i2c" ${disabled}>Reset I2C Diagnostics</button>
                  <button type="button" class="diag-btn" data-action="demo_enter" ${disabled}>Demo Mode (10s)</button>
                  <button type="button" class="diag-btn" data-action="demo_exit" ${disabled}>Demo Exit (3.5s)</button>
                  <button type="button" class="diag-btn" data-action="restart_esp" ${disabled}>Restart ESP32</button>
                </div>
              </div>`
            : ""
        }
      </div>`;
  }

  _animateSafetyBars() {
    const drainEl = this.shadowRoot.querySelector("[data-animate-drain]");
    if (drainEl) {
      requestAnimationFrame(() => {
        drainEl.style.transform = "scaleX(0)";
      });
    }
    const fillEl = this.shadowRoot.querySelector("[data-animate-fill]");
    if (fillEl) {
      requestAnimationFrame(() => {
        fillEl.style.transform = "scaleX(1)";
      });
    }
  }

  _buildViewContext(m) {
    const showDialWide =
      this._config.show_dial === "always" ||
      (this._config.show_dial === "auto" && this._isWide);
    const dialAngle = this._computeDialAngle(m.program);
    const progMeta = PROGRAM_BY_NAME[m.program];
    const isCancelMode =
      ACTIVE_CANCELABLE_STATES.has(m.cycleState) ||
      m.noWater ||
      m.phase === "Paused (No Water - h2o)";
    // Only disable buttons when controller is offline or during an explicit
    // multi-second GPIO hold — never dim/disable the panel on short taps!
    const holdBusy = Boolean(this._activeHold);
    const controlsDisabled = !m.online || holdBusy;
    const tempRaw = this._stateStr("temperature", "Unknown");
    const spinRaw = this._stateStr("spin_speed", "Unknown");
    const tempVal = m.powered ? this._formatTempLabel(tempRaw) : "—";
    const spinVal = m.powered ? this._formatSpinLabel(spinRaw) : "—";
    const rinseRaw = this._stateStr("intensive_rinse", "Off");
    const rinseVal = m.powered ? this._formatRinseLabel(rinseRaw) : "—";
    const cleanRaw = this._stateStr("clean_soil_level", "Off");
    const cleanVal = m.powered ? cleanRaw : "—";
    const delayVal = m.powered
      ? this._formatDelayLabel(
          this._stateStr("start_delay", "0"),
          this._stateStr("start_delay_remaining_formatted", "0:00"),
          m.startDelayActive
        )
      : "—";
    const delayCancelMode = this._computeDelayCancelMode(m);
    const delayCancelDisabled = controlsDisabled || delayCancelMode === "none";
    const delayCancelTitle =
      delayCancelMode === "none"
        ? "No Start Delay to clear"
        : m.keyLock
        ? "Unlock Key Lock (3 sec) before clearing Start Delay"
        : delayCancelMode === "active"
        ? "Cancel Start Delay & start wash now (confirms first)"
        : delayCancelMode === "paused"
        ? "Clear paused Start Delay (confirms first)"
        : "Clear Start Delay back to Off (confirms first)";
    const fcVal = !m.powered
      ? "—"
      : m.freshcareRunning
      ? "Tumbling"
      : m.freshcareArmed
      ? "ON"
      : "Off";

    const digitsPowered = m.powered || !m.online || Boolean(this._prefixWarning);
    const digitsKey = `${m.digits}|${m.showColon ? 1 : 0}|${digitsPowered ? 1 : 0}`;
    const noticeKey = `${this._prefixWarning}|${this._missingBtnNotice}|${this._missingBtnIsError ? 1 : 0}`;
    const bannerKey = this._activeHold
      ? this._activeHold.kind === "cancel_start_delay"
        ? `H:${this._activeHold.startedAt}:cancel_start_delay`
        : `H:${this._activeHold.startedAt}:${this._activeHold.label}`
      : this._pendingConfirm
      ? `C:${this._pendingConfirm.expiresAt}:${this._pendingConfirm.key}`
      : "";
    const liveHoldText =
      this._activeHold?.kind === "cancel_start_delay" &&
      delayVal &&
      delayVal !== "Off" &&
      delayVal !== "—"
        ? `Clearing Start Delay (${delayVal})...`
        : this._activeHold?.label || "";

    return {
      showDialWide,
      dialAngle,
      progMeta,
      isCancelMode,
      holdBusy,
      controlsDisabled,
      tempRaw,
      spinRaw,
      tempVal,
      spinVal,
      rinseRaw,
      rinseVal,
      cleanRaw,
      cleanVal,
      delayVal,
      delayCancelMode,
      delayCancelDisabled,
      delayCancelTitle,
      fcVal,
      digitsPowered,
      digitsKey,
      noticeKey,
      bannerKey,
      liveHoldText,
    };
  }

  _patchDom(m, v) {
    const root = this.shadowRoot;
    const phaseCls = (state) =>
      state === 2 ? "phase-ico active-pulse" : state === 1 ? "phase-ico lit" : "phase-ico";

    // Optional card title & badge
    const titleText = root.querySelector('[data-slot="title-text"]');
    if (titleText) titleText.textContent = this._config.title;
    const titleBadge = root.querySelector('[data-slot="title-badge"]');
    if (titleBadge) {
      titleBadge.textContent = m.online ? m.cycleState : "Offline";
      titleBadge.className = `state-badge ${m.badgeClass}`;
    }

    // Power & Start/Pause buttons (shared across wide & compact layouts)
    const powerBtn = root.querySelector('[data-action="power"]');
    if (powerBtn) {
      powerBtn.disabled = v.controlsDisabled;
      powerBtn.classList.toggle("cancel-mode", v.isCancelMode);
      powerBtn.title = v.isCancelMode
        ? "Cancel Cycle (3 s Power Hold — confirms first)"
        : "Power ON / OFF";
    }
    const startBtn = root.querySelector('[data-action="start_pause"]');
    if (startBtn) {
      startBtn.disabled = v.controlsDisabled;
      startBtn.classList.toggle("led-solid", m.startLed === "led-solid");
      startBtn.classList.toggle("led-blink", m.startLed === "led-blink");
      startBtn.classList.toggle("led-off", m.startLed === "led-off");
      startBtn.classList.toggle("locked-cue", m.powered && m.keyLock);
    }

    // Program dial (wide) or mini dial pill (compact)
    if (v.showDialWide) {
      const rotor = root.querySelector('[data-slot="dial-rotor"]');
      if (rotor) rotor.style.transform = `rotate(${v.dialAngle}deg)`;
      const rotorDot = root.querySelector('[data-slot="dial-rotor-dot"]');
      if (rotorDot) rotorDot.setAttribute("fill", m.powered ? "#38bdf8" : "#4b5563");
      const dialItems = root.querySelectorAll("[data-dial-prog]");
      for (const item of dialItems) {
        const active = m.powered && item.dataset.dialProg === m.program;
        item.classList.toggle("active", active);
        const dot = item.querySelector(".dial-dot");
        if (dot) dot.setAttribute("r", active ? "3.2" : "2.1");
      }
    } else {
      const miniNotch = root.querySelector('[data-slot="mini-dial-notch"]');
      if (miniNotch) miniNotch.style.transform = `rotate(${v.dialAngle}deg)`;
      const progName = root.querySelector('[data-slot="prog-name"]');
      if (progName) {
        progName.textContent = m.program === "None" ? "No Program" : m.program;
        progName.classList.toggle("teal", Boolean(v.progMeta?.accent));
      }
      const progSub = root.querySelector('[data-slot="prog-sub"]');
      if (progSub) {
        progSub.textContent = `${m.online ? m.cycleState : "Offline"} · Physical Dial`;
      }
    }

    // 6 glossy black bezel buttons (in-place patch: zero DOM recreation or sibling flicker)
    const patchBezel = (action, { val, title, activeOpt, freshcareRun = false }) => {
      const btn = root.querySelector(`[data-action="${action}"]`);
      if (!btn) return;
      btn.disabled = v.controlsDisabled;
      btn.title = title;
      btn.classList.toggle("active-opt", activeOpt);
      btn.classList.toggle("freshcare-running", freshcareRun);
      btn.classList.toggle("locked-cue", m.powered && m.keyLock);
      const valEl = btn.querySelector(".bezel-val");
      if (valEl) valEl.textContent = val;
    };

    patchBezel("temperature", {
      val: v.tempVal,
      title: `Temperature (${v.tempRaw})`,
      activeOpt: m.powered && v.tempVal !== "--",
    });
    patchBezel("spin_speed", {
      val: v.spinVal,
      title: `Spin Speed (${v.spinRaw})`,
      activeOpt: m.powered && v.spinVal !== "0" && v.spinVal !== "--",
    });
    patchBezel("intensive_rinse", {
      val: v.rinseVal,
      title: `Intensive Rinse (${v.rinseRaw})`,
      activeOpt: m.powered && v.rinseVal !== "Off",
    });
    patchBezel("freshcare", {
      val: v.fcVal,
      title: `FreshCare+ (${v.fcVal})`,
      activeOpt: m.powered && !m.freshcareRunning && m.freshcareArmed,
      freshcareRun: m.powered && m.freshcareRunning,
    });
    patchBezel("start_delay", {
      val: v.delayVal,
      title: `Start Delay (${v.delayVal})`,
      activeOpt: m.powered && m.startDelayActive,
    });
    patchBezel("clean_soil_level", {
      val: v.cleanVal,
      title: `Clean+ Soil Level (${v.cleanRaw})`,
      activeOpt: m.powered && v.cleanRaw !== "Off",
    });

    const delayCancelBtn = root.querySelector('[data-action="cancel_start_delay"]');
    if (delayCancelBtn) {
      delayCancelBtn.disabled = v.delayCancelDisabled;
      delayCancelBtn.title = v.delayCancelTitle;
      delayCancelBtn.classList.toggle("hold-disabled", v.controlsDisabled);
      delayCancelBtn.classList.toggle(
        "armed-idle",
        v.delayCancelMode === "idle" || v.delayCancelMode === "paused"
      );
      delayCancelBtn.classList.toggle("armed-active", v.delayCancelMode === "active");
      delayCancelBtn.classList.toggle(
        "locked-cue",
        v.delayCancelMode !== "none" && m.keyLock
      );
    }

    const keyLockBtn = root.querySelector('[data-action="key_lock_3s"]');
    if (keyLockBtn) {
      keyLockBtn.disabled = v.controlsDisabled;
      keyLockBtn.classList.toggle("locked", m.powered && m.keyLock);
    }

    // Center black glass screen
    const glass = root.querySelector('[data-slot="glass-screen"]');
    if (glass) {
      glass.classList.toggle("fault-glow", Boolean(m.faultActive || (m.serviceLed && !m.isLampTest)));
    }
    for (let i = 0; i < 3; i++) {
      const pEl = root.querySelector(`[data-phase-idx="${i}"]`);
      if (pEl) pEl.className = phaseCls(m.phaseStates[i]);
    }

    const ledSpecs = [
      ["service", m.serviceLed, m.serviceLed ? "Call Service / Fault" : "Call Service (inactive)"],
      ["filter", m.filterLed, m.isLampTest ? "Water Filter (Lamp Test)" : m.filterLed ? "Water Filter Clogged (F05)" : "Water Filter (inactive)"],
      ["doorLock", m.doorLockLed, m.doorLocked ? "Door Locked" : "Door Unlocked"],
      ["noWater", m.noWaterLed, m.noWater ? "No Water (h2o)" : "Water Supply OK"],
      ["freshcare", m.freshcareLed, "FreshCare+"],
      ["keyLock", m.keyLockLed, m.keyLock ? "Key Lock Active" : "Key Lock Off"],
      ["startDelay", m.startDelayLed, m.startDelayActive ? "Start Delay Active" : "Start Delay Off"],
    ];
    for (const [name, cls, title] of ledSpecs) {
      const el = root.querySelector(`[data-led="${name}"]`);
      if (el) {
        el.className = `glass-led ${cls}`;
        el.title = title;
      }
    }

    const digitsWrap = root.querySelector('[data-slot="digits-wrap"]');
    if (digitsWrap) {
      digitsWrap.classList.toggle("blink", m.blinkDigits);
      digitsWrap.classList.toggle("alert-red", m.alertRedDigits);
      digitsWrap.classList.toggle("offline", !m.online || Boolean(this._prefixWarning));
      if (v.digitsKey !== this._lastDigitsKey) {
        this._lastDigitsKey = v.digitsKey;
        digitsWrap.innerHTML = renderSeg7Display(m.digits, m.showColon, v.digitsPowered);
      }
    }

    const subtitleEl = root.querySelector('[data-slot="subtitle"]');
    if (subtitleEl) {
      subtitleEl.textContent = m.subtitle;
      subtitleEl.className = `phase-subtitle ${
        m.noWater || m.faultActive || (m.serviceLed && !m.isLampTest)
          ? "alert"
          : !m.powered
          ? "muted"
          : ""
      }`;
    }

    // Config notices slot
    const noticeSlot = root.querySelector('[data-slot="config-notices"]');
    if (noticeSlot && v.noticeKey !== this._lastNoticeKey) {
      this._lastNoticeKey = v.noticeKey;
      noticeSlot.innerHTML = this._renderConfigNotices();
    }

    // Safety banner slot (keyed so 1s runtime ticks never restart confirm/hold animations;
    // patches live sweep text in-place while Start Delay steps down/wraps)
    const bannerSlot = root.querySelector('[data-slot="safety-banner"]');
    if (bannerSlot) {
      if (v.bannerKey !== this._lastBannerKey) {
        this._lastBannerKey = v.bannerKey;
        bannerSlot.innerHTML = this._renderSafetyBanner();
        this._animateSafetyBars();
      } else if (this._activeHold?.kind === "cancel_start_delay" && v.liveHoldText) {
        const safetyTxt = bannerSlot.querySelector(".safety-text");
        if (safetyTxt) safetyTxt.textContent = v.liveHoldText;
      }
    }

    // Telemetry slot
    const telemetrySlot = root.querySelector('[data-slot="telemetry"]');
    if (telemetrySlot) {
      const telemetryHtml = this._renderTelemetryBar(m);
      if (telemetryHtml !== this._lastTelemetryKey) {
        this._lastTelemetryKey = telemetryHtml;
        telemetrySlot.innerHTML = telemetryHtml;
      }
    }

    // Melody selector slot
    const melodySlot = root.querySelector('[data-slot="melody"]');
    if (melodySlot) {
      const melodyHtml = this._renderMelodyBar(m);
      if (melodyHtml !== this._lastMelodyKey) {
        this._lastMelodyKey = melodyHtml;
        melodySlot.innerHTML = melodyHtml;
      }
    }

    // Diagnostics slot
    const diagSlot = root.querySelector('[data-slot="diagnostics"]');
    if (diagSlot) {
      const diagHtml = this._renderDiagnostics(m);
      if (diagHtml !== this._lastDiagKey) {
        this._lastDiagKey = diagHtml;
        diagSlot.innerHTML = diagHtml;
      }
    }
  }

  _render(force) {
    if (!this.shadowRoot) return;
    const sig = this._buildStateSignature();
    if (!force && sig === this._lastRenderKey) return;
    this._lastRenderKey = sig;

    const m = this._computeDisplayModel();
    const v = this._buildViewContext(m);

    const structKey = [
      v.showDialWide ? "W" : "N",
      this._config.title ? "T1" : "T0",
      this._config.show_telemetry_bar ? "B1" : "B0",
      this._config.show_diagnostics ? "G1" : "G0",
    ].join("|");

    // Patch in-place when structural layout is unchanged (real browser DOM):
    // preserves button nodes, hover/press states, dial transitions, and LED blink animations!
    const existingShell = this.shadowRoot.querySelector("#wwp-shell");
    if (existingShell && structKey === this._lastStructKey) {
      this._patchDom(m, v);
      return;
    }

    this._lastStructKey = structKey;
    this._lastDigitsKey = v.digitsKey;
    this._lastNoticeKey = v.noticeKey;
    this._lastBannerKey = v.bannerKey;

    const powerDisabled = v.controlsDisabled ? "disabled" : "";
    const optDisabled = v.controlsDisabled ? "disabled" : "";

    const phaseCls = (state) =>
      state === 2 ? "phase-ico active-pulse" : state === 1 ? "phase-ico lit" : "phase-ico";

    const lockedCue = m.powered && m.keyLock ? "locked-cue" : "";

    const bezelHtml = `
      <div class="bezel-column">
        <div class="bezel-frame">
          <div class="bezel-grid">
            <!-- Left 3 Stacked Glossy Black Buttons: Temp, Spin, Intensive Rinse -->
            <div class="bezel-col left">
              <button type="button" class="bezel-btn ${m.powered && v.tempVal !== "--" ? "active-opt" : ""} ${lockedCue}"
                      data-action="temperature" ${optDisabled}
                      title="Temperature (${escapeHtml(v.tempRaw)})">
                ${ICONS.temp}
                <span class="bezel-val">${escapeHtml(v.tempVal)}</span>
              </button>
              <button type="button" class="bezel-btn ${m.powered && v.spinVal !== "0" && v.spinVal !== "--" ? "active-opt" : ""} ${lockedCue}"
                      data-action="spin_speed" ${optDisabled}
                      title="Spin Speed (${escapeHtml(v.spinRaw)})">
                ${ICONS.spin}
                <span class="bezel-val">${escapeHtml(v.spinVal)}</span>
              </button>
              <button type="button" class="bezel-btn ${m.powered && v.rinseVal !== "Off" ? "active-opt" : ""} ${lockedCue}"
                      data-action="intensive_rinse" ${optDisabled}
                      title="Intensive Rinse (${escapeHtml(v.rinseRaw)})">
                ${ICONS.rinse}
                <span class="bezel-val">${escapeHtml(v.rinseVal)}</span>
              </button>
            </div>

            <!-- Center Glossy Jet-Black Big-Digit LED Glass (real FFB 8248 BV IL lamp-test geometry) -->
            <div class="glass-screen ${m.faultActive || (m.serviceLed && !m.isLampTest) ? "fault-glow" : ""}" data-slot="glass-screen">
              <div class="glass-top-row" aria-label="Phase and Status LEDs">
                <span class="glass-led ${m.serviceLed}" data-led="service" title="${m.serviceLed ? "Call Service / Fault" : "Call Service (inactive)"}">${ICONS.service}</span>
                <span class="glass-top-group" aria-label="Washing Phases">
                  <span class="${phaseCls(m.phaseStates[0])}" data-phase-idx="0" title="Wash">${ICONS.phaseWash}</span>
                  <span class="${phaseCls(m.phaseStates[1])}" data-phase-idx="1" title="Rinse">${ICONS.phaseRinse}</span>
                  <span class="${phaseCls(m.phaseStates[2])}" data-phase-idx="2" title="Spin / Drain">${ICONS.phaseSpin}</span>
                </span>
                <span class="glass-top-group" aria-label="Safety and Option LEDs">
                  <span class="glass-led ${m.doorLockLed}" data-led="doorLock" title="${m.doorLocked ? "Door Locked" : "Door Unlocked"}">${ICONS.doorLock}</span>
                  <span class="glass-led ${m.noWaterLed}" data-led="noWater" title="${m.noWater ? "No Water (h2o)" : "Water Supply OK"}">${ICONS.noWater}</span>
                  <span class="glass-led ${m.freshcareLed}" data-led="freshcare" title="FreshCare+">${ICONS.freshcare}</span>
                </span>
              </div>

              <div class="glass-mid-row">
                <div class="glass-side-col left">
                  <span class="glass-led ${m.filterLed}" data-led="filter" title="${m.isLampTest ? "Water Filter (Lamp Test)" : m.filterLed ? "Water Filter Clogged (F05)" : "Water Filter (inactive)"}">${ICONS.filter}</span>
                </div>
                <div class="digits-wrap ${m.blinkDigits ? "blink" : ""} ${m.alertRedDigits ? "alert-red" : ""} ${!m.online || this._prefixWarning ? "offline" : ""}" data-slot="digits-wrap">
                  ${renderSeg7Display(m.digits, m.showColon, v.digitsPowered)}
                </div>
                <div class="glass-side-col right">
                  <span class="glass-led ${m.keyLockLed}" data-led="keyLock" title="${m.keyLock ? "Key Lock Active" : "Key Lock Off"}">${ICONS.key}</span>
                  <span class="glass-led ${m.startDelayLed}" data-led="startDelay" title="${m.startDelayActive ? "Start Delay Active" : "Start Delay Off"}">${ICONS.delay}</span>
                </div>
              </div>

              <div class="phase-subtitle ${m.noWater || m.faultActive || (m.serviceLed && !m.isLampTest) ? "alert" : !m.powered ? "muted" : ""}" data-slot="subtitle">
                ${escapeHtml(m.subtitle)}
              </div>
            </div>

            <!-- Right 3 Stacked Glossy Black Buttons: FreshCare+, Start Delay, Clean+ / Key Lock (3 sec) -->
            <div class="bezel-col right">
              <button type="button" class="bezel-btn ${m.powered && m.freshcareRunning ? "freshcare-running" : m.powered && m.freshcareArmed ? "active-opt" : ""} ${lockedCue}"
                      data-action="freshcare" ${optDisabled}
                      title="FreshCare+ (${escapeHtml(v.fcVal)})">
                <span class="fc-box">FRESH<br/>CARE+</span>
                <span class="bezel-val">${escapeHtml(v.fcVal)}</span>
              </button>
              <div class="delay-cancel-cell">
                <button type="button" class="bezel-btn delay-main ${m.powered && m.startDelayActive ? "active-opt" : ""} ${lockedCue}"
                        data-action="start_delay" ${optDisabled}
                        title="Start Delay (${escapeHtml(v.delayVal)})">
                  ${ICONS.delay}
                  <span class="bezel-val">${escapeHtml(v.delayVal)}</span>
                </button>
                <button type="button" class="delay-cancel-subbtn ${v.controlsDisabled ? "hold-disabled" : ""} ${v.delayCancelMode === "active" ? "armed-active" : v.delayCancelMode === "idle" || v.delayCancelMode === "paused" ? "armed-idle" : ""} ${v.delayCancelMode !== "none" && m.keyLock ? "locked-cue" : ""}"
                        data-action="cancel_start_delay" ${v.delayCancelDisabled ? "disabled" : ""}
                        title="${escapeHtml(v.delayCancelTitle)}">
                  ${ICONS.cancelX}<span>Clear</span>
                </button>
              </div>
              <div class="clean-lock-cell">
                <button type="button" class="bezel-btn clean-main ${m.powered && v.cleanRaw !== "Off" ? "active-opt" : ""} ${lockedCue}"
                        data-action="clean_soil_level" ${optDisabled}
                        title="Clean+ Soil Level (${escapeHtml(v.cleanRaw)})">
                  ${ICONS.clean}
                  <span class="bezel-val">${escapeHtml(v.cleanVal)}</span>
                </button>
                <button type="button" class="keylock-subbtn ${m.powered && m.keyLock ? "locked" : ""}"
                        data-action="key_lock_3s" ${powerDisabled}
                        title="Toggle Child Key Lock (3 s hold — asks confirmation)">
                  ${ICONS.key}<span>3 sec</span>
                </button>
              </div>
            </div>
          </div>
        </div>
        ${
          v.showDialWide
            ? `<div class="brand-strip">
                <span class="brand-sense">6th sense</span>
                <span class="brand-steam">STEAM</span>
                <span>INVERTER MOTOR</span>
                <span class="brand-kg">8 kg</span>
              </div>`
            : ""
        }
      </div>`;

    const compactHeaderHtml = !v.showDialWide
      ? `
        <div class="compact-header">
          <button type="button" class="hw-btn compact-action power ${v.isCancelMode ? "cancel-mode" : ""}"
                  data-action="power" ${powerDisabled}
                  title="${v.isCancelMode ? "Cancel Cycle (3 s Power Hold — confirms first)" : "Power ON / OFF"}">
            ${ICONS.power}
          </button>

          <div class="program-pill" title="Physical rotary dial (read-only)">
            <div class="mini-dial-badge" aria-hidden="true">
              <div class="mini-dial-notch" data-slot="mini-dial-notch" style="transform: rotate(${v.dialAngle}deg);"></div>
            </div>
            <div class="program-meta">
              <span class="program-name ${v.progMeta?.accent ? "teal" : ""}" data-slot="prog-name">${escapeHtml(m.program === "None" ? "No Program" : m.program)}</span>
              <span class="program-sub" data-slot="prog-sub">${escapeHtml(m.online ? m.cycleState : "Offline")} · Physical Dial</span>
            </div>
          </div>

          <button type="button" class="hw-btn compact-action start-pause ${m.startLed} ${lockedCue}"
                  data-action="start_pause" ${optDisabled}
                  title="Start / Pause">
            ${ICONS.startPause}
          </button>
        </div>`
      : "";

    const dialZoneHtml = v.showDialWide
      ? `
        <div class="dial-zone" title="Physical 14-program rotary dial (read-only)">
          <div class="dial-stage">
            ${renderDialSvg(m.program, v.dialAngle, m.powered)}
            <button type="button" class="hw-btn flank power ${v.isCancelMode ? "cancel-mode" : ""}"
                    data-action="power" ${powerDisabled}
                    title="${v.isCancelMode ? "Cancel Cycle (3 s Power Hold — confirms first)" : "Power ON / OFF"}">
              ${ICONS.power}
            </button>
            <button type="button" class="hw-btn flank start-pause ${m.startLed} ${lockedCue}"
                    data-action="start_pause" ${optDisabled}
                    title="Start / Pause">
              ${ICONS.startPause}
            </button>
          </div>
          <div class="dial-readonly-tag">Physical Rotary Dial · Read-Only</div>
        </div>`
      : "";

    const titleHtml = this._config.title
      ? `
        <div class="card-title-row">
          <span class="card-title" data-slot="title-text">${escapeHtml(this._config.title)}</span>
          <span class="state-badge ${m.badgeClass}" data-slot="title-badge">${escapeHtml(m.online ? m.cycleState : "Offline")}</span>
        </div>`
      : "";

    const telemetryHtml = this._renderTelemetryBar(m);
    this._lastTelemetryKey = telemetryHtml;
    const melodyHtml = this._renderMelodyBar(m);
    this._lastMelodyKey = melodyHtml;
    const diagHtml = this._renderDiagnostics(m);
    this._lastDiagKey = diagHtml;

    this.shadowRoot.innerHTML = `
      <style>${STYLES}</style>
      <ha-card class="card-shell" id="wwp-shell" data-card-version="${CARD_VERSION}">
        <div class="card-inner">
          ${titleHtml}
          ${compactHeaderHtml}
          <div class="fascia-grid ${v.showDialWide ? "wide" : ""}">
            ${dialZoneHtml}
            ${bezelHtml}
          </div>
          <div class="slot-empty" data-slot="config-notices">${this._renderConfigNotices()}</div>
          <div class="slot-empty" data-slot="safety-banner">${this._renderSafetyBanner()}</div>
          ${this._config.show_telemetry_bar ? `<div data-slot="telemetry">${telemetryHtml}</div>` : ""}
          <div class="slot-empty" data-slot="melody">${melodyHtml}</div>
          ${this._config.show_diagnostics ? `<div data-slot="diagnostics">${diagHtml}</div>` : ""}
        </div>
      </ha-card>
    `;

    this._animateSafetyBars();
  }
}

if (!customElements.get(CARD_TAG)) {
  customElements.define(CARD_TAG, WhirlpoolWasherPanelCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === CARD_TAG)) {
  window.customCards.push({
    type: CARD_TAG,
    name: "Whirlpool Washer Panel (FFB 8248 BV IL)",
    description:
      "Hybrid Smart Fascia card mirroring the Whirlpool FFB 8248 BV IL front panel with live ESPHome telemetry and 2-step hold safety.",
    preview: true,
  });
}

console.info(`Whirlpool Washer Panel Card v${CARD_VERSION}`);
