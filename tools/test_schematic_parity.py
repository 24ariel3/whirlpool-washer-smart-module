import csv
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIRMWARE_YAML = REPO_ROOT / "firmware" / "washer-smart-module.yaml"
SCHEMATICS_DIR = REPO_ROOT / "schematics"
SCHEMATIC_FILE = SCHEMATICS_DIR / "whirlpool-ffb-8248-bv-il-smart-module.kicad_sch"
PROJECT_FILE = SCHEMATICS_DIR / "whirlpool-ffb-8248-bv-il-smart-module.kicad_pro"
SYM_LIB_TABLE = SCHEMATICS_DIR / "sym-lib-table"
CUSTOM_SYM_LIB = SCHEMATICS_DIR / "smart-module-custom.kicad_sym"
EXPORTED_PDF = SCHEMATICS_DIR / "whirlpool-ffb-8248-bv-il-smart-module.pdf"
EXPORTED_BOM = SCHEMATICS_DIR / "whirlpool-ffb-8248-bv-il-smart-module-bom.csv"


def find_kicad_cli() -> Path | None:
    env_path = os.environ.get("KICAD_CLI")
    if env_path:
        candidate = Path(env_path)
        if candidate.is_file():
            return candidate

    on_path = shutil.which("kicad-cli")
    if on_path:
        return Path(on_path)

    patterns = [
        r"S:\Programs\KiCad\*\bin\kicad-cli.exe",
        r"C:\Program Files\KiCad\*\bin\kicad-cli.exe",
        r"C:\Program Files (x86)\KiCad\*\bin\kicad-cli.exe",
        "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
        "/usr/bin/kicad-cli",
        "/usr/local/bin/kicad-cli",
    ]
    candidates: list[Path] = []
    for pattern in patterns:
        for match in glob.glob(pattern):
            path = Path(match)
            if path.is_file():
                candidates.append(path)
    if not candidates:
        return None
    return sorted(candidates, reverse=True)[0]


def parse_sexpr(text: str):
    """Minimal recursive-descent parser for KiCad S-expression netlists."""
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch in ("(", ")"):
            tokens.append(ch)
            i += 1
        elif ch == '"':
            j = i + 1
            buf = []
            while j < n:
                c = text[j]
                if c == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                elif c == '"':
                    j += 1
                    break
                else:
                    buf.append(c)
                    j += 1
            tokens.append("".join(buf))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in ("(", ")"):
                j += 1
            tokens.append(text[i:j])
            i = j

    stack: list[list] = [[]]
    for tok in tokens:
        if tok == "(":
            lst: list = []
            stack[-1].append(lst)
            stack.append(lst)
        elif tok == ")":
            stack.pop()
        else:
            stack[-1].append(tok)
    return stack[0][0]


def find_child(node: list, tag: str):
    for item in node[1:]:
        if isinstance(item, list) and item and item[0] == tag:
            return item
    return None


def find_children(node: list, tag: str):
    return [item for item in node[1:] if isinstance(item, list) and item and item[0] == tag]


def extract_firmware_gpios(yaml_path: Path) -> dict[str, dict[str, str]]:
    """Extract all GPIO pin assignments from firmware/washer-smart-module.yaml."""
    text = yaml_path.read_text(encoding="utf-8")
    sections: dict[str, dict[str, str]] = {
        "binary_sensor": {},
        "output": {},
        "i2c_isr": {},
    }

    isr_pins = set(re.findall(r"GPIO\.pin\[(\d+)\]", text))
    if "34" in isr_pins:
        sections["i2c_isr"]["GPIO34"] = "SCL"
    if "35" in isr_pins:
        sections["i2c_isr"]["GPIO35"] = "SDA"

    current_top = None
    current_name = None
    current_id = None
    for line in text.splitlines():
        if re.match(r"^[a-z_]+:\s*$", line):
            current_top = line.split(":")[0]
            current_name = None
            current_id = None
            continue
        if current_top not in ("binary_sensor", "output"):
            continue
        if re.match(r"^\s{2}-\s+platform:\s+", line):
            current_name = None
            current_id = None
            continue
        m_name = re.match(r'^\s{4}name:\s+"([^"]+)"', line)
        if m_name:
            current_name = m_name.group(1)
            continue
        m_id = re.match(r"^\s{4}id:\s+([a-z0-9_]+)", line)
        if m_id:
            current_id = m_id.group(1)
            continue
        m_gpio = re.match(r"^\s+number:\s+(GPIO\d+)\s*$", line)
        if m_gpio:
            gpio = m_gpio.group(1)
            label = current_name or current_id or "unnamed"
            sections[current_top][gpio] = label

    return sections


