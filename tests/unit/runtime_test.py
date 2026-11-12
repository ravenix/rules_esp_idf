"""SDK Python isolation checks without package installation or Bazel actions."""

from importlib import metadata
import sys
import unittest
from unittest.mock import Mock, patch

from esp_idf.private.runtime.runtime import esp_idf_check_requirements, esp_idf_check_snapshot, esp_idf_check_wheel_platforms, esp_idf_esptool_arguments


class EspIdfCheckedEntryTest(unittest.TestCase):
    def test_direct_action_snapshot_preserves_exact_operation_arguments(self):
        from esp_idf.private.runtime import checked_entry
        from types import SimpleNamespace
        dispatch = Mock()
        arguments = ["launcher", "declared lock.txt", "3.10", "esp_idf_build_unit", "recipe", "output"]
        with patch.object(sys, "argv", arguments), patch.object(checked_entry, "Path") as path, patch.object(
            checked_entry, "esp_idf_check_snapshot"
        ) as check, patch.dict(sys.modules, {"esp_idf.private.runtime.entry": SimpleNamespace(esp_idf_main=dispatch)}):
            path.return_value.read_text.return_value = "complete snapshot"
            checked_entry.esp_idf_main()
            path.assert_called_once_with("declared lock.txt")
            check.assert_called_once_with("complete snapshot", "3.10")
            self.assertEqual(sys.argv, ["launcher", "esp_idf_build_unit", "recipe", "output"])
            dispatch.assert_called_once_with()

    def test_runfile_snapshot_and_validation_failure_precede_dispatch(self):
        from esp_idf.private.runtime import checked_entry
        from types import SimpleNamespace
        dispatch = Mock()
        arguments = ["launcher", "--runfile", "canonical/requirements_lock.txt", "3.12", "esp_idf_build_archive", "recipe", "output"]
        with patch.object(sys, "argv", arguments), patch.object(checked_entry, "esp_idf_check_runtime") as check, patch.dict(
            sys.modules, {"esp_idf.private.runtime.entry": SimpleNamespace(esp_idf_main=dispatch)}
        ):
            checked_entry.esp_idf_main()
            check.assert_called_once_with("canonical/requirements_lock.txt", "3.12")
            self.assertEqual(sys.argv, ["launcher", "esp_idf_build_archive", "recipe", "output"])
            dispatch.assert_called_once_with()
            dispatch.reset_mock()
            sys.argv = ["launcher", "--runfile", "canonical/requirements_lock.txt", "3.12", "operation"]
            check.side_effect = ValueError("wrong SDK runtime")
            with self.assertRaisesRegex(ValueError, "wrong SDK runtime"):
                checked_entry.esp_idf_main()
            dispatch.assert_not_called()


class EspIdfRuntimeTest(unittest.TestCase):
    version = f"{sys.version_info.major}.{sys.version_info.minor}"

    def test_exact_versions_extras_hashes_and_markers(self):
        content = '# snapshot\nesptool==5.6.0 \\\n    --hash=sha256:abc\nother[extra]==2.0; python_version >= "3.0"\nskip==1; python_version < "3.0"\n'
        with patch('esp_idf.private.runtime.runtime.metadata.version', side_effect={'esptool': '5.6.0', 'other': '2.0'}.__getitem__) as installed:
            esp_idf_check_requirements(content, self.version)
        self.assertEqual(installed.call_count, 2)

    def test_other_sdk_package_version_is_rejected(self):
        with patch('esp_idf.private.runtime.runtime.metadata.version', return_value='4.0'):
            with self.assertRaisesRegex(ValueError, 'esptool'):
                esp_idf_check_requirements('esptool==5.6.0', self.version)

    def test_missing_package_is_rejected(self):
        with patch('esp_idf.private.runtime.runtime.metadata.version', side_effect=metadata.PackageNotFoundError):
            with self.assertRaises(metadata.PackageNotFoundError):
                esp_idf_check_requirements('esptool==5.6.0', self.version)

    def test_other_interpreter_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'requires 0.0'):
            esp_idf_check_requirements('', '0.0')


