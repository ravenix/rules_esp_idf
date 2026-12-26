"""Standalone-example source, publication and distribution contracts; no Bazel execution."""

import ast
from pathlib import Path
import unittest
import tempfile

from tests.support.paths import esp_idf_module_root


# Origin: Generic examples/esp-idf fixture paths named below.
# Rationale: Declared coverage selection; examples are not discovered from a consumer.
ESP_IDF_EXAMPLES = (
    "get-started/hello_world",
    "storage/nvs/nvs_rw_value",
    "cxx/exceptions",
    "wifi/getting_started/station",
    "protocols/http_server/file_serving",
    "system/ota/native_ota_example",
    "build_system/cmake/multi_config",
    "build_system/cmakev2/features/conditional_component",
    "build_system/cmake/plugins",
)


def esp_idf_calls(path):
    return [
        item.value
        for item in ast.parse(path.read_text()).body
        if isinstance(item, ast.Expr) and isinstance(item.value, ast.Call)
    ]


def esp_idf_attributes(call):
    return {item.arg: item.value for item in call.keywords}


class EspIdfExampleContractTest(unittest.TestCase):
    def test_multi_target_sdk_probe_honors_explicit_sdk_and_targets(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        import sys
        from tests.integration import sdk_test

        observed = []
        for selected, single, expected in [(['esp32h2', 'esp32p4'], None, ['esp32h2', 'esp32p4']), (None, 'esp32s2', ['esp32s2'])]:
            observed.clear()
            with patch.object(sdk_test.multi_chip_check, 'esp_idf_main', side_effect=lambda: observed.extend(sys.argv)):
                sdk_test.esp_idf_run_probe('chips', Path('/isolated'), SimpleNamespace(version='6.1.1', chips=selected, chip=single))
            self.assertEqual(observed[observed.index('--version') + 1], '6.1.1')
            self.assertEqual(observed[observed.index('--chips') + 1:], expected)

    def test_consumers_select_python_sources_without_initializing_sdk_runtimes(self):
        root = esp_idf_module_root() / "examples"
        for module in root.rglob("MODULE.bazel"):
            with self.subTest(module=module):
                content = module.read_text()
                for internal in ["package_metadata", "pip.parse", "python_version", "runtime.runtime", "python.toolchain"]:
                    self.assertNotIn(internal, content)
                overrides = [
                    {key: ast.literal_eval(value) for key, value in esp_idf_attributes(call).items()}
                    for call in esp_idf_calls(module)
                    if isinstance(call.func, ast.Name) and call.func.id == "archive_override"
                ]
                self.assertEqual(overrides, [])
                self.assertFalse(list(module.parent.glob("*_packages.bzl")))
                self.assertFalse(list(module.parent.glob("*_runtime.bzl")))

    def test_projects_reuse_their_selected_sdk_and_have_explicit_chip_context(self):
        for relative in ESP_IDF_EXAMPLES:
            with self.subTest(project=relative):
                project = esp_idf_module_root() / "examples/esp-idf" / relative
                calls = esp_idf_calls(project / "MODULE.bazel")
                imports = [
                    call
                    for call in calls
                    if isinstance(call.func, ast.Name) and call.func.id == "use_repo"
                ]
                source_imports = [
                    call
                    for call in imports
                    if "esp_idf_example_sources" in esp_idf_attributes(call)
                ]
                self.assertEqual(len(source_imports), 1)
                self.assertEqual(
                    ast.literal_eval(
                        esp_idf_attributes(source_imports[0])["esp_idf_example_sources"]
                    ),
                    "example_sdk_sources",
                )
                self.assertFalse(
                    any(
                        isinstance(call.func, ast.Name)
                        and call.func.id == "http_archive"
                        for call in calls
                    )
                )
                self.assertIn(
                    "build --@rules_esp_idf//:chip=esp32c6",
                    (project / ".bazelrc").read_text(),
                )

    def test_build_targets_have_valid_local_edges_and_complete_owned_release_inputs(
        self,
    ):
        for relative in ESP_IDF_EXAMPLES:
            with self.subTest(project=relative):
                project = esp_idf_module_root() / "examples/esp-idf" / relative
                calls = esp_idf_calls(project / "BUILD.bazel")
                targets = {
                    ast.literal_eval(attrs["name"]): (call, attrs)
                    for call in calls
                    if "name" in (attrs := esp_idf_attributes(call))
                }
                self.assertIn("factory_partition", targets)
                self.assertIn("bootloader_partition", targets)
                self.assertFalse(
                    set(targets)
                    & {
                        "checked",
                        "bootloader_checked",
                        "ota_checked",
                        "ota_data_checked",
                    }
                )
                for name, (call, attrs) in targets.items():
                    tags = ast.literal_eval(attrs["tags"]) if "tags" in attrs else []
                    if call.func.id == "esp_idf_project":
                        self.assertIn("project_version", attrs)
                    if call.func.id == "esp_idf_config":
                        self.assertNotIn("project_version", attrs)
                        if name == "bootloader_configuration":
                            sdk = ast.literal_eval(attrs["sdk"])
                            self.assertEqual(ast.literal_eval(attrs["project"]),
                                             sdk.rsplit(":", 1)[0] + ":bootloader")
                    self.assertNotIn(call.func.id, {"esp_idf_flash", "esp_idf_ota_data"})
                    self.assertNotIn("manual", tags)
                    self.assertFalse(
                        set(attrs)
                        & {
                            "embed_files",
                            "embed_txtfiles",
                            "private_deps",
                            "private_includes",
                            "private_include_roots",
                            "include_roots",
                            "local_include_roots",
                        }
                    )
                    for field in ["deps", "local_deps", "partitions"]:
                        if field not in attrs:
                            continue
                        for edge in ast.literal_eval(attrs[field]):
                            if edge.startswith(":"):
                                self.assertIn(
                                    edge[1:], targets, name + "." + field + ": " + edge
                                )
                release = ast.literal_eval(targets["esp_idf_sources"][1]["srcs"])
                for name, (call, attrs) in targets.items():
                    if call.func.id != "esp_idf_config" or "defaults" not in attrs:
                        continue
                    for label in ast.literal_eval(attrs["defaults"]):
                        if label.startswith("@") or label.removeprefix(":") in targets:
                            continue
                        filename = label.removeprefix("//").removeprefix(":").replace(":", "/")
                        self.assertTrue((project / filename).is_file(), name + ": " + label)
                        self.assertIn(filename, release, name + ": " + label)
                for filename in release:
                    self.assertTrue((project / filename).is_file(), filename)
                    self.assertNotIn(
                        Path(filename).suffix, {".c", ".cpp", ".h", ".pem", ".ico"}
                    )
                for filename in [
                    ".bazelrc",
                    ".bazelversion",
                    "MODULE.bazel",
                    "BUILD.bazel",
                    "README.md",
                ]:
                    self.assertIn(filename, release)

    def test_ota_overlay_only_adds_interactive_input_settings(self):
        project = (
            esp_idf_module_root() / "examples/esp-idf/system/ota/native_ota_example"
        )
        settings = [
            line
            for line in (project / "sdkconfig.bazel.defaults").read_text().splitlines()
            if line.startswith("CONFIG_")
        ]
        self.assertEqual(
            settings,
            [
                "CONFIG_EXAMPLE_WIFI_SSID_PWD_FROM_STDIN=y",
                'CONFIG_EXAMPLE_FIRMWARE_UPG_URL="FROM_STDIN"',
                "CONFIG_PARTITION_TABLE_CUSTOM=y",
                'CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="application_slots/partitions.csv"',
            ],
        )
        self.assertFalse((project / "sdkconfig.defaults").exists())
        http = (
            esp_idf_module_root()
            / "examples/esp-idf/protocols/http_server/file_serving"
        )
        self.assertFalse((http / "sdkconfig.defaults").exists())
        self.assertIn("sdkconfig.ci.spiffs", (http / "BUILD.bazel").read_text())


class EspIdfPreparedConsumerContractTest(unittest.TestCase):
    def assert_build_contract(self, build):
        calls = esp_idf_calls(build)
        targets = {ast.literal_eval(attrs["name"]): (call.func.id, attrs)
                   for call in calls if isinstance(call.func, ast.Name)
                   and "name" in (attrs := esp_idf_attributes(call))}
        forbidden = {"esp_idf_config": {"base", "components", "imports", "project_name", "project_version", "cmake_inputs", "kconfigs", "sdkconfig"},
                     "esp_idf_image": {"deps", "build_configuration"},
                     "esp_idf_partition": {"context", "table", "output_dir"}, "esp_idf_project": {"source"}, "esp_idf_import_project": {"source", "project_name", "project_version"}, "esp_idf_package": {"entries"}}
        for name, (kind, attrs) in targets.items():
            with self.subTest(build=str(build), target=name):
                self.assertFalse(set(attrs) & forbidden.get(kind, set()))
                required = {"esp_idf_config": {"project", "sdk", "build_system"},
                            "esp_idf_image": {"config", "chip"}, "esp_idf_partition": {"partition"},
                            "esp_idf_package": {"partitions"}, "esp_idf_project": {"project_name", "project_version"}}
                self.assertTrue(required.get(kind, set()) <= set(attrs))
                if kind == "esp_idf_config":
                    project = ast.literal_eval(attrs["project"])
                    if project.endswith("//:bootloader"):
                        sdk = ast.literal_eval(attrs["sdk"])
                        self.assertEqual(project, sdk.rsplit(":", 1)[0] + ":bootloader")
                if kind == "esp_idf_partition" and "src" in attrs:
                    self.assertIn("layout", attrs)
                for field in ["project", "config", "layout", "image"]:
                    if field not in attrs:
                        continue
                    value = ast.literal_eval(attrs[field])
                    if value.startswith(":"):
                        self.assertIn(value[1:], targets, name + "." + field)
                for field in ["deps", "local_deps", "imports", "partitions"]:
                    if field not in attrs:
                        continue
                    value = eval(compile(ast.Expression(attrs[field]), "<declared-labels>", "eval"), {"__builtins__": {}})
                    for label in value:
                        if label.startswith(":"):
                            self.assertIn(label[1:], targets, name + "." + field)
        return targets

    def test_prepared_image_and_matrix_consumers_have_complete_current_contracts(self):
        from tests.support.image_fixture import esp_idf_prepare_image
        from tests.support.multi_chip_check import esp_idf_prepare as prepare_chips
        from tests.support.multi_sdk_check import esp_idf_prepare as prepare_sdks
        from tests.support.cache_check import esp_idf_prepare as prepare_cache
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image = root / "image"
            esp_idf_prepare_image(image, manifest_probe=True)
            self.assert_build_contract(image / "app/BUILD.bazel")
            chips = root / "chips"
            prepare_chips(chips, ["esp32c5", "esp32c6"], "6.1")
            targets = self.assert_build_contract(chips / "BUILD.bazel")
            self.assertEqual(sum(kind == "esp_idf_config" for kind, _ in targets.values()), 2)
            for chip in ["esp32c5", "esp32c6"]:
                self.assertEqual(ast.literal_eval(targets[chip + "_app"][1]["config"]), ":app_config")
            sdks = root / "sdks"
            prepare_sdks(sdks)
            self.assert_build_contract(sdks / "BUILD.bazel")
            cache = root / "cache"
            prepare_cache(cache, esp_idf_module_root(), "esp32c5", "6.1")
            self.assert_build_contract(cache / "BUILD.bazel")

    def test_graph_consumers_select_the_explicit_private_rules_snapshot(self):
        from tests.support.paths import esp_idf_materialize_rules
        from tests.support.image_fixture import esp_idf_prepare_image
        from tests.support.multi_chip_check import esp_idf_prepare as prepare_chips
        from tests.support.multi_sdk_check import esp_idf_prepare as prepare_sdks
        from tests.support.cache_check import esp_idf_prepare as prepare_cache
        from tests.support.execution_check import esp_idf_prepare_execution

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rules = esp_idf_materialize_rules(root / "private rules")
            esp_idf_prepare_image(root / "image", rules=rules)
            prepare_chips(root / "chips", ["esp32c5"], "6.1", rules=rules)
            prepare_sdks(root / "sdks", rules=rules)
            prepare_cache(root / "cache", rules, "esp32c5", "6.1")
            esp_idf_prepare_execution(root / "worker", ["esp32c5"], "6.1", "linux-arm64", rules=rules)
            for name in ("image", "chips", "sdks", "cache", "worker"):
                self.assertIn(str(rules), (root / name / "MODULE.bazel").read_text(), name)


if __name__ == "__main__":
    unittest.main()
