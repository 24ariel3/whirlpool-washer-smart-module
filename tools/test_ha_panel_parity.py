import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIRMWARE_YAML = REPO_ROOT / "firmware" / "washer-smart-module.yaml"
HA_DIR = REPO_ROOT / "homeassistant"
CARD_JS = HA_DIR / "whirlpool-washer-panel-card.js"
PREVIEW_HTML = HA_DIR / "preview.html"
DASHBOARD_YAML = HA_DIR / "dashboard-example.yaml"
README_MD = HA_DIR / "README.md"


def ha_slugify(text: str) -> str:
    """Compute Home Assistant's entity slug from an ESPHome friendly/entity name."""
    slug = text.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "_", slug)
    return slug.strip("_")


def extract_firmware_entities(yaml_path: Path) -> tuple[str, set[str], set[str]]:
    """Extract default HA prefix, full HA entity IDs, and program names from firmware YAML."""
    lines = yaml_path.read_text(encoding="utf-8").splitlines()
    friendly_name = ""
    section = None
    in_entity_item = False
    entities: set[str] = set()

    section_to_domain = {
        "binary_sensor": "binary_sensor",
        "text_sensor": "sensor",
        "sensor": "sensor",
        "button": "button",
        "select": "select",
    }

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(line) - len(line.lstrip(" "))

        if indent == 0 and stripped.endswith(":"):
            section = stripped[:-1]
            in_entity_item = False
            continue

        if section == "esphome" and indent == 2 and stripped.startswith("friendly_name:"):
            raw = stripped.split(":", 1)[1].strip().strip('"').strip("'")
            friendly_name = raw
            continue

        if section in section_to_domain:
            if indent == 2 and stripped.startswith("- "):
                in_entity_item = True
                rest = stripped[2:].strip()
                if rest.startswith("name:"):
                    raw_name = rest.split(":", 1)[1].strip().strip('"').strip("'")
                    domain = section_to_domain[section]
                    prefix = f"{ha_slugify(friendly_name)}_" if friendly_name else ""
                    entities.add(f"{domain}.{prefix}{ha_slugify(raw_name)}")
            elif indent == 4 and in_entity_item and stripped.startswith("name:"):
                raw_name = stripped.split(":", 1)[1].strip().strip('"').strip("'")
                domain = section_to_domain[section]
                prefix = f"{ha_slugify(friendly_name)}_" if friendly_name else ""
                entities.add(f"{domain}.{prefix}{ha_slugify(raw_name)}")

    # Extract program names from the selected_program switch block
    full_text = "\n".join(lines)
    prog_match = re.search(
        r"id:\s*selected_program.*?switch\s*\(p\)\s*\{(.*?)default:",
        full_text,
        re.DOTALL,
    )
    programs: set[str] = set()
    if prog_match:
        for m in re.finditer(r'case\s+0x[0-9A-Fa-f]+:\s*return\s*\{"([^"]+)"\};', prog_match.group(1)):
            programs.add(m.group(1))

    prefix = f"{ha_slugify(friendly_name)}_" if friendly_name else ""
    return prefix, entities, programs


def extract_card_entities(js_path: Path, prefix: str) -> dict[str, str]:
    """Parse ENTITY_DEFINITIONS from whirlpool-washer-panel-card.js."""
    text = js_path.read_text(encoding="utf-8")
    block_match = re.search(
        r"export\s+const\s+ENTITY_DEFINITIONS\s*=\s*Object\.freeze\(\{(.*?)\}\);",
        text,
        re.DOTALL,
    )
    if not block_match:
        raise AssertionError("ENTITY_DEFINITIONS block not found in card JS")

    result: dict[str, str] = {}
    pattern = re.compile(
        r'(\w+)\s*:\s*\{\s*domain:\s*"([^"]+)"\s*,\s*suffix:\s*"([^"]+)"\s*\}'
    )
    for m in pattern.finditer(block_match.group(1)):
        key, domain, suffix = m.group(1), m.group(2), m.group(3)
        result[key] = f"{domain}.{prefix}{suffix}"
    return result


def extract_card_dial_programs(js_path: Path) -> set[str]:
    """Parse DIAL_PROGRAMS names from whirlpool-washer-panel-card.js."""
    text = js_path.read_text(encoding="utf-8")
    block_match = re.search(
        r"const\s+DIAL_PROGRAMS\s*=\s*Object\.freeze\(\[(.*?)\]\);",
        text,
        re.DOTALL,
    )
    if not block_match:
        raise AssertionError("DIAL_PROGRAMS block not found in card JS")
    return set(re.findall(r'name:\s*"([^"]+)"', block_match.group(1)))


