"""Real upstream solver checks for overlays, transitivity and manifest semantics."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from esp_idf.private.importer.managed_components import esp_idf_configure
from esp_idf.private.importer.component_manifest import esp_idf_manifest_conditions
from esp_idf.private.importer.model import (
    esp_idf_compilation_identity,
    esp_idf_context_semantics,
)


class EspIdfManagedComponentsTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="esp-idf-managed-unit-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.sdk = self.root / "sdk"
        (self.sdk / "components/freertos").mkdir(parents=True)
        (self.sdk / "components/freertos/CMakeLists.txt").write_text("")
        self.environment = patch.dict(
            os.environ,
            IDF_TARGET="esp32c5",
            IDF_VERSION="6.1.0",
            IDF_PATH=str(self.sdk),
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def manifest(self, name, content):
        directory = self.root / name
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "idf_component.yml"
        path.write_text(content)
        (directory / "CMakeLists.txt").write_text("idf_component_register()\n")
        return dict(
            name=name, path=str(path), label="@@//:" + name + "/idf_component.yml"
        )

    def test_final_condition_check_detects_version_only_changes(self):
        from idf_component_tools.manager import ManifestManager

        source = self.manifest(
            "conditional",
            """dependencies:
  vendor/payload:
    matches:
      - if: "$CONFIG{FEATURE} == True"
        version: "^1.0"
      - if: "$CONFIG{FEATURE} == False"
        version: "^2.0"
""",
        )
        manifest = ManifestManager(source["path"], "conditional").load()
        first = esp_idf_manifest_conditions(manifest, {"FEATURE": True})
        second = esp_idf_manifest_conditions(manifest, {"FEATURE": False})
        self.assertEqual(first["available"], second["available"])
        self.assertNotEqual(first["versions"], second["versions"])

    def test_preliminary_kconfig_uses_the_sdk_bundled_legacy_generator(self):
        generator = self.sdk / "tools/kconfig_new/confgen.py"
        generator.parent.mkdir(parents=True)
        generator.write_text("import gen_kconfig_doc\n")
        work = self.root / "configuration"

        def configure(arguments, **kwargs):
            self.assertEqual(arguments[1], str(generator))
            self.assertEqual(kwargs["cwd"], self.sdk)
            self.assertEqual(kwargs["env"]["IDF_COMPONENT_MANAGER"], "0")
            self.assertEqual(kwargs["env"]["IDF_COMPONENT_CHECK_NEW_VERSION"], "0")
            self.assertEqual(kwargs["env"]["IDF_SKIP_CHECK_SUBMODULES"], "1")
            (work / "sdkconfig.json").write_text(json.dumps({"FEATURE": True}))
            return type("Result", (), {"returncode": 0})()

        with (
            patch.dict(
                os.environ,
                IDF_COMPONENT_MANAGER="1",
                IDF_COMPONENT_CHECK_NEW_VERSION="1",
                IDF_SKIP_CHECK_SUBMODULES="0",
            ),
            patch(
                "esp_idf.private.importer.build_system.esp_idf_build_system"
            ) as backend,
            patch(
                "esp_idf.private.importer.managed_components.subprocess.run",
                side_effect=configure,
            ),
        ):
            backend.return_value.name = "classic"
            result = esp_idf_configure(
                dict(sdk=str(self.sdk), work=str(work), chip="esp32", version="5.0.0")
            )
        self.assertEqual(result["values"], {"FEATURE": True})

    def test_manifest_metadata_does_not_rename_compile_contexts(self):
        profile = dict(
            config_values={},
            project_directory="@@//app",
            project_name="app",
            project_version="1",
            sdk_components={},
        )
        original = esp_idf_compilation_identity(profile)
        empty = dict(
            profile,
            manifests={
                "@@//app:idf_component.yml": dict(
                    name="app", public=[], private=[], digest="changed"
                )
            },
        )
        self.assertEqual(esp_idf_compilation_identity(empty), original)
        self.assertEqual(
            esp_idf_context_semantics(empty), esp_idf_context_semantics(profile)
        )
        nonempty = dict(
            profile,
            manifests={
                "@@//app:idf_component.yml": dict(
                    name="app", public=[], private=["vendor/library"], digest="changed"
                )
            },
        )
        self.assertNotEqual(esp_idf_compilation_identity(nonempty), original)


if __name__ == "__main__":
    unittest.main()
