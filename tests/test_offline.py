"""Offline checks. No firmware, phone connection or cluster required."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import hashlib
import os
import ssl
import sys
import unittest

import check_firmware
from import_firmware import Partition
from mmi_link.preferences import Store
from mmi_link.someip import pack, unpack, supported, HEADER, GET, SERVICE, message
from mmi_link.identity import service_pair

class OfflineChecks(TestCase):
    def test_archive_match_and_mismatches(self):
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            path = Path(d) / "sample with spaces.7z"
            path.write_bytes(b"small sample")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(check_firmware.check(path, digest, 12), 0)
            self.assertEqual(check_firmware.check(path, digest, 13), 1)
            path.write_bytes(b"other sample")
            self.assertEqual(check_firmware.check(path, digest, 12), 1)
            self.assertEqual(check_firmware.main([str(path.parent / "missing")]), 2)

    def test_readme_checksum(self):
        root = Path(check_firmware.__file__).parent
        for name in ("README.md", "README.en.md"):
            text = (root / name).read_text("utf-8")
            self.assertIn(check_firmware.SHA256, text)
            self.assertIn(check_firmware.NAME, text)
            self.assertIn(f"{check_firmware.SIZE:,}", text)

    def test_partition_offset(self):
        view = Partition(BytesIO(b"header" + b"payload"), 6)
        self.assertEqual(view.tell(), 0)
        self.assertEqual(view.read(3), b"pay")
        self.assertEqual(view.seek(0, 2), 7)
        self.assertEqual(view.seek(0), 0)
        self.assertEqual(view.read(), b"payload")

    def test_separate_settings(self):
        with TemporaryDirectory() as d:
            q7 = Store(d, "53600")
            self.assertTrue(q7.put("parking.soundFront", "high"))
            self.assertFalse(q7.put("phone.number", "any"))
            self.assertFalse(q7.put("local-mmi-favorites", ["invalid"]))
            self.assertEqual(Store(d, "53600").values, {"parking.soundFront": "high"})
            self.assertFalse(Store(d, "58100").values)

    def test_profiles_and_messages(self):
        self.assertTrue(supported("53600", 6))
        self.assertFalse(supported("58100", 6))
        self.assertFalse(supported("58100", True))
        self.assertEqual(HEADER.unpack(message(GET, 1))[:3], (SERVICE, GET, 8))
        row = unpack(pack(7, dict(mode=3, on=True, received=dict(speed=12.5, rpm=980))))
        self.assertEqual((row["seq"], row["mode"], row["speed"], row["rpm"]), (7, 3, 12.5, 980))

    def test_service_certificates(self):
        with TemporaryDirectory() as d:
            server, client = service_pair(Path(d))
            for context in (server, client):
                self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
                self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_3)
            self.assertEqual(list(Path(d).iterdir()), [])

    @unittest.skipUnless(sys.platform == "win32", "Windows LAN adapter")
    def test_pair_replay_and_revoke(self):
        from mmi_link.gateway import Access, wlan
        with patch.dict(os.environ, {"MIB3_LAN": ""}):
            self.assertIsNone(wlan())
        gate = Access()
        token, pin, _ = gate.card()
        epoch, session = gate.verify("local", {"code": pin})
        self.assertIsNone(gate.verify("local", {"code": token}))
        self.assertTrue(gate.valid(epoch))
        self.assertIsNotNone(gate.verify("local", {"session": session}))
        gate.reset()
        self.assertFalse(gate.valid(epoch))
        self.assertIsNone(gate.verify("local", {"session": session}))

if __name__ == "__main__":
    unittest.main()
