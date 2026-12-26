"""One-time V1 publication intent, SDK virtual preflight and no-write failures."""

import json
import contextlib
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from esp_idf.private.common.serialization import esp_idf_file_digest
from esp_idf.private.runtime.flash_command import esp_idf_flash_command
from esp_idf.private.runtime.provision_command import esp_idf_run_provision_command
from esp_idf.private.runtime.provision_policy import esp_idf_check_v1_device_state


class EspIdfProvisionTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="esp-idf-v1-provision-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "boot.bin").write_bytes(b"checked bootstrap fixture")
        self.manifest = dict(extra_esptool_args=dict(chip="esp32", before="default-reset", after="hard-reset", stub=True),
                             flash_files={"0x1000": "boot.bin"}, write_flash_args=[],
                             security_provisioning=dict(schema=1, secure_boot="v1", workflow="bootstrap", sdk_identity="fixture", release="fixture", python_metadata="fixture",
                                                        sha256={"0x1000": esp_idf_file_digest(self.root / "boot.bin")}))
        self.write_manifest()
        self.resolver = SimpleNamespace(Rlocation=lambda key: str(self.root / key))

    def write_manifest(self):
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))

    def test_explicit_confirmation_is_required_before_any_runtime_or_device_access(self):
        with patch("esptool.main") as flash, self.assertRaises(SystemExit):
            esp_idf_run_provision_command([], self.resolver)
        flash.assert_not_called()

    def test_bootstrap_confirmation_precedes_sdk_binding_and_runtime_checks(self):
        (self.root / "flasher_args.json").write_text(json.dumps(self.manifest))
        with patch("esp_idf.private.runtime.runtime.esp_idf_check_runtime") as check, patch("esptool.main") as flash:
            with self.assertRaises(SystemExit):
                esp_idf_run_provision_command(["--package-dir=" + str(self.root), "--port=fixture"], self.resolver)
        check.assert_not_called()
        flash.assert_not_called()

    def test_runtime_package_and_port_changes_preserve_sdk_binding(self):
        (self.root / "flasher_args.json").write_text(json.dumps(self.manifest))
        binding = dict(schema=1, sdk_identity="fixture", release="fixture", python_metadata="fixture", lock_runfile="fixture-lock", python_version="3.12")
        (self.root / "binding.json").write_text(json.dumps(binding))
        with patch.dict("os.environ", {"RULES_ESP_IDF_PROVISION_BINDING": "binding.json", "BUILD_WORKSPACE_DIRECTORY": str(self.root.parent)}), patch("esp_idf.private.runtime.runtime.esp_idf_check_runtime") as check, patch("esp_idf.private.runtime.flash_command.esp_idf_flash_command") as flash:
            for port, directory in (("fixture-a", str(self.root)), ("fixture-b", self.root.name)):
                esp_idf_run_provision_command(["--package-dir=" + directory, "--port=" + port, "--confirm-one-time-provisioning"], self.resolver)
                self.assertEqual(flash.call_args.args[1], port)
                self.assertTrue(flash.call_args.kwargs["provision"])
            self.assertEqual(check.call_count, 2)
            self.manifest["security_provisioning"]["workflow"] = "update"
            (self.root / "flasher_args.json").write_text(json.dumps(self.manifest))
            esp_idf_run_provision_command(["--package-dir=" + str(self.root), "--port=fixture-update"], self.resolver)
            self.assertFalse(flash.call_args.kwargs["provision"])
            binding["sdk_identity"] = "foreign"
            (self.root / "binding.json").write_text(json.dumps(binding))
            with self.assertRaisesRegex(ValueError, "binding differ"):
                esp_idf_run_provision_command(["--package-dir=" + str(self.root), "--port=fixture", "--confirm-one-time-provisioning"], self.resolver)
            self.assertEqual(flash.call_count, 3)

    def test_ordinary_flash_rejects_bootstrap_and_tampering_precedes_device_access(self):
        with patch("esptool.main") as flash, patch("esp_idf.private.runtime.provision_policy.esp_idf_preflight_v1_device") as preflight:
            with self.assertRaisesRegex(ValueError, "dedicated provision-v1"):
                esp_idf_flash_command("manifest.json", "fixture-port", self.resolver)
            (self.root / "boot.bin").write_bytes(b"modified fixture")
            with self.assertRaisesRegex(ValueError, "differs from its checked package"):
                esp_idf_flash_command("manifest.json", "fixture-port", self.resolver, provision=True)
        flash.assert_not_called()
        preflight.assert_not_called()

    def test_successful_preflight_precedes_the_sdk_flash_call(self):
        calls = []
        loader = object()
        @contextlib.contextmanager
        def preflight(*args):
            calls.append(("preflight", args))
            yield loader
        with patch("esptool.main", side_effect=lambda command, **kwargs: calls.append(("flash", command, kwargs))), patch(
                "esp_idf.private.runtime.provision_policy.esp_idf_preflight_v1_device", side_effect=preflight):
            esp_idf_flash_command("manifest.json", "fixture-port", self.resolver, provision=True)
        self.assertEqual([item[0] for item in calls], ["preflight", "flash"])
        self.assertNotIn("--force", calls[1][1])
        self.assertIs(calls[1][2]["esp"], loader)

    def test_failed_preflight_never_writes(self):
        with patch("esptool.main") as flash, patch("esp_idf.private.runtime.provision_policy.esp_idf_preflight_v1_device", side_effect=ValueError("incompatible device state")):
            with self.assertRaisesRegex(ValueError, "incompatible device state"):
                esp_idf_flash_command("manifest.json", "fixture-port", self.resolver, provision=True)
        flash.assert_not_called()

    def test_sdk_virtual_preflight_rejects_used_or_protected_security_fields(self):
        from espefuse import init_commands
        with init_commands(chip="esp32", virt=True) as commands:
            for field, method, value in (("ABS_DONE_1", "get_raw", 1), ("ABS_DONE_0", "get_raw", 1),
                                         ("FLASH_CRYPT_CNT", "get_raw", 1), ("ABS_DONE_0", "is_writeable", False),
                                         ("BLOCK2", "is_readable", False), ("BLOCK2", "is_writeable", False),
                                         ("BLOCK2", "get_raw", b"used"), ("BLOCK1", "get_raw", b"used")):
                with self.subTest(field=field, method=method), patch.object(commands.efuses[field], method, return_value=value):
                    with self.assertRaises(ValueError):
                        esp_idf_check_v1_device_state(commands.efuses, bootstrap=True, encrypted=True)

    def test_selected_sdk_virtual_esp32_state_satisfies_fresh_bootstrap_only(self):
        from espefuse import init_commands
        with init_commands(chip="esp32", virt=True) as commands:
            esp_idf_check_v1_device_state(commands.efuses, bootstrap=True)
            with self.assertRaisesRegex(ValueError, "secure-boot state"):
                esp_idf_check_v1_device_state(commands.efuses, bootstrap=False)
            with patch.object(commands.efuses["ABS_DONE_0"], "get_raw", return_value=1):
                esp_idf_check_v1_device_state(commands.efuses, bootstrap=False)


if __name__ == "__main__":
    unittest.main()