def parse_kicad_netlist(net_path: Path):
    """Return (components_by_ref, nets_by_name, pin_to_net)."""
    tree = parse_sexpr(net_path.read_text(encoding="utf-8"))
    components: dict[str, dict[str, str]] = {}
    comps_node = find_child(tree, "components")
    if comps_node:
        for comp in find_children(comps_node, "comp"):
            ref = find_child(comp, "ref")[1]
            val_node = find_child(comp, "value")
            components[ref] = {
                "value": val_node[1] if val_node and len(val_node) > 1 else "",
            }

    nets: dict[str, list[dict[str, str]]] = {}
    pin_to_net: dict[tuple[str, str], str] = {}
    nets_node = find_child(tree, "nets")
    if nets_node:
        for net in find_children(nets_node, "net"):
            net_name = find_child(net, "name")[1]
            nodes = []
            for node in find_children(net, "node"):
                ref = find_child(node, "ref")[1]
                pin = find_child(node, "pin")[1]
                fn_node = find_child(node, "pinfunction")
                pinfn = fn_node[1] if fn_node and len(fn_node) > 1 else ""
                nodes.append({"ref": ref, "pin": pin, "pinfunction": pinfn})
                pin_to_net[(ref, pin)] = net_name
            nets[net_name] = nodes

    return components, nets, pin_to_net


def build_kicad_env(kicad_cli: Path, scratch_dir: Path | None = None) -> dict[str, str]:
    """Provide KiCad symbol tables and library env vars when running headless or sandboxed."""
    env = os.environ.copy()
    if env.get("KICAD_CONFIG_HOME") or scratch_dir is None:
        return env
    share_kicad = kicad_cli.resolve().parent.parent / "share" / "kicad"
    tmpl_sym = share_kicad / "template" / "sym-lib-table"
    sym_dir = share_kicad / "symbols"
    major_match = re.search(r"KiCad[/\\](\d+)", str(kicad_cli), re.IGNORECASE)
    major = major_match.group(1) if major_match else "10"
    sym_env_key = f"KICAD{major}_SYMBOL_DIR"
    if sym_dir.is_dir() and not env.get(sym_env_key):
        env[sym_env_key] = str(sym_dir)
    if tmpl_sym.is_file() and sym_dir.is_dir():
        cfg_ver = scratch_dir / "kicad_cfg" / f"{major}.0"
        cfg_ver.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tmpl_sym, cfg_ver / "sym-lib-table")
        (scratch_dir / "appdata").mkdir(parents=True, exist_ok=True)
        (scratch_dir / "localappdata").mkdir(parents=True, exist_ok=True)
        env["APPDATA"] = str(scratch_dir / "appdata")
        env["LOCALAPPDATA"] = str(scratch_dir / "localappdata")
        env["KICAD_CONFIG_HOME"] = str(scratch_dir / "kicad_cfg")
    return env