class TestHomeAssistantPanelParity(unittest.TestCase):
    def test_deliverables_exist(self):
        for path in (CARD_JS, PREVIEW_HTML, DASHBOARD_YAML, README_MD):
            self.assertTrue(path.is_file(), f"Missing deliverable: {path}")

    def test_card_entities_match_firmware(self):
        prefix, fw_entities, _ = extract_firmware_entities(FIRMWARE_YAML)
        self.assertEqual(prefix, "washing_machine_")
        card_entities = extract_card_entities(CARD_JS, prefix)
        self.assertGreaterEqual(len(card_entities), 45)
        self.assertIn("last_stored_fault", card_entities)
        self.assertIn("unverified_alert_flag", card_entities)
        self.assertIn("protocol_anomaly_latch", card_entities)
        self.assertIn("btn_cancel_start_delay", card_entities)
        self.assertIn("buzzer_melody", card_entities)
        self.assertIn("btn_play_melody", card_entities)
        self.assertEqual(
            card_entities["buzzer_melody"],
            "select.washing_machine_buzzer_melody",
        )
        self.assertEqual(
            card_entities["btn_play_melody"],
            "button.washing_machine_play_melody",
        )
        self.assertEqual(
            card_entities["last_stored_fault"],
            "sensor.washing_machine_last_stored_fault",
        )
        self.assertEqual(
            card_entities["unverified_alert_flag"],
            "binary_sensor.washing_machine_unverified_alert_flag",
        )
        self.assertEqual(
            card_entities["protocol_anomaly_latch"],
            "sensor.washing_machine_protocol_anomaly_latch",
        )
        self.assertEqual(
            card_entities["btn_cancel_start_delay"],
            "button.washing_machine_cancel_start_delay",
        )

        missing = sorted(
            f"{k} -> {eid}" for k, eid in card_entities.items() if eid not in fw_entities
        )
        self.assertEqual(
            missing,
            [],
            f"Card references entities not present in firmware YAML: {missing}",
        )

    def test_card_dial_programs_match_firmware(self):
        _, _, fw_programs = extract_firmware_entities(FIRMWARE_YAML)
        card_programs = extract_card_dial_programs(CARD_JS)
        self.assertEqual(len(fw_programs), 14)
        self.assertEqual(
            card_programs,
            fw_programs,
            f"Dial programs mismatch: card={sorted(card_programs)} vs firmware={sorted(fw_programs)}",
        )

    def test_preview_mock_entities_match_firmware(self):
        prefix, fw_entities, _ = extract_firmware_entities(FIRMWARE_YAML)
        preview_text = PREVIEW_HTML.read_text(encoding="utf-8")

        mock_entities: set[str] = set()
        for m in re.finditer(r"\b(sensor|binary)_([a-z0-9_]+)\s*:", preview_text):
            domain = "sensor" if m.group(1) == "sensor" else "binary_sensor"
            mock_entities.add(f"{domain}.{prefix}{m.group(2)}")

        for m in re.finditer(r"`(sensor|binary_sensor|button|select)\.\$\{PREFIX\}([a-z0-9_]+)`", preview_text):
            mock_entities.add(f"{m.group(1)}.{prefix}{m.group(2)}")

        self.assertGreaterEqual(len(mock_entities), 30)
        missing = sorted(eid for eid in mock_entities if eid not in fw_entities)
        self.assertEqual(
            missing,
            [],
            f"preview.html references entities not present in firmware YAML: {missing}",
        )

    def test_no_hardcoded_secrets_or_lan_ips(self):
        forbidden = [
            re.compile(r"\b192\.168\.\d{1,3}\.\d{1,3}\b"),
            re.compile(r"\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"),
            re.compile(r"\b172\.(?:1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}\b"),
            re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"),
            re.compile(r"!secret\s+"),
        ]
        for path in HA_DIR.rglob("*"):
            if not path.is_file():
                continue
            content = path.read_text(encoding="utf-8")
            for pat in forbidden:
                match = pat.search(content)
                self.assertIsNone(
                    match,
                    f"Forbidden secret/LAN IP pattern {pat.pattern!r} matched in {path.name}: {match.group(0) if match else ''}",
                )

    def test_js_syntax_with_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed on PATH")
        proc = subprocess.run(
            [node, "--check", str(CARD_JS)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"node --check failed on card JS:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )

        # Also validate inline module script inside preview.html
        html = PREVIEW_HTML.read_text(encoding="utf-8")
        mod_match = re.search(r'<script\s+type="module">(.*?)</script>', html, re.DOTALL)
        self.assertIsNotNone(mod_match, "Expected <script type=\"module\"> block in preview.html")
        proc2 = subprocess.run(
            [node, "--input-type=module", "--check"],
            input=mod_match.group(1),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc2.returncode,
            0,
            f"node --check failed on preview.html module script:\nSTDOUT: {proc2.stdout}\nSTDERR: {proc2.stderr}",
        )

    def test_dashboard_example_yaml_valid(self):
        text = DASHBOARD_YAML.read_text(encoding="utf-8")
        # Structural invariants: no tabs, balanced indentation, custom card registered
        for idx, line in enumerate(text.splitlines(), 1):
            self.assertNotIn("\t", line, f"Tab character in {DASHBOARD_YAML.name}:{idx}")
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(line.lstrip(" "))
            self.assertEqual(
                indent % 2,
                0,
                f"Odd indentation ({indent} spaces) in {DASHBOARD_YAML.name}:{idx}",
            )
        self.assertIn("type: custom:whirlpool-washer-panel-card", text)

        try:
            import yaml  # type: ignore
        except ModuleNotFoundError:
            yaml = None

        if yaml is not None:
            parsed = yaml.safe_load(text)
            self.assertIsInstance(parsed, dict)
            self.assertIn("views", parsed)
            self.assertGreaterEqual(len(parsed["views"]), 1)

    def test_runtime_autotest_and_prefix_autodetect_with_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed on PATH")

        card_uri = CARD_JS.resolve().as_uri()
        script = f"""
import assert from "node:assert/strict";

class MockShadowRoot {{
  constructor() {{ this.innerHTML = ""; this.listeners = new Map(); }}
  addEventListener(type, fn) {{ this.listeners.set(type, fn); }}
  removeEventListener(type, fn) {{ this.listeners.delete(type); }}
  querySelector() {{ return null; }}
}}
globalThis.HTMLElement = class {{
  attachShadow() {{ this.shadowRoot = new MockShadowRoot(); return this.shadowRoot; }}
}};
globalThis.window = globalThis;
globalThis.requestAnimationFrame = (fn) => fn();
const registry = new Map();
globalThis.customElements = {{
  get: (n) => registry.get(n),
  define: (n, c) => registry.set(n, c),
}};

const {{ WhirlpoolWasherPanelCard, CARD_VERSION, ENTITY_DEFINITIONS }} = await import({card_uri!r});
assert.equal(CARD_VERSION, "1.1.6");

function makeStates(prefix, overrides = {{}}, includeButtons = true) {{
  const melodyOptions = [
    "The Real Slim Shady (Short, C minor)",
    "The Real Slim Shady (Long, C minor)",
    "The Real Slim Shady (Long, A minor)",
    "Stan (Short, G minor)",
    "Stan (Long, G minor)",
    "Stan (Long, E minor)",
  ];
  const states = {{
    [`binary_sensor.${{prefix}}controller_online`]: {{ state: "on" }},
    [`binary_sensor.${{prefix}}door_closed`]: {{ state: "on" }},
    [`binary_sensor.${{prefix}}door_locked`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}freshcare`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}freshcare_running`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}start_delay_active`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}key_lock`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}fault_active`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}no_water`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}unverified_alert_flag`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}piezo_buzzer_active`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}timer_hold_or_rebalancing`]: {{ state: "off" }},
    [`binary_sensor.${{prefix}}i2c_bus_active`]: {{ state: "on" }},
    [`sensor.${{prefix}}cycle_state`]: {{ state: "Idle / Menu" }},
    [`sensor.${{prefix}}program`]: {{ state: "Mixed" }},
    [`sensor.${{prefix}}washing_phase`]: {{ state: "Menu / Ready" }},
    [`sensor.${{prefix}}remaining_time_formatted`]: {{ state: "1:00" }},
    [`sensor.${{prefix}}program_runtime`]: {{ state: "00:00:00" }},
    [`sensor.${{prefix}}cycle_progress`]: {{ state: "0" }},
    [`sensor.${{prefix}}start_delay_remaining_formatted`]: {{ state: "0:00" }},
    [`sensor.${{prefix}}start_delay_remaining`]: {{ state: "0" }},
    [`sensor.${{prefix}}start_delay`]: {{ state: "0.0" }},
    [`sensor.${{prefix}}temperature`]: {{ state: "40°C" }},
    [`sensor.${{prefix}}spin_speed`]: {{ state: "1000 RPM" }},
    [`sensor.${{prefix}}intensive_rinse`]: {{ state: "Off" }},
    [`sensor.${{prefix}}clean_soil_level`]: {{ state: "Off" }},
    [`sensor.${{prefix}}water_temperature`]: {{ state: "24" }},
    [`sensor.${{prefix}}fault_code`]: {{ state: "None" }},
    [`sensor.${{prefix}}last_stored_fault`]: {{ state: "Unavailable" }},
    [`sensor.${{prefix}}protocol_anomaly_latch`]: {{ state: "None" }},
  }};
  if (includeButtons) {{
    for (const def of Object.values(ENTITY_DEFINITIONS)) {{
      if (def.domain === "button") {{
        states[`button.${{prefix}}${{def.suffix}}`] = {{ state: "unknown" }};
      }}
    }}
    states[`select.${{prefix}}buzzer_melody`] = {{
      state: melodyOptions[1],
      attributes: {{ options: melodyOptions }},
    }};
  }}
  for (const [k, v] of Object.entries(overrides)) {{
    states[k] = {{ state: v }};
  }}
  return states;
}}

const fakeClick = (card, action) => card._onClick({{ target: {{ closest: () => ({{ dataset: {{ action }} }}) }} }});

// 1. Auto-detect renamed HA device prefix when using default "washing_machine_" or "auto"
const calls = [];
const renamedPrefix = "main_bathroom_washing_machine_";
const card = new WhirlpoolWasherPanelCard();
card.setConfig({{ entity_prefix: "washing_machine_", show_diagnostics: true }});
card.hass = {{
  states: makeStates(renamedPrefix),
  callService(d, s, data) {{ calls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.equal(card._resolvedPrefix, renamedPrefix);
assert.equal(card._prefixWarning, "");
assert.equal(card._computeDisplayModel().cycleState, "Idle / Menu");
fakeClick(card, "power");
assert.equal(calls.length, 1);
assert.equal(calls[0].id, `button.${{renamedPrefix}}power_toggle`);
card._busyUntil = 0;

// 2. Explicit wrong prefix shows inline warning & dim ---- instead of silent Off / Standby
card.setConfig({{ entity_prefix: "wrong_washer_" }});
card.hass = {{ states: makeStates(renamedPrefix), callService() {{}} }};
assert.ok(card._prefixWarning.includes("wrong_washer_"));
assert.equal(card._computeDisplayModel().digits, "----");
assert.ok(card.shadowRoot.innerHTML.includes("No washer entities matched prefix"));

// 3. Missing button entity in hass.states shows 4 s inline notice and skips callService
card.setConfig({{ entity_prefix: "auto" }});
const statesNoButtons = makeStates(renamedPrefix, {{}}, false);
card.hass = {{
  states: statesNoButtons,
  callService(d, s, data) {{ calls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.equal(card._resolvedPrefix, renamedPrefix);
fakeClick(card, "temperature");
assert.equal(calls.length, 1, "Missing button must not fire callService");
assert.equal(card._isBusy(), false, "Missing button must not start cooldown");
assert.ok(card._missingBtnNotice.includes(`button.${{renamedPrefix}}temperature`));

// 4. Session D Autotest Lamp Test (18:88, all LEDs & phase icons lit)
const p = "washing_machine_";
card.setConfig({{ entity_prefix: p, show_diagnostics: true }});
card.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Autotest / Service",
    [`sensor.${{p}}washing_phase`]: "Autotest (Lamp Test)",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService(d, s, data) {{ calls.push({{ d, s, id: data.entity_id }}); }},
}};
let m = card._computeDisplayModel();
assert.equal(m.digits, "1888");
assert.equal(m.showColon, true);
assert.deepEqual(m.phaseStates, [1, 1, 1]);
assert.equal(m.serviceLed, "red-on");
assert.equal(m.filterLed, "red-on");
assert.equal(m.doorLockLed, "red-on");
assert.equal(m.noWaterLed, "red-on");
assert.equal(m.freshcareLed, "white-on");
assert.equal(m.keyLockLed, "white-on");
assert.equal(m.startDelayLed, "white-on");

// 5. Session D Autotest Last Fault (F20 + solid red Call Service wrench, padlock OFF, filter OFF)
card.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Autotest / Service",
    [`sensor.${{p}}washing_phase`]: "Autotest (Last Fault)",
    [`sensor.${{p}}last_stored_fault`]: "F20 (0x14, aux 0x00)",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService(d, s, data) {{ calls.push({{ d, s, id: data.entity_id }}); }},
}};
m = card._computeDisplayModel();
assert.equal(m.digits, " F20");
assert.equal(m.showColon, false);
assert.equal(m.serviceLed, "red-on");
assert.equal(m.filterLed, "");
assert.equal(m.doorLockLed, "");
assert.equal(m.subtitle, "Autotest · Last Fault");

// Power tap during Autotest requires 2-step Cancel Cycle confirm
fakeClick(card, "power");
assert.equal(card._pendingConfirm?.entityKey, "btn_cancel_cycle");
card._dismissConfirm();

// 6. Session D Autotest Actuators (At, padlock OFF, service OFF) & Paused (Autotest)
card.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Autotest / Service",
    [`sensor.${{p}}washing_phase`]: "Autotest (Actuators)",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService() {{}},
}};
m = card._computeDisplayModel();
assert.equal(m.digits, "  At");
assert.equal(m.showColon, false);
assert.equal(m.serviceLed, "");
assert.equal(m.filterLed, "");
assert.equal(m.doorLockLed, "");

card.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Paused",
    [`sensor.${{p}}washing_phase`]: "Paused (Autotest)",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService() {{}},
}};
m = card._computeDisplayModel();
assert.equal(m.digits, "  At");
assert.equal(m.blinkDigits, true);
assert.equal(m.doorLockLed, "");

// 7. Unverified Alert Flag shows amber diagnostic chip & keeps Filter/Service LEDs inert
card.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Running",
    [`sensor.${{p}}washing_phase`]: "Washing / Main Wash",
    [`binary_sensor.${{p}}unverified_alert_flag`]: "on",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService() {{}},
}};
m = card._computeDisplayModel();
assert.equal(m.unverifiedAlert, true);
assert.equal(m.filterLed, "");
assert.equal(m.serviceLed, "");
assert.ok(card.shadowRoot.innerHTML.includes("Unverified Bus Alert"));

// 8. Short-tap zero-flicker UX: overlap guard stays active WITHOUT disabling buttons or rebuilding DOM
const tapCalls = [];
const tapCard = new WhirlpoolWasherPanelCard();
tapCard.setConfig({{ entity_prefix: p, show_diagnostics: true }});
const idleStates = makeStates(p);
tapCard.hass = {{
  states: idleStates,
  callService(d, s, data) {{ tapCalls.push({{ d, s, id: data.entity_id }}); }},
}};

// Spy on shadowRoot.innerHTML writes during a short tap + HA button timestamp update
let htmlWrites = 0;
let currentHtml = tapCard.shadowRoot.innerHTML;
Object.defineProperty(tapCard.shadowRoot, "innerHTML", {{
  get() {{ return currentHtml; }},
  set(v) {{ htmlWrites++; currentHtml = v; }},
}});

const mainBtnDisabledRe = /data-action="(?:temperature|spin_speed|intensive_rinse|freshcare|start_delay|clean_soil_level|key_lock_3s|power|start_pause)"\\s+disabled/;
assert.ok(!mainBtnDisabledRe.test(currentHtml), "Main idle buttons must start enabled");
assert.ok(/data-action="cancel_start_delay"\\s+disabled/.test(currentHtml), "Clear sub-button must start disabled when Start Delay is Off");
assert.ok(currentHtml.includes('data-card-version="1.1.6"'), "Root shell must expose data-card-version");
fakeClick(tapCard, "toggle_diag");
assert.ok(currentHtml.includes("Card Version") && currentHtml.includes("v1.1.6"), "Diagnostics drawer must display Card Version v1.1.6");
fakeClick(tapCard, "toggle_diag");
htmlWrites = 0;

fakeClick(tapCard, "temperature");
assert.equal(tapCalls.length, 1);
assert.equal(tapCalls[0].id, `button.${{p}}temperature`);
assert.equal(tapCard._isBusy(), true, "Silent overlap guard must be active after short tap");
assert.equal(tapCard._activeHold, null, "Short tap must NOT start a visual multi-second hold");
assert.equal(htmlWrites, 0, "Short tap must NOT rebuild shadowRoot.innerHTML");
assert.ok(!mainBtnDisabledRe.test(currentHtml), "Short tap must NOT disable/dim sibling buttons");

// Overlapping rapid click during 300ms cooldown is silently dropped
fakeClick(tapCard, "spin_speed");
assert.equal(tapCalls.length, 1, "Overlapping tap during cooldown must be dropped");
assert.equal(htmlWrites, 0, "Dropped overlapping tap must NOT trigger DOM rebuild");

// HA updating button.<prefix>temperature.state to a new ISO timestamp must NOT trigger DOM rebuild
const afterBtnTs = {{ ...idleStates, [`button.${{p}}temperature`]: {{ state: "2026-12-01T18:01:02.345Z" }} }};
tapCard.hass = {{
  states: afterBtnTs,
  callService(d, s, data) {{ tapCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.equal(htmlWrites, 0, "Button timestamp update must NOT rebuild DOM");

// 9. Multi-second hold (Child Lock 3s) DOES render hold progress banner & disabled interlock
tapCard._busyUntil = 0;
fakeClick(tapCard, "key_lock_3s");
assert.equal(tapCard._pendingConfirm?.entityKey, "btn_child_lock");
fakeClick(tapCard, "confirm_yes");
assert.equal(tapCalls.length, 2);
assert.equal(tapCalls[1].id, `button.${{p}}child_lock_toggle_3s_hold`);
assert.ok(tapCard._activeHold !== null, "Multi-second hold must activate _activeHold");
assert.ok(currentHtml.includes("safety-banner holding"), "Hold progress banner must render");
assert.ok(mainBtnDisabledRe.test(currentHtml), "Buttons must disable during active multi-second hold");

// 10. In-place _patchDom() path (simulating persistent browser DOM shell):
// verifies single-button .pressed pulse, zero disabled toggle on sibling buttons,
// and in-place Temperature readout update without recreating shadowRoot.innerHTML.
const makeMockEl = () => {{
  const cls = new Set();
  return {{
    disabled: false,
    title: "",
    textContent: "",
    innerHTML: "",
    className: "",
    style: {{}},
    dataset: {{}},
    attrs: {{}},
    classList: {{
      add: (c) => cls.add(c),
      remove: (c) => cls.delete(c),
      contains: (c) => cls.has(c),
      toggle: (c, force) => (force === undefined ? (cls.has(c) ? cls.delete(c) : cls.add(c)) : (force ? cls.add(c) : cls.delete(c))),
    }},
    setAttribute(k, v) {{ this.attrs[k] = v; }},
    querySelector(sel) {{ return this._children?.[sel] || null; }},
  }};
}};

const domCard = new WhirlpoolWasherPanelCard();
const tempValEl = makeMockEl();
const tempBtnEl = makeMockEl();
tempBtnEl._children = {{ ".bezel-val": tempValEl }};
const spinBtnEl = makeMockEl();
spinBtnEl._children = {{ ".bezel-val": makeMockEl() }};
const delayCancelBtnEl = makeMockEl();
const safetyTextEl = makeMockEl();
const safetyBannerEl = makeMockEl();
safetyBannerEl._children = {{ ".safety-text": safetyTextEl }};
const shellEl = makeMockEl();
const domMap = {{
  "#wwp-shell": shellEl,
  '[data-action="temperature"]': tempBtnEl,
  '[data-action="spin_speed"]': spinBtnEl,
  '[data-action="cancel_start_delay"]': delayCancelBtnEl,
  '[data-slot="digits-wrap"]': makeMockEl(),
  '[data-slot="subtitle"]': makeMockEl(),
  '[data-slot="safety-banner"]': safetyBannerEl,
  '[data-slot="config-notices"]': makeMockEl(),
  '[data-slot="telemetry"]': makeMockEl(),
}};
domCard.shadowRoot.querySelector = (sel) => domMap[sel] || null;
domCard.shadowRoot.querySelectorAll = () => [];
domCard.setConfig({{ entity_prefix: p }});
domCard.hass = {{ states: makeStates(p), callService() {{}} }};
let domWrites = 0;
let domHtml = domCard.shadowRoot.innerHTML;
Object.defineProperty(domCard.shadowRoot, "innerHTML", {{
  get() {{ return domHtml; }},
  set(v) {{ domWrites++; domHtml = v; }},
}});

// Trigger short tap on Temperature
fakeClick(domCard, "temperature");
assert.equal(tempBtnEl.classList.contains("pressed"), true, "Pressed button gets subtle .pressed class");
assert.equal(spinBtnEl.classList.contains("pressed"), false, "Sibling button stays untouched");
assert.equal(tempBtnEl.disabled, false, "Short tap must not disable pressed button");
assert.equal(spinBtnEl.disabled, false, "Short tap must not disable sibling button");
assert.equal(domWrites, 0, "Short tap must not touch shadowRoot.innerHTML");

// Simulate ESP32 reporting new Temperature 60°C -> patches in-place!
domCard.hass = {{
  states: makeStates(p, {{ [`sensor.${{p}}temperature`]: "60°C" }}),
  callService() {{}},
}};
assert.equal(domWrites, 0, "Sensor update must patch in-place without shadowRoot.innerHTML teardown");
assert.equal(tempValEl.textContent, "60°C", "Temperature readout updates in-place");
assert.equal(spinBtnEl.disabled, false, "Sibling button remains enabled during in-place update");

// 11. Protocol Anomaly Latch: hidden when "None", read-only amber telemetry chip when latched
// (visible even with show_diagnostics: false, NO inline Clear button, NO black-glass fault glow),
// collapsed Diagnostics Anomaly badge + expanded full value + Reset I2C Diagnostics button.
const anomalyPayload = "S1:18->58 S=[85 58 01 04 00 00 1A]";
const anomCalls = [];
const anomCard = new WhirlpoolWasherPanelCard();
anomCard.setConfig({{ entity_prefix: p, show_telemetry_bar: true, show_diagnostics: false }});
anomCard.hass = {{
  states: makeStates(p, {{ [`sensor.${{p}}protocol_anomaly_latch`]: "None" }}),
  callService(d, s, data) {{ anomCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.ok(!anomCard.shadowRoot.innerHTML.includes("Protocol Anomaly:"), "Clear latch must not show telemetry chip");

// Latch anomaly while show_diagnostics is false -> read-only chip appears, glass stays untouched
anomCard.hass = {{
  states: makeStates(p, {{ [`sensor.${{p}}protocol_anomaly_latch`]: anomalyPayload }}),
  callService(d, s, data) {{ anomCalls.push({{ d, s, id: data.entity_id }}); }},
}};
const latchedNoDiagHtml = anomCard.shadowRoot.innerHTML;
assert.ok(latchedNoDiagHtml.includes("anomaly-chip"), "Latched anomaly must show read-only amber chip");
assert.ok(latchedNoDiagHtml.includes("Protocol Anomaly:"), "Chip must label Protocol Anomaly");
assert.ok(latchedNoDiagHtml.includes("S1:18-&gt;58"), "Chip must include escaped anomaly payload");
assert.ok(!latchedNoDiagHtml.includes('data-action="reset_i2c"'), "Read-only telemetry chip must NOT have an inline Clear/Reset button");
assert.ok(!latchedNoDiagHtml.includes('class="glass-screen fault-glow"'), "Protocol Anomaly Latch must NOT add fault glow to black glass");

// With Diagnostics enabled: collapsed header shows Anomaly badge; expanded shows full value + Reset I2C Diagnostics
anomCard.setConfig({{ entity_prefix: p, show_telemetry_bar: true, show_diagnostics: true }});
anomCard.hass = {{
  states: makeStates(p, {{ [`sensor.${{p}}protocol_anomaly_latch`]: anomalyPayload }}),
  callService(d, s, data) {{ anomCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.ok(anomCard.shadowRoot.innerHTML.includes("diag-badge-warn"), "Collapsed Diagnostics header must show Anomaly badge when latched");
fakeClick(anomCard, "toggle_diag");
const diagOpenHtml = anomCard.shadowRoot.innerHTML;
assert.ok(diagOpenHtml.includes("Protocol Anomaly Latch"), "Diagnostics body must show Protocol Anomaly Latch box");
assert.ok(diagOpenHtml.includes("S1:18-&gt;58 S=[85 58 01 04 00 00 1A]"), "Diagnostics body must display full anomaly string");
assert.ok(diagOpenHtml.includes("Reset I2C Diagnostics"), "Reset button must use exact Reset I2C Diagnostics label");
fakeClick(anomCard, "reset_i2c");
assert.equal(anomCalls.length, 1);
assert.equal(anomCalls[0].id, `button.${{p}}reset_i2c_diagnostics`);

// Verify zero-rebuild in-place patching when protocol_anomaly_latch transitions None -> latched -> None
const telemetrySlotEl = domMap['[data-slot="telemetry"]'];
domCard.hass = {{
  states: makeStates(p, {{ [`sensor.${{p}}protocol_anomaly_latch`]: anomalyPayload }}),
  callService() {{}},
}};
assert.equal(domWrites, 0, "Protocol anomaly latch transition must patch in-place with 0 shadowRoot.innerHTML rebuilds");
assert.ok(telemetrySlotEl.innerHTML.includes("anomaly-chip"), "In-place telemetry slot must render anomaly chip");
domCard.hass = {{
  states: makeStates(p, {{ [`sensor.${{p}}protocol_anomaly_latch`]: "None" }}),
  callService() {{}},
}};
assert.equal(domWrites, 0, "Protocol anomaly clear transition must patch in-place with 0 shadowRoot.innerHTML rebuilds");
assert.ok(!telemetrySlotEl.innerHTML.includes("anomaly-chip"), "In-place telemetry slot must remove anomaly chip once cleared");

// 12. Live mid-cycle hard faults (F05 Filter Clogged vs F06 Call Service)
const faultCard = new WhirlpoolWasherPanelCard();
faultCard.setConfig({{ entity_prefix: p, show_diagnostics: true }});
faultCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Fault",
    [`sensor.${{p}}washing_phase`]: "Fault (F05)",
    [`sensor.${{p}}fault_code`]: "F05",
    [`binary_sensor.${{p}}fault_active`]: "on",
    [`binary_sensor.${{p}}water_filter_clogged`]: "on",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService() {{}},
}};
let fm = faultCard._computeDisplayModel();
assert.equal(fm.digits, " F05");
assert.equal(fm.showColon, false);
assert.equal(fm.blinkDigits, true);
assert.equal(fm.alertRedDigits, true);
assert.equal(fm.filterLed, "red-blink");
assert.equal(fm.serviceLed, "");
assert.deepEqual(fm.phaseStates, [0, 0, 0]);
assert.ok(fm.subtitle.includes("Water Filter Clogged"));
fakeClick(faultCard, "power");
assert.equal(faultCard._pendingConfirm?.entityKey, "btn_cancel_cycle");
faultCard._dismissConfirm();

faultCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Fault",
    [`sensor.${{p}}washing_phase`]: "Fault (F06)",
    [`sensor.${{p}}fault_code`]: "F06",
    [`binary_sensor.${{p}}fault_active`]: "on",
    [`binary_sensor.${{p}}water_filter_clogged`]: "off",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService() {{}},
}};
fm = faultCard._computeDisplayModel();
assert.equal(fm.digits, " F06");
assert.equal(fm.filterLed, "");
assert.equal(fm.serviceLed, "red-blink");
assert.ok(fm.subtitle.includes("Call Service (F06)"));

// 13. Start Delay Cancel sub-button (Option 2 Idle sweep, Option 3 Active/Paused countdown,
// early live auto-clear, Key Lock ON guard, confirm_start_delay: true, and in-place _patchDom)
const delayCalls = [];
const delayCard = new WhirlpoolWasherPanelCard();
delayCard.setConfig({{ entity_prefix: p }});

// 13a. Idle with Start Delay Off -> sub-button disabled & quiet; click is a no-op
delayCard.hass = {{
  states: makeStates(p),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.ok(/data-action="cancel_start_delay"\\s+disabled/.test(delayCard.shadowRoot.innerHTML));
fakeClick(delayCard, "cancel_start_delay");
assert.equal(delayCard._pendingConfirm, null);
assert.equal(delayCalls.length, 0);

// 13b. Option 2 (Idle with 0:30 armed): amber confirm -> fires cancel_start_delay -> early auto-clear
delayCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}start_delay`]: "0.5",
    [`sensor.${{p}}start_delay_remaining`]: "30",
    [`sensor.${{p}}start_delay_remaining_formatted`]: "0:30",
    [`binary_sensor.${{p}}start_delay_active`]: "on",
  }}),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.ok(delayCard.shadowRoot.innerHTML.includes("armed-idle"));
fakeClick(delayCard, "cancel_start_delay");
assert.equal(delayCard._pendingConfirm?.entityKey, "btn_cancel_start_delay");
assert.equal(delayCard._pendingConfirm?.danger, false);
assert.equal(delayCard._pendingConfirm?.holdKind, "cancel_start_delay");
assert.ok(delayCard._pendingConfirm.holdMs >= 15000 && delayCard._pendingConfirm.holdMs <= 22000);
fakeClick(delayCard, "confirm_yes");
assert.equal(delayCalls.length, 1);
assert.equal(delayCalls[0].id, `button.${{p}}cancel_start_delay`);
assert.equal(delayCard._activeHold?.kind, "cancel_start_delay");

// Early auto-clear as soon as live I2C reports Start Delay Off!
delayCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}start_delay`]: "0.0",
    [`sensor.${{p}}start_delay_remaining`]: "0",
    [`sensor.${{p}}start_delay_remaining_formatted`]: "0:00",
    [`binary_sensor.${{p}}start_delay_active`]: "off",
  }}),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.equal(delayCard._activeHold, null, "Option 2 sweep must early-clear _activeHold when delay reaches Off");

// 13c. Option 3 (Active Start Delay): red danger confirm -> fires cancel_start_delay -> early auto-clear on Running
delayCard._busyUntil = 0;
delayCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Start Delay",
    [`sensor.${{p}}washing_phase`]: "Waiting (Start Delay)",
    [`sensor.${{p}}start_delay`]: "0.5",
    [`sensor.${{p}}start_delay_remaining`]: "29",
    [`sensor.${{p}}start_delay_remaining_formatted`]: "0:29",
    [`binary_sensor.${{p}}start_delay_active`]: "on",
  }}),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.ok(delayCard.shadowRoot.innerHTML.includes("armed-active"));
fakeClick(delayCard, "cancel_start_delay");
assert.equal(delayCard._pendingConfirm?.entityKey, "btn_cancel_start_delay");
assert.equal(delayCard._pendingConfirm?.danger, true);
assert.ok(delayCard._pendingConfirm.label.includes("start wash NOW"));
fakeClick(delayCard, "confirm_yes");
assert.equal(delayCalls.length, 2);
assert.equal(delayCalls[1].id, `button.${{p}}cancel_start_delay`);
assert.equal(delayCard._activeHold?.kind, "cancel_start_delay");
delayCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Running",
    [`sensor.${{p}}washing_phase`]: "Entrapment / Startup",
    [`binary_sensor.${{p}}door_locked`]: "on",
  }}),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
assert.equal(delayCard._activeHold, null, "Option 3 sweep must early-clear _activeHold once wash starts Running");

// 13d. Option 3 (Paused Start Delay): amber confirm
delayCard._busyUntil = 0;
delayCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}cycle_state`]: "Paused",
    [`sensor.${{p}}washing_phase`]: "Paused (Start Delay)",
    [`sensor.${{p}}start_delay`]: "0.5",
    [`sensor.${{p}}start_delay_remaining`]: "29",
    [`sensor.${{p}}start_delay_remaining_formatted`]: "0:29",
    [`binary_sensor.${{p}}start_delay_active`]: "on",
  }}),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
fakeClick(delayCard, "cancel_start_delay");
assert.equal(delayCard._pendingConfirm?.danger, false);
assert.ok(delayCard._pendingConfirm.label.includes("paused Start Delay"));
delayCard._dismissConfirm();

// 13e. Key Lock ON guard: blocks sweep and surfaces amber unlock notice
delayCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}start_delay`]: "0.5",
    [`binary_sensor.${{p}}start_delay_active`]: "on",
    [`binary_sensor.${{p}}key_lock`]: "on",
  }}),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
fakeClick(delayCard, "cancel_start_delay");
assert.equal(delayCard._pendingConfirm, null, "Key Lock ON must not open cancel sweep confirm");
assert.equal(delayCalls.length, 2, "Key Lock ON must not call cancel_start_delay");
assert.ok(delayCard._missingBtnNotice.includes("Key Lock is ON"));
assert.equal(delayCard._missingBtnIsError, false);

// 13f. Optional confirm_start_delay: true guards accidental main Start Delay tap
delayCard.setConfig({{ entity_prefix: p, confirm_start_delay: true }});
delayCard.hass = {{
  states: makeStates(p),
  callService(d, s, data) {{ delayCalls.push({{ d, s, id: data.entity_id }}); }},
}};
fakeClick(delayCard, "start_delay");
assert.equal(delayCalls.length, 2, "confirm_start_delay must block immediate single-tap Start Delay");
assert.equal(delayCard._pendingConfirm?.entityKey, "btn_start_delay");
fakeClick(delayCard, "confirm_yes");
assert.equal(delayCalls.length, 3);
assert.equal(delayCalls[2].id, `button.${{p}}start_delay`);
assert.equal(delayCard._activeHold, null, "Confirmed short Start Delay tap must not trigger multi-second hold");

// 13g. In-place _patchDom() updates Clear sub-button and live sweep text with 0 innerHTML rebuilds
domCard._busyUntil = 0;
domCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}start_delay`]: "0.5",
    [`sensor.${{p}}start_delay_remaining`]: "30",
    [`sensor.${{p}}start_delay_remaining_formatted`]: "0:30",
    [`binary_sensor.${{p}}start_delay_active`]: "on",
  }}),
  callService() {{}},
}};
assert.equal(domWrites, 0, "Arming Start Delay must patch in-place with 0 shadowRoot.innerHTML rebuilds");
assert.equal(delayCancelBtnEl.disabled, false);
assert.equal(delayCancelBtnEl.classList.contains("armed-idle"), true);

fakeClick(domCard, "cancel_start_delay");
fakeClick(domCard, "confirm_yes");
const bannerBeforeStep = safetyBannerEl.innerHTML;
domCard.hass = {{
  states: makeStates(p, {{
    [`sensor.${{p}}start_delay`]: "6.0",
    [`sensor.${{p}}start_delay_remaining`]: "360",
    [`sensor.${{p}}start_delay_remaining_formatted`]: "6:00",
    [`binary_sensor.${{p}}start_delay_active`]: "on",
  }}),
  callService() {{}},
}};
assert.equal(domWrites, 0, "Live sweep step update must patch in-place with 0 shadowRoot.innerHTML rebuilds");
assert.equal(safetyBannerEl.innerHTML, bannerBeforeStep, "Live step update must NOT rewrite safety banner progress bar");
assert.equal(safetyTextEl.textContent, "Clearing Start Delay (6:00)...", "Live sweep text updates in-place");

// 14. Buzzer Melody dropdown + Play / Stop button work in Standby & Running
const melCalls = [];
const melCard = new WhirlpoolWasherPanelCard();
melCard.setConfig({{ entity_prefix: p }});
melCard.hass = {{
  states: makeStates(p, {{ [`sensor.${{p}}cycle_state`]: "Off / Standby" }}),
  callService(d, s, data) {{ melCalls.push({{ d, s, data }}); }},
}};
const melHtml = melCard.shadowRoot.innerHTML;
assert.ok(melHtml.includes('data-action="melody_select"'), "Melody dropdown must render");
assert.ok(melHtml.includes("Stan (Long, G minor)"), "Melody options must render");
assert.ok(!/data-action="play_melody"[^>]*disabled/.test(melHtml), "Play Melody must stay enabled in Off / Standby");
melCard._onChange({{ target: {{ closest: () => ({{ dataset: {{ action: "melody_select" }}, value: "Stan (Long, G minor)" }}) }} }});
assert.equal(melCalls.length, 1);
assert.equal(melCalls[0].d, "select");
assert.equal(melCalls[0].s, "select_option");
assert.equal(melCalls[0].data.entity_id, `select.${{p}}buzzer_melody`);
assert.equal(melCalls[0].data.option, "Stan (Long, G minor)");
melCard._busyUntil = 0;
fakeClick(melCard, "play_melody");
assert.equal(melCalls.length, 2);
assert.equal(melCalls[1].d, "button");
assert.equal(melCalls[1].s, "press");
assert.equal(melCalls[1].data.entity_id, `button.${{p}}play_melody`);

melCard._clearTimers();
delayCard._clearTimers();
faultCard._clearTimers();
anomCard._clearTimers();
domCard._clearTimers();
tapCard._clearTimers();
card._clearTimers();
"""
        proc = subprocess.run(
            [node, "--input-type=module"],
            input=script,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Node runtime verification failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
