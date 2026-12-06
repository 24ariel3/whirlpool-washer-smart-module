import contextlib
import hashlib
import io
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import firmware_identity


def ota_image(extra_byte=0):
    header = bytes([0xE9, 1]) + bytes(21) + b"\x01"
    segment = b"\x32\x54\xcd\xab" + bytes([extra_byte]) + bytes(251)
    checksum = 0xEF
    for byte in segment:
        checksum ^= byte
    body = header + struct.pack("<II", 0x3F400020, len(segment)) + segment
    body += bytes((15 - len(body)) % 16) + bytes([checksum])
    return body + hashlib.sha256(body).digest()


class FirmwareIdentityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.source = root / "washer-smart-module.yaml"
        self.builds = root / "builds"
        self.original = b'substitutions:\r\n  washer_source_sha256: "untracked"\r\n# local edit\r\n'
        self.source.write_bytes(self.original)
        self.image = root / "washing-machine.ota.bin"
        self.image.write_bytes(ota_image())
        self.source_sha = hashlib.sha256(self.original).hexdigest()
        self.app_sha = ota_image()[-32:].hex()
        for key, path in (("SOURCE", self.source), ("BUILD_ROOT", self.builds)):
            self.enterContext(patch.object(firmware_identity, key, path))
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_prepare_hashes_exact_bytes_and_preserves_working_yaml(self):
        firmware_identity.prepare()
        build, = self.builds.iterdir()
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertEqual((build / self.source.name).read_bytes(), self.original)
        self.assertEqual((build / "washing-machine.yaml").read_bytes(),
                         self.original.replace(b"untracked", self.source_sha.encode("ascii")))

    def test_already_stamped_or_ambiguous_yaml_is_rejected(self):
        for contents in (self.original.replace(b"untracked", b"stamped"), self.original * 2):
            with self.subTest(contents=contents):
                self.source.write_bytes(contents)
                with self.assertRaises(ValueError):
                    firmware_identity.prepare()
        self.assertFalse(self.builds.exists())

    def test_image_integrity_and_boundaries(self):
        self.assertEqual(firmware_identity.ota_sha256(self.image), self.app_sha)
        valid = self.image.read_bytes()
        damaged = valid[:40] + b"\x01" + valid[41:]
        for image in (damaged, valid[:-1], valid + b"\x00", b"\xff" * 4096 + valid):
            with self.subTest(length=len(image)):
                self.image.write_bytes(image)
                with self.assertRaises(ValueError):
                    firmware_identity.ota_sha256(self.image)

    def test_read_device_identity(self):
        with patch.object(firmware_identity.requests, "Session") as session:
            http = session.return_value.__enter__.return_value
            response = http.get.return_value
            response.status_code = 200
            response.json.return_value = {"value":
                f"version=0.1.0 source_sha256={self.source_sha} app_sha256={self.app_sha}"}
            self.assertEqual(firmware_identity.read_identity("http://device/"),
                             ("0.1.0", self.source_sha, self.app_sha))
            http.get.assert_called_once_with("http://device/text_sensor/Firmware%20Identity",
                                             timeout=5, allow_redirects=False)
            response.status_code = 404
            with self.assertRaisesRegex(ValueError, "HTTP 404"):
                firmware_identity.read_identity("http://device/")

    def test_verdicts_are_independent(self):
        with patch.object(firmware_identity, "read_identity", return_value=("0.1.0", self.source_sha, self.app_sha)):
            self.assertEqual(firmware_identity.verify("http://device/", self.image), 0)
            self.source.write_bytes(self.original + b"# new local edit\r\n")
            self.assertEqual(firmware_identity.verify("http://device/", self.image), 1)
            self.assertIn("YAML  DIFFERENT", self.output.getvalue())
            self.assertIn("Running app  MATCH (bit-exact app match)", self.output.getvalue())
            self.image.write_bytes(ota_image(extra_byte=1))
            self.assertEqual(firmware_identity.verify("http://device/", self.image), 1)
            self.assertIn("Running app  DIFFERENT", self.output.getvalue())

    def test_unavailable_identity_and_missing_artifact(self):
        with patch.object(firmware_identity, "read_identity", side_effect=ValueError("HTTP 404")):
            self.assertEqual(firmware_identity.verify("http://device/", self.image), 2)
        with patch.object(firmware_identity, "read_identity", return_value=("0.1.0", self.source_sha, self.app_sha)):
            self.assertEqual(firmware_identity.verify("http://device/", None), 2)
        self.assertIn("YAML  UNVERIFIED", self.output.getvalue())
        self.assertIn("Running app  UNVERIFIED (no OTA image supplied)", self.output.getvalue())


if __name__ == "__main__":
    unittest.main()