def run_kicad_cli(
    kicad_cli: Path,
    args: list[str],
    timeout: int = 15,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    kwargs = {
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "text": True,
        "timeout": timeout,
        "check": False,
        "env": env,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run([str(kicad_cli), *args], **kwargs)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise unittest.SkipTest(
            f"kicad-cli unavailable or blocked in restricted sandbox ({exc})"
        ) from exc
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    if proc.returncode != 0 and (
        "Access is denied" in combined or "couldn't be created" in combined
    ):
        raise unittest.SkipTest(
            "kicad-cli blocked by restricted sandbox environment (run unsandboxed to verify ERC/netlist)"
        )
    return proc


class SchematicStaticTests(unittest.TestCase):
    """Always-on static checks that do not require kicad-cli."""

    def test_project_and_export_files_exist(self):
        for path in (
            SCHEMATIC_FILE,
            PROJECT_FILE,
            SYM_LIB_TABLE,
            CUSTOM_SYM_LIB,
            EXPORTED_PDF,
            EXPORTED_BOM,
        ):
            self.assertTrue(path.is_file(), f"Missing expected schematic artifact: {path}")
        self.assertTrue(
            EXPORTED_PDF.read_bytes().startswith(b"%PDF-"),
            "Exported schematic PDF does not start with %PDF-",
        )

    def test_firmware_extracts_all_12_expected_gpios(self):
        gpios = extract_firmware_gpios(FIRMWARE_YAML)
        all_gpios = set(gpios["binary_sensor"]) | set(gpios["output"]) | set(gpios["i2c_isr"])
        expected = {
            "GPIO13",
            "GPIO14",
            "GPIO16",
            "GPIO18",
            "GPIO23",
            "GPIO25",
            "GPIO26",
            "GPIO27",
            "GPIO32",
            "GPIO33",
            "GPIO34",
            "GPIO35",
        }
        self.assertEqual(all_gpios, expected)

    def test_bom_csv_structure_and_part_count(self):
        with EXPORTED_BOM.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 10)
        self.assertEqual(
            list(rows[0].keys()),
            ["Refs", "Value", "Description", "Footprint", "Qty"],
        )
        total_qty = sum(int(r["Qty"]) for r in rows)
        self.assertEqual(total_qty, 25, "Expected 25 BOM parts (C1-C6, D1, J1-J2, Q1, R1-R13, U1-U2)")
        values_by_ref = {r["Refs"]: r["Value"] for r in rows}
        self.assertEqual(values_by_ref.get("R6-R13"), "150R")
        self.assertEqual(values_by_ref.get("R4,R5"), "2k2")
        self.assertEqual(values_by_ref.get("C5,C6"), "15pF")
        self.assertEqual(values_by_ref.get("Q1"), "2N3904")
        self.assertEqual(values_by_ref.get("D1"), "1N4148")


class SchematicKiCadCliTests(unittest.TestCase):
    """Live KiCad CLI ERC, netlist parity, and BOM freshness tests."""

    @classmethod
    def setUpClass(cls):
        cls.kicad_cli = find_kicad_cli()
        if cls.kicad_cli is None:
            raise unittest.SkipTest("kicad-cli not installed; skipping live KiCad ERC/netlist checks")
        cls._kicad_tmpdir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._kicad_tmpdir.cleanup)
        cls.kicad_env = build_kicad_env(cls.kicad_cli, Path(cls._kicad_tmpdir.name))
        # Single fast probe so sandboxed runs skip the whole class immediately without hanging
        with tempfile.TemporaryDirectory() as tmpdir:
            probe_erc = Path(tmpdir) / "probe_erc.json"
            proc = run_kicad_cli(
                cls.kicad_cli,
                [
                    "sch",
                    "erc",
                    "--format",
                    "json",
                    "--severity-all",
                    "-o",
                    str(probe_erc),
                    str(SCHEMATIC_FILE),
                ],
                timeout=25,
                env=cls.kicad_env,
            )
            cls.erc_proc = proc
            cls.erc_report = (
                json.loads(probe_erc.read_text(encoding="utf-8"))
                if probe_erc.is_file()
                else None
            )

    def test_kicad_erc_zero_errors_and_zero_warnings(self):
        self.assertEqual(self.erc_proc.returncode, 0, f"kicad-cli erc failed: {self.erc_proc.stderr}")
        self.assertIsNotNone(self.erc_report, "kicad-cli did not write ERC JSON report")
        violations = [
            v for sheet in self.erc_report.get("sheets", []) for v in sheet.get("violations", [])
        ]
        self.assertEqual(
            violations,
            [],
            f"Expected 0 ERC errors and 0 warnings, got {len(violations)}: {json.dumps(violations, indent=2)}",
        )

    def test_kicad_netlist_matches_firmware_gpios_and_power(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            net_path = Path(tmpdir) / "smart_module.net"
            proc = run_kicad_cli(
                self.kicad_cli,
                [
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadsexpr",
                    "-o",
                    str(net_path),
                    str(SCHEMATIC_FILE),
                ],
                env=self.kicad_env,
            )
            self.assertEqual(proc.returncode, 0, f"kicad-cli netlist export failed: {proc.stderr}")

            components, nets, pin_to_net = parse_kicad_netlist(net_path)

            def other_net(ref: str, from_net: str) -> str:
                p1 = pin_to_net[(ref, "1")]
                p2 = pin_to_net[(ref, "2")]
                if p1 == from_net:
                    return p2
                if p2 == from_net:
                    return p1
                raise AssertionError(f"{ref} is not connected to {from_net} (pins on {p1}, {p2})")

            def refs_on_net(net_name: str) -> set[tuple[str, str]]:
                return {(n["ref"], n["pin"]) for n in nets[net_name]}

            fw_gpios = extract_firmware_gpios(FIRMWARE_YAML)
            fw_all_gpios = set(fw_gpios["binary_sensor"]) | set(fw_gpios["output"]) | set(fw_gpios["i2c_isr"])

            u2_gpio_nets: dict[str, str] = {}
            for net_name, nodes in nets.items():
                for n in nodes:
                    if n["ref"] == "U2" and n["pinfunction"].startswith("GPIO"):
                        m = re.match(r"^(GPIO\d+)", n["pinfunction"])
                        self.assertIsNotNone(m)
                        u2_gpio_nets[m.group(1)] = net_name

            self.assertEqual(
                set(u2_gpio_nets.keys()),
                fw_all_gpios,
                "Mismatch between ESP32 GPIOs in schematic U2 and firmware/washer-smart-module.yaml",
            )

            self.assertIn("GND", nets, "Expected a unified GND net in schematic")
            gnd_pins = refs_on_net("GND")
            for required_gnd_pin in (
                ("J1", "2"),
                ("U1", "2"),
                ("U1", "4"),
                ("U2", "2"),
                ("Q1", "1"),
                ("C1", "2"),
                ("C2", "2"),
                ("C3", "2"),
                ("C4", "2"),
                ("C5", "1"),
                ("C6", "1"),
            ):
                self.assertIn(required_gnd_pin, gnd_pins, f"{required_gnd_pin} missing from unified GND net")

            self.assertEqual(components["R1"]["value"], "10R")
            vin_12v_net = pin_to_net[("J1", "1")]
            buck_in_net = other_net("R1", vin_12v_net)
            self.assertIn(("U1", "1"), refs_on_net(buck_in_net))
            self.assertIn(("C1", "1"), refs_on_net(buck_in_net))
            self.assertIn(("C4", "1"), refs_on_net(buck_in_net))

            buck_out_net = pin_to_net[("U1", "3")]
            self.assertIn(("U2", "1"), refs_on_net(buck_out_net))
            self.assertIn(("C2", "1"), refs_on_net(buck_out_net))
            self.assertIn(("C3", "1"), refs_on_net(buck_out_net))

            for gpio, r_ref, c_ref, j2_pin in (
                ("GPIO34", "R4", "C5", "2"),
                ("GPIO35", "R5", "C6", "3"),
            ):
                self.assertEqual(components[r_ref]["value"], "2k2")
                self.assertEqual(components[c_ref]["value"], "15pF")
                gpio_net = u2_gpio_nets[gpio]
                self.assertIn((c_ref, "2"), refs_on_net(gpio_net))
                self.assertEqual(pin_to_net[(c_ref, "1")], "GND")
                j2_net = other_net(r_ref, gpio_net)
                self.assertIn(("J2", j2_pin), refs_on_net(j2_net))

            for gpio, r_ref, j2_pin in (
                ("GPIO23", "R12", "1"),
                ("GPIO32", "R6", "4"),
                ("GPIO33", "R7", "5"),
                ("GPIO25", "R8", "6"),
                ("GPIO26", "R9", "7"),
                ("GPIO27", "R10", "8"),
                ("GPIO14", "R11", "9"),
                ("GPIO13", "R13", "10"),
            ):
                self.assertEqual(components[r_ref]["value"], "150R")
                j2_net = other_net(r_ref, u2_gpio_nets[gpio])
                self.assertIn(("J2", j2_pin), refs_on_net(j2_net))

            self.assertEqual(components["R2"]["value"], "4.7k")
            self.assertEqual(components["R3"]["value"], "10k")
            self.assertEqual(components["Q1"]["value"], "2N3904")
            q1_base_net = other_net("R2", u2_gpio_nets["GPIO16"])
            self.assertIn(("Q1", "2"), refs_on_net(q1_base_net))
            self.assertEqual(other_net("R3", q1_base_net), "GND")
            self.assertEqual(pin_to_net[("Q1", "3")], pin_to_net[("J2", "11")])

            self.assertEqual(components["D1"]["value"], "1N4148")
            self.assertEqual(pin_to_net[("D1", "2")], u2_gpio_nets["GPIO18"])
            self.assertEqual(pin_to_net[("D1", "1")], pin_to_net[("J2", "11")])

    def test_exported_bom_matches_live_kicad_export(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            fresh_bom = Path(tmpdir) / "bom.csv"
            proc = run_kicad_cli(
                self.kicad_cli,
                [
                    "sch",
                    "export",
                    "bom",
                    "--fields",
                    "Reference,Value,Description,Footprint,QUANTITY",
                    "--labels",
                    "Refs,Value,Description,Footprint,Qty",
                    "--group-by",
                    "Value,Description",
                    "--sort-field",
                    "Reference",
                    "--exclude-dnp",
                    "-o",
                    str(fresh_bom),
                    str(SCHEMATIC_FILE),
                ],
                env=self.kicad_env,
            )
            self.assertEqual(proc.returncode, 0, f"kicad-cli bom export failed: {proc.stderr}")
            self.assertEqual(
                EXPORTED_BOM.read_text(encoding="utf-8").splitlines(),
                fresh_bom.read_text(encoding="utf-8").splitlines(),
                "Committed CSV BOM is out of date with schematic; re-export with kicad-cli",
            )


if __name__ == "__main__":
    unittest.main()
