"""SDK offline encryption interoperability and operator input isolation."""

import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from esp_idf.private.runtime.encryption_command import esp_idf_encrypt_package
from esp_idf.private.runtime.flash_command import esp_idf_flash_command
from esp_idf.private.runtime.security import esp_idf_secure


class EspIdfEncryptionTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.key = self.root / "operator.key"
        esp_idf_secure(["generate-flash-encryption-key", "--keylen", "256", str(self.key)])
        (self.root / "app.bin").write_bytes(b"checked image   " * 4)
        (self.root / "data.bin").write_bytes(b"always plaintext")
        self.data = dict(flash_files={"0x10000": "app.bin", "0x20000": "data.bin"},
                         write_flash_args=[], extra_esptool_args=dict(chip="esp32c5", before="default-reset", after="hard-reset", stub=True),
                         flash_encryption=dict(schema=1, mode="development", scheme="aes-xts", state="plaintext", key_source="efuses", key_bytes=[32], encrypt_offsets=["0x10000"], limits={"0x10000": 4096, "0x20000": 4096}))
        self.data["flash_encryption"]["sha256"] = {offset: hashlib.sha256((self.root / name).read_bytes()).hexdigest() for offset, name in self.data["flash_files"].items()}
        self.manifest = self.root / "flasher_args.json"
        self.save()
        self.resolver = SimpleNamespace(Rlocation=lambda key: str(self.root / key.removeprefix("package/")))

    def save(self):
        self.manifest.write_text(json.dumps(self.data))

    def test_sdk_offline_encryption_is_separate_and_preserves_plain_regions(self):
        output = self.root / "deployment"
        original = (self.root / "app.bin").read_bytes()
        esp_idf_encrypt_package("package/flasher_args.json", self.key, output, self.resolver)
        self.assertNotEqual((output / "app.bin").read_bytes(), original)
        self.assertEqual((self.root / "app.bin").read_bytes(), original)
        self.assertEqual((output / "data.bin").read_bytes(), (self.root / "data.bin").read_bytes())
        restored = self.root / "restored.bin"
        esp_idf_secure(["decrypt-flash-data", "--aes-xts", "--keyfile", str(self.key), "--address", "0x10000", "-o", str(restored), str(output / "app.bin")])
        self.assertEqual(restored.read_bytes(), original)
        manifest = (output / "flasher_args.json").read_text()
        self.assertEqual(json.loads(manifest)["flash_encryption"]["state"], "ciphertext")
        self.assertNotIn(str(self.key), manifest)
        self.assertFalse((output / self.key.name).exists())

    def test_stale_plaintext_is_rejected_before_encryption_or_hardware(self):
        (self.root / "app.bin").write_bytes(b"stale unchecked bytes")
        with self.assertRaisesRegex(ValueError, "checked package"):
            esp_idf_encrypt_package("package/flasher_args.json", self.key, self.root / "deployment", self.resolver)
        with patch("esptool.main") as run, self.assertRaisesRegex(ValueError, "checked package"):
            esp_idf_flash_command("package/flasher_args.json", "test-port", self.resolver, encrypted=True)
        run.assert_not_called()

    def test_failed_encryption_publishes_no_partial_deployment(self):
        self.data["flash_encryption"]["limits"]["0x10000"] = 1
        self.save()
        output = self.root / "deployment"
        with self.assertRaisesRegex(ValueError, "exceeds"):
            esp_idf_encrypt_package("package/flasher_args.json", self.key, output, self.resolver)
        self.assertFalse(output.exists())

    def test_encrypted_download_selects_exact_subset_before_hardware(self):
        with patch("esptool.main") as run:
            esp_idf_flash_command("package/flasher_args.json", "test-port", self.resolver, encrypted=True)
            command = run.call_args.args[0]
            index = command.index("--encrypt-files")
            self.assertEqual(command[index + 1:], ["0x10000", str(self.root / "app.bin")])
            self.assertIn("0x20000", command[:index])
        self.data["flash_encryption"]["mode"] = "release"
        self.save()
        with patch("esptool.main") as run, self.assertRaisesRegex(ValueError, "development"):
            esp_idf_flash_command("package/flasher_args.json", "test-port", self.resolver, encrypted=True)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