class EspIdfSnapshotTest(unittest.TestCase):
    version = f"{sys.version_info.major}.{sys.version_info.minor}"

    def test_parses_and_resolves_once_without_caching_across_calls(self):
        from packaging.requirements import Requirement
        from packaging.tags import Tag
        content = '# snapshot\nfirst==1\nsecond[extra]==2\nskip==0; python_version < "3"\n'
        distributions = {name: Mock(version=version) for name, version in (("first", "1"), ("second", "2"))}
        for distribution in distributions.values():
            distribution.read_text.return_value = "Tag: py3-none-any\n"
        with patch("packaging.requirements.Requirement", wraps=Requirement) as parsed, patch(
            "esp_idf.private.runtime.runtime.metadata.distribution", side_effect=distributions.__getitem__
        ) as resolved:
            esp_idf_check_snapshot(content, self.version, [Tag("py3", "none", "any")])
            self.assertEqual(parsed.call_count, 3)
            self.assertEqual(resolved.call_count, 2)
            distributions["first"].read_text.return_value = "Tag: cp312-cp312-win_amd64\n"
            with self.assertRaisesRegex(ValueError, "incompatible with the execution platform"):
                esp_idf_check_snapshot(content, self.version, [Tag("py3", "none", "any")])
            self.assertEqual(resolved.call_count, 4)

    def test_versions_fail_before_wheel_checks_and_missing_packages_propagate(self):
        first, second = Mock(version="1"), Mock(version="9")
        first.read_text.return_value = None
        with patch("esp_idf.private.runtime.runtime.metadata.distribution", side_effect=[first, second]):
            with self.assertRaisesRegex(ValueError, "differs from snapshot: second"):
                esp_idf_check_snapshot("first==1\nsecond==2", self.version, [])
        first.read_text.assert_not_called()
        with patch("esp_idf.private.runtime.runtime.metadata.distribution", side_effect=metadata.PackageNotFoundError):
            with self.assertRaises(metadata.PackageNotFoundError):
                esp_idf_check_snapshot("missing==1", self.version, [])
        with self.assertRaisesRegex(ValueError, "requires 0.0"):
            esp_idf_check_snapshot("", "0.0", [])
        with patch("esp_idf.private.runtime.runtime.metadata.distribution", return_value=first):
            with self.assertRaisesRegex(ValueError, "Missing wheel platform metadata"):
                esp_idf_check_snapshot("first==1", self.version, [])


class EspIdfEsptoolArgumentsTest(unittest.TestCase):
    def test_version_four_only_rewrites_its_legacy_vocabulary(self):
        arguments = ["--before", "default-reset", "--after", "hard-reset", "write-flash",
                     "--flash-mode", "dio", "--flash-size", "4MB", "--min-rev-full", "0", "/image-with-hyphens.bin"]
        self.assertEqual(esp_idf_esptool_arguments(arguments, "4.12.0"),
                         ["--before", "default_reset", "--after", "hard_reset", "write_flash",
                          "--flash_mode", "dio", "--flash_size", "4MB", "--min-rev-full", "0", "/image-with-hyphens.bin"])
        self.assertEqual(esp_idf_esptool_arguments(arguments, "5.6.0"), arguments)
        self.assertEqual(arguments[1], "default-reset")


class EspIdfWheelPlatformTest(unittest.TestCase):
    def test_cpython_minor_abis_remain_isolated_on_the_same_worker(self):
        from packaging.tags import Tag
        for wheel_abi, worker_abi in (("cp310", "cp312"), ("cp312", "cp310")):
            with self.subTest(wheel=wheel_abi, worker=worker_abi):
                distribution = Mock()
                distribution.read_text.return_value = (
                    f"Tag: {wheel_abi}-{wheel_abi}-manylinux_2_28_x86_64\n"
                )
                with patch("esp_idf.private.runtime.runtime.metadata.distribution", return_value=distribution):
                    esp_idf_check_wheel_platforms(
                        "package==1", [Tag(wheel_abi, wheel_abi, "manylinux_2_28_x86_64")]
                    )
                    with self.assertRaisesRegex(ValueError, "incompatible with the execution platform"):
                        esp_idf_check_wheel_platforms(
                            "package==1", [Tag(worker_abi, worker_abi, "manylinux_2_28_x86_64")]
                        )

    def test_universal_and_worker_wheels_are_accepted(self):
        from packaging.tags import Tag
        supported = [Tag("cp312", "cp312", "manylinux_2_17_aarch64"), Tag("py3", "none", "any")]
        for tag in supported:
            distribution = Mock()
            distribution.read_text.return_value = "Wheel-Version: 1.0\nTag: " + str(tag) + "\n"
            with patch("esp_idf.private.runtime.runtime.metadata.distribution", return_value=distribution):
                esp_idf_check_wheel_platforms("package==1", supported)

    def test_host_native_wheel_cannot_run_on_an_arm_worker(self):
        from packaging.tags import Tag
        distribution = Mock()
        distribution.read_text.return_value = "Tag: cp312-cp312-manylinux_2_17_x86_64\n"
        with patch("esp_idf.private.runtime.runtime.metadata.distribution", return_value=distribution):
            with self.assertRaisesRegex(ValueError, "incompatible with the execution platform"):
                esp_idf_check_wheel_platforms("package==1", [Tag("cp312", "cp312", "manylinux_2_17_aarch64")])

    def test_missing_wheel_metadata_is_rejected(self):
        distribution = Mock()
        distribution.read_text.return_value = None
        with patch("esp_idf.private.runtime.runtime.metadata.distribution", return_value=distribution):
            with self.assertRaisesRegex(ValueError, "Missing wheel platform metadata"):
                esp_idf_check_wheel_platforms("package==1", [])


if __name__ == '__main__':
    unittest.main()
