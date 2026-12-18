"""Prepare a stamped ESPHome YAML and verify the running washer application."""

import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import struct
import sys
from urllib.parse import urlsplit

import requests


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "firmware" / "washer-smart-module.yaml"
BUILD_ROOT = ROOT / "tmp" / "firmware-builds"
PLACEHOLDER = re.compile(rb'(?m)^  washer_source_sha256: "untracked"(?=\r?$)')
IDENTITY = re.compile(
    r"version=(\S+) source_sha256=([0-9a-f]{64}|untracked) app_sha256=([0-9a-f]{64}|unavailable)"
)


def prepare():
    source = SOURCE.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    stamped, count = PLACEHOLDER.subn(
        b'  washer_source_sha256: "' + digest.encode("ascii") + b'"', source
    )
    if count != 1:
        raise ValueError("Expected exactly one untracked washer_source_sha256 substitution in the source YAML")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = BUILD_ROOT / f"{timestamp}-{digest[:12]}"
    folder.mkdir(parents=True, exist_ok=False)
    (folder / SOURCE.name).write_bytes(source)
    dashboard_yaml = folder / "washing-machine.yaml"
    dashboard_yaml.write_bytes(stamped)
    print(f"YAML SHA-256  {digest}")
    print(f"Paste into the ESPHome Dashboard  {dashboard_yaml}")
    print(f"Save the OTA image from that build in  {folder}")


def ota_sha256(path):
    """Validate an unsigned ESP-IDF ESP32 app image and return its appended digest."""
    data = path.read_bytes()
    if (len(data) < 36 or data[0] != 0xE9 or not 1 <= data[1] <= 16
            or data[12:14] != b"\x00\x00" or data[23] != 1):
        raise ValueError("Expected an ESP32 OTA application image with an appended digest")

    offset = 24
    for index in range(data[1]):
        if offset + 8 > len(data):
            raise ValueError("Truncated ESP32 image segment header")
        size = struct.unpack_from("<I", data, offset + 4)[0]
        offset += 8
        if offset + size > len(data):
            raise ValueError("Truncated ESP32 image segment")
        if index == 0 and (size < 4 or data[offset:offset + 4] != b"\x32\x54\xcd\xab"):
            raise ValueError("Expected an ESP-IDF application descriptor")
        offset += size

    # The format puts the XOR checksum on the last byte of a 16-byte block.
    digest_start = (offset + 16) & ~15
    if digest_start + 32 != len(data):
        raise ValueError("Expected one unsigned OTA app image with no trailing data")
    digest = hashlib.sha256(data[:digest_start]).digest()
    if digest != data[digest_start:]:
        raise ValueError("OTA image SHA-256 does not match its embedded digest")
    return digest.hex()


def read_identity(device):
    url = urlsplit(device)
    if (url.scheme not in ("http", "https") or not url.hostname or "@" in url.netloc
            or url.path not in ("", "/") or url.query or url.fragment):
        raise ValueError("Use an HTTP base URL without credentials or a path")
    with requests.Session() as http:
        http.trust_env = False
        user = os.environ.get("WASHER_HTTP_USER")
        password = os.environ.get("WASHER_HTTP_PASSWORD")
        if user and password:
            http.auth = requests.auth.HTTPDigestAuth(user, password)
        response = http.get(device.rstrip("/") + "/text_sensor/Firmware%20Identity",
                            timeout=5, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError(f"Firmware Identity returned HTTP {response.status_code}")
        payload = response.json()
    value = payload.get("value", payload.get("state")) if isinstance(payload, dict) else None
    match = IDENTITY.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ValueError("Firmware Identity is missing or invalid")
    return match.groups()


def report(label, installed, local, detail):
    if installed is None or local is None:
        print(f"{label}  UNVERIFIED ({detail})")
        return 2
    if installed == local:
        print(f"{label}  MATCH ({detail})")
        return 0
    print(f"{label}  DIFFERENT (installed {installed}, PC {local})")
    return 1


def verify(device, image):
    installed_source = installed_app = None
    try:
        version, installed_source, installed_app = read_identity(device)
        print(f"Installed project version  {version}")
        device_error = ""
    except requests.RequestException as error:
        device_error = f"could not read Firmware Identity ({type(error).__name__})"
    except ValueError as error:
        device_error = str(error)

    if device_error:
        print(f"Device  {device_error}")

    source_detail = device_error or ("installed YAML is unstamped" if installed_source == "untracked"
                                     else "saved PC YAML matches the installed source stamp")
    try:
        local_source = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    except OSError as error:
        local_source = None
        source_detail = f"could not read the PC YAML ({type(error).__name__})"
    source_result = report("YAML", installed_source if installed_source != "untracked" else None,
                           local_source, source_detail)

    local_app = None
    app_detail = "no OTA image supplied"
    if image is not None:
        try:
            local_app = ota_sha256(image)
            app_detail = device_error or ("running app digest unavailable" if installed_app == "unavailable"
                                          else "bit-exact app match")
        except OSError as error:
            app_detail = f"could not read the OTA image ({type(error).__name__})"
        except ValueError as error:
            app_detail = str(error)
    app_result = report("Running app", installed_app if installed_app != "unavailable" else None,
                        local_app, app_detail)
    return 1 if 1 in (source_result, app_result) else max(source_result, app_result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", help="Create a stamped copy for the ESPHome Dashboard")
    check = commands.add_parser("verify", help="Compare the saved YAML and an OTA image with the running firmware")
    check.add_argument("--device", default="http://washing-machine.local/", help="ESPHome web server base URL")
    check.add_argument("--image", type=Path, help="Unsigned ESP32 OTA application .bin from the build")
    args = parser.parse_args()
    if args.command == "verify":
        return verify(args.device, args.image)
    try:
        prepare()
    except (OSError, ValueError) as error:
        print(f"Prepare failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
