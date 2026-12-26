"""Verify release selection and local repositories using Bazel query only.

Run directly with Python; no Bazel build/test/run actions are executed.
"""

from tests.support.paths import esp_idf_module_root
from tests.support.paths import esp_idf_bazel

import base64
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_MODULE = esp_idf_module_root()


class EspIdfReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="esp-idf-releases-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / "output"
        (self.root / "BUILD.bazel").write_text('exports_files(["constraints.txt"])\n')
        (self.root / "constraints.txt").write_text("click>=7,<9\n")
        self.preamble = (
            'module(name="release_consumer")\n'
            'bazel_dep(name="rules_esp_idf", version="0.0.0")\n'
            f'local_path_override(module_name="rules_esp_idf", path={json.dumps(str(ESP_IDF_MODULE))})\n'
            'sources = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")\n'
        )

    def query(
        self,
        declarations,
        target="@esp_idf//:sdk",
        error=None,
        downloads=False,
    ):
        (self.root / "MODULE.bazel").write_text(self.preamble + declarations)
        cache = os.environ.get("RULES_ESP_IDF_TEST_REPOSITORY_CACHE")
        result = subprocess.run(
            [
                esp_idf_bazel(),
                "--batch",
                "--output_base=" + str(self.output),
                "query",
                target,
                "--lockfile_mode=off",
            ]
            + ([] if downloads else ["--repository_disable_download"])
            + (["--repository_cache=" + cache] if cache else []),
            cwd=self.root,
            env=dict(os.environ),
            capture_output=True,
            text=True,
            timeout=240,
        )
        if error:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def descriptor(self, name="esp_idf"):
        return json.loads(
            (
                self.output
                / "external"
                / ("rules_esp_idf++esp_idf+" + name)
                / "_metadata/sdk.json"
            ).read_text()
        )

    def fixture(self):
        sdk = self.root / "sdk"
        for directory in ["tools/cmake", "tools/requirements", "components"]:
            (sdk / directory).mkdir(parents=True, exist_ok=True)
        (sdk / "BUILD.bazel").write_text('exports_files(["Kconfig"])\n')
        (sdk / "REPO.bazel").write_text("")
        (sdk / "Kconfig").write_text("# Local SDK anchor\n")
        (sdk / "tools/cmake/version.cmake").write_text(
            "set(IDF_VERSION_MAJOR 6)\nset(IDF_VERSION_MINOR 2)\nset(IDF_VERSION_PATCH 0)\n"
        )
        (sdk / "tools/cmake/project.cmake").write_text("# Fixture\n")
        (sdk / "tools/tools.json").write_text('{"version": 3, "tools": []}\n')
        (sdk / "tools/requirements/requirements.core.txt").write_text("click\n")
        return sdk

    def python_selection(self):
        path = next((self.output / "external").glob("*+esp_idf+esp_idf_runtime_selection/selection.json"))
        return json.loads(path.read_text())

    def test_python_selection_follows_local_sdk_metadata_and_explicit_overrides(self):
        sdk = self.fixture()
        declarations = (
            'sources.sdk(name="esp_idf",source="//:sdk/Kconfig",constraints="//:constraints.txt",execution_hosts=[])\n'
            'use_repo(sources,"esp_idf_runtime_selection")\n'
        )
        target = "@esp_idf_runtime_selection//:selection.json"
        self.query(declarations, target, error="No Python version configured for SDK series 6.2")
        self.query(declarations.replace('execution_hosts=[]', 'execution_hosts=[],python_version="3.12"'), target)
        self.assertEqual(self.python_selection()["python_version"], "3.12")
        (sdk / "tools/cmake/version.cmake").write_text(
            "set(IDF_VERSION_MAJOR 6)\nset(IDF_VERSION_MINOR 1)\nset(IDF_VERSION_PATCH 0)\n"
        )
        self.query(declarations, target)
        self.assertEqual(self.python_selection()["python_version"], "3.12")
        (sdk / "tools/cmake/version.cmake").write_text(
            "set(IDF_VERSION_MAJOR 5)\nset(IDF_VERSION_MINOR 1)\nset(IDF_VERSION_PATCH 0)\n"
        )
        self.query(declarations, target)
        self.assertEqual(self.python_selection()["python_version"], "3.10")
        selected = self.python_selection()
        (sdk / "components/unused.c").write_text("/* unrelated source edit */\n")
        self.query(declarations, target)
        self.assertEqual(self.python_selection(), selected)
        (sdk / "tools/cmake/version.cmake").write_text(
            "set(IDF_VERSION_MAJOR 6)\nset(IDF_VERSION_MINOR 1)\nset(IDF_VERSION_PATCH 0)\n"
        )
        self.query(declarations, target)
        self.assertEqual(self.python_selection()["python_version"], "3.12")
        explicit = declarations.replace('execution_hosts=[]', 'execution_hosts=[],python_version="3.12"')
        self.query(explicit, target)
        self.assertEqual(self.python_selection()["python_version"], "3.12")

        # This file is a label-only fixture. Querying selection must not execute it.
        (self.root / "host.py").write_text("raise RuntimeError('selection executed Python')\n")
        (self.root / "BUILD.bazel").write_text('exports_files(["constraints.txt","host.py"])\n')
        direct = declarations.replace('execution_hosts=[]', 'execution_hosts=[],python_version="3.14",python_interpreter="//:host.py"')
        self.query(direct, target)
        self.assertEqual(self.python_selection()["python_version"], "3.14")

    def test_python_configuration_errors_before_runtime_access(self):
        self.fixture()
        self.query(
            'sources.sdk(name="esp_idf",source="//:sdk/Kconfig",constraints="//:constraints.txt",execution_hosts=[],python_version="3.13")\nuse_repo(sources,"esp_idf")\n',
            error="no statically provisioned host interpreter binding: 3.13",
        )
        self.query(
            'sources.sdk(name="esp_idf",source="//:sdk/Kconfig",constraints="//:constraints.txt",execution_hosts=[],python_interpreter="//:constraints.txt")\nuse_repo(sources,"esp_idf")\n',
            error="SDK Python interpreter requires python_version",
        )

    def test_selection_and_catalog(self):
        self.query(
            'tests = use_repo_rule("@rules_esp_idf//tests/support:releases_test.bzl", "esp_idf_release_tests")\n'
            'tests(name="release_cases")\n',
            "@release_cases//:catalog.json",
        )
        catalog = json.loads(
            next(
                (self.output / "external").glob("*release_cases/catalog.json")
            ).read_text()
        )
        self.assertGreaterEqual(len(catalog), 10)
        for version, entry in catalog.items():
            with self.subTest(version=version):
                self.assertEqual(
                    entry["constraints_url"],
                    "https://dl.espressif.com/dl/esp-idf/espidf.constraints.v"
                    + ".".join(version[1:].split("-")[0].split(".")[:2])
                    + ".txt",
                )
                self.assertEqual(
                    len(
                        base64.b64decode(entry["integrity"].removeprefix("sha256-"))
                    ),
                    32,
                )
                self.assertIn(
                    "/" + version + "/esp-idf-" + version + ".zip", entry["url"]
                )

    def test_catalog_constraints_download_without_sdk(self):
        # Exercise moving-constraints wiring with controlled local bytes.
        # Upstream series URLs are mutable and are not a deterministic unit fixture.
        rules = self.root / "rules"
        shutil.copytree(
            ESP_IDF_MODULE,
            rules,
            ignore=shutil.ignore_patterns(
                "__pycache__", "MODULE.bazel.lock", "bazel-*"
            ),
        )
        fixture = self.root / "constraints.snapshot.txt"
        fixture.write_text("click>=7,<9\n")
        integrity = (
            "sha256-"
            + base64.b64encode(hashlib.sha256(fixture.read_bytes()).digest()).decode()
        )
        catalog = rules / "esp_idf/private/repositories/release_catalog.bzl"
        # The catalog derives series URLs rather than storing literal endpoints.
        # Require the fixture substitution to happen; never fetch live upstream
        # constraints while claiming to check the controlled local snapshot.
        expression = '"https://dl.espressif.com/dl/esp-idf/espidf.constraints.v" + series + ".txt"'
        content = catalog.read_text()
        self.assertEqual(content.count(expression), 1)
        catalog.write_text(content.replace(expression, json.dumps(fixture.as_uri())))
        self.preamble = self.preamble.replace(str(ESP_IDF_MODULE), str(rules))
        self.query(
            'sources.sdk(name="idf60", version="6.0.2")\nuse_repo(sources, "idf60_constraints")\n',
            "@idf60_constraints//file:constraints.txt",
            downloads=True,
        )
        constraints = (
            self.output
            / "external/rules_esp_idf++esp_idf+idf60_constraints/file/constraints.txt"
        )
        self.assertEqual(
            "sha256-"
            + base64.b64encode(
                hashlib.sha256(constraints.read_bytes()).digest()
            ).decode(),
            integrity,
        )
        self.assertFalse(
            (self.output / "external/rules_esp_idf++esp_idf+idf60").exists()
        )

    def test_local_external_default_and_changes(self):
        sdk = self.fixture()
        (sdk / "components/textual.c").write_text("/* arbitrary exported suffix */\n")
        module = (
            'local = use_repo_rule("@bazel_tools//tools/build_defs/repo:local.bzl", "local_repository")\n'
            f'local(name="checkout", path={json.dumps(str(sdk))})\n'
            'sources.sdk(name="esp_idf", source="@checkout//:Kconfig", constraints="//:constraints.txt")\n'
            'use_repo(sources, "esp_idf", "esp_idf_constraints")\n'
        )
        self.query(module)
        release = self.descriptor()
        self.assertEqual(release["origin"], "labels")
        self.assertEqual(release["version"], "v6.2.0-local")
        self.assertEqual(release["series"], "6.2")
        self.assertIn("checkout//:Kconfig", release["sdk_label"])
        self.assertIn("//:constraints.txt", release["constraints_label"])
        generated = self.output / "external/rules_esp_idf++esp_idf+esp_idf_sources"
        exposure = (generated / "BUILD.bazel").read_text()
        self.assertNotIn("glob(", exposure)
        self.assertIn('filegroup(name="sources"', exposure)
        self.assertIn('"components/textual.c"', exposure.replace("'", '"'))
        self.assertTrue((generated / "components").is_symlink())
        self.assertFalse((generated / "tools/cmake").is_symlink())
        self.assertTrue((generated / "tools/cmake/project.cmake").is_symlink())
        self.assertFalse((sdk / "release.json").exists())
        self.assertFalse((sdk / "version.txt").exists())
        self.assertEqual(
            (sdk / "BUILD.bazel").read_text(), 'exports_files(["Kconfig"])\n'
        )
        self.assertFalse(
            (
                self.output / "external/rules_esp_idf++esp_idf_tools+esp_idf_tools"
            ).exists()
        )
        constraints = (
            self.output
            / "external/rules_esp_idf++esp_idf+esp_idf_constraints/file/constraints.txt"
        )
        self.assertEqual(constraints.read_text(), "click>=7,<9\n")
        (sdk / "components/new.inc").write_text("/* new member */\n")
        (self.root / "constraints.txt").write_text("click>=8,<9\n")
        (sdk / "version.txt").write_text("v6.2-rc1\n")
        self.query(module)
        self.assertEqual(self.descriptor()["version"], "v6.2-rc1")
        self.assertIn("components/new.inc", (generated / "BUILD.bazel").read_text())
        self.assertEqual(constraints.read_text(), "click>=8,<9\n")
        (sdk / "version.txt").write_text("v6.1\n")
        self.query(module, error="Local SDK version.txt differs")
        (sdk / "version.txt").unlink()
        (sdk / "tools/cmake/project.cmake").unlink()
        self.query(module, error="SDK is missing file tools/cmake/project.cmake")
        (sdk / "tools/cmake/project.cmake").write_text("# Restored fixture\n")
        (sdk / "tools/cmake/version.cmake").write_text(
            "set(IDF_VERSION_MAJOR 5)\nset(IDF_VERSION_MINOR 2)\nset(IDF_VERSION_PATCH 0)\n"
        )
        self.query(module)
        self.assertEqual(self.descriptor()["series"], "5.2")
        (sdk / "tools/cmake/version.cmake").write_text(
            "set(IDF_VERSION_MAJOR 4)\nset(IDF_VERSION_MINOR 4)\nset(IDF_VERSION_PATCH 0)\n"
        )
        self.query(module, error="Only ESP-IDF major versions 5 and 6")

    def test_component_facade_tracks_direct_declared_manifests(self):
        sdk = self.fixture()
        for relative in ["components/first", "components/second", "components/container/nested"]:
            path = sdk / relative
            path.mkdir(parents=True)
            (path / "CMakeLists.txt").write_text("idf_component_register()\n")
        module = (
            'sources.sdk(name="esp_idf",source="//:sdk/Kconfig",constraints="//:constraints.txt",execution_hosts=[])\n'
            'use_repo(sources,"esp_idf")\n'
        )
        self.query(module, "set(@esp_idf//components:first @esp_idf//components:second)")
        generated = self.output / "external/rules_esp_idf++esp_idf+esp_idf/components/BUILD.bazel"
        self.assertNotIn('name="container"', generated.read_text())
        self.assertNotIn('name="nested"', generated.read_text())
        (sdk / "components/third").mkdir()
        (sdk / "components/third/CMakeLists.txt").write_text("idf_component_register()\n")
        self.query(module, "@esp_idf//components:third")
        self.assertIn('name="first"', generated.read_text())
        self.assertIn('name="second"', generated.read_text())

    def test_workspace_labels_and_parallel_instances(self):
        self.fixture()
        module = (
            'sources.sdk(name="one", source="//sdk:Kconfig", constraints="//:constraints.txt")\n'
            'sources.sdk(name="two", source="//sdk:Kconfig", constraints="//:constraints.txt")\n'
            'use_repo(sources, "one", "two")\n'
        )
        self.query(module, "set(@one//:sdk @two//:sdk)")
        grouped = self.query(module, 'kind("esp_idf_dependency_group", @one//:components)')
        self.assertIn("@one//:components", grouped.stdout)
        self.assertNotEqual(
            self.descriptor("one")["source"], self.descriptor("two")["source"]
        )
        self.query(
            'sources.sdk(name="esp_idf", source="//sdk:Kconfig", constraints="//:sdk")\nuse_repo(sources, "esp_idf")\n',
            error="Constraints label must point to an existing file",
        )

    def test_public_source_alias_uses_the_already_selected_sdk_repository(self):
        sdk = self.fixture()
        example = sdk / "examples/demo/main.c"
        example.parent.mkdir(parents=True)
        example.write_text("/* original fixture source */\n")
        module = (
            'sources.sdk(name="selected", source="//sdk:Kconfig", constraints="//:constraints.txt")\n'
            'use_repo(sources, "selected", example_sources="selected_sources")\n'
        )
        self.query(
            module, "set(@selected//:sdk @example_sources//:examples/demo/main.c)"
        )
        descriptor = json.loads(
            next((self.output / "external").glob("*+selected/_metadata/sdk.json")).read_text()
        )
        source = next((self.output / "external").glob("*+selected_sources"))
        self.assertEqual(descriptor["source"].split("//:")[0], "@@" + source.name)
        self.assertEqual((source / "examples/demo/main.c").resolve(), example.resolve())
        self.assertEqual(
            (source / "examples/demo/main.c").read_bytes(), example.read_bytes()
        )
        self.assertFalse(list((self.output / "external").glob("*+example_sources")))
        self.assertFalse((sdk / "release.json").exists())

    def test_reject_invalid_declarations_before_fetch(self):
        cases = [
            ("", "Explicit SDK version"),
            ('version="6.99"', "available:"),
            ('source="//missing:Kconfig"', "supplied together"),
            ('constraints="//missing:constraints.txt"', "supplied together"),
            (
                'version="6.0.2", source="//missing:Kconfig", constraints="//missing:constraints.txt"',
                "mutually exclusive",
            ),
            (
                'source="//missing:wrong", constraints="//missing:constraints.txt"',
                "SDK label must point to Kconfig",
            ),
        ]
        for arguments, error in cases:
            with self.subTest(arguments=arguments):
                self.query(
                    'sources.sdk(name="esp_idf", '
                    + arguments
                    + ')\nuse_repo(sources, "esp_idf")\n',
                    error=error,
                )
        self.assertFalse(
            (self.output / "external/rules_esp_idf++esp_idf+esp_idf").exists()
        )

    def test_sdk_has_no_image_or_runtime_override_attributes(self):
        for attributes in [
            'chip="esp32c5"',
            'build_system="v2"',
            'host="local"',
            'runtime="//:runtime.json"',
            'release="//:release.json"',
        ]:
            with self.subTest(attributes=attributes):
                self.query(
                    'sources.sdk(name="probe", version="6.1-beta1", '
                    + attributes
                    + ')\nuse_repo(sources,"probe")\n',
                    "@probe//:sdk",
                    error=attributes.split("=")[0],
                )

    def test_reject_duplicates_and_collisions(self):
        for declarations, error in [
            (
                'sources.sdk(name="same",version="6.1-beta1")\nsources.sdk(name="same",version="6.1-beta1")\n',
                "Duplicate ESP-IDF SDK",
            ),
            (
                'sources.sdk(name="same",version="6.1-beta1")\nsources.sdk(name="same_constraints",version="6.1-beta1")\n',
                "conflicting ESP-IDF SDK",
            ),
        ]:
            with self.subTest(error=error):
                self.query(
                    declarations + 'use_repo(sources, "same")\n',
                    "@same//:sdk",
                    error=error,
                )


if __name__ == "__main__":
    unittest.main()
