"""Consume the packaged ruleset without access to the original source checkout."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel


class EspIdfArchiveTest(unittest.TestCase):
    def test_archive_is_complete_and_a_separate_consumer_can_load_it(self):
        from python.runfiles import runfiles

        resolver = runfiles.Create()
        archive = Path(
            resolver.Rlocation("rules_esp_idf/tests/distribution/rules_esp_idf.tar.gz")
        )
        with tarfile.open(archive) as stream:
            names = {member.name for member in stream.getmembers() if member.isfile()}
        for name in [
            "MODULE.bazel",
            "README.md",
            "LICENSE",
            "AGENTS.md",
            ".gitattributes",
            "esp_idf/private/__init__.py",
            ".github/workflows/ci.yaml",
            "docs/adr/README.md",
            "docs/adr/0021-documentation-information-architecture.md",
            "docs/documentation.md",
            "docs/reference/build/security.md",
            "docs/reference/cache/actions.md",
            "docs/testing/security.md",
            "tests/documentation/docs_test.py",
            "esp_idf/private/testing/unity.bzl",
            "esp_idf/private/testing/unity_main.c",
            "esp_idf/private/testing/unity_registry.c",
            "esp_idf/private/testing/unity_output.c",
            "esp_idf/private/testing/unity_host.h",
            "esp_idf/private/testing/unity_config.h",
            "esp_idf/private/testing/sdkconfig.h",
            "tests/host_testing/BUILD.bazel",
            "tests/host_testing/freertos/fakes.c",
            "tests/distribution/host_archive_test.py",
            "tests/integration/host_testing_test.py",
            "tests/support/host_testing_cache.py",
            "tests/fixtures/host_testing/MODULE.bazel.tpl",
            "docs/reference/build/host-tests.md",
            "docs/testing/host-unit-tests.md",
            "tests/documentation/entry_points.json",
            "tests/documentation/mermaid_parser.mjs",
            "docs/adr/0016-canonical-build-projections.md",
            "docs/adr/0017-traceable-constants.md",
            "docs/reference/esp-idf-build.md",
            "docs/reference/esp-idf-cache-audit.md",
            "tests/fixtures/image/MODULE.bazel.tpl",
            "tests/fixtures/image/.bazelversion",
            "tests/fixtures/ram/MODULE.bazel.tpl",
            "tests/fixtures/ram/imported/CMakeLists.txt",
            "docs/reference/repository-structure.md",
            "esp_idf/repositories.bzl",
            "esp_idf/defs.bzl",
            "esp_idf/esp_idf_embed.bzl",
            "esp_idf/esp_idf_dependency_group.bzl",
            "esp_idf/kconfig.bzl",
            "esp_idf/private/rules/kconfig_conditions.bzl",
            "esp_idf/private/runtime/kconfig_conditions.py",
            "esp_idf/private/repositories/python_binding.bzl",
            "esp_idf/private/repositories/python_bindings.bzl",
            "esp_idf/private/repositories/python_resolution.bzl",
            "tests/support/python_pipeline.bzl",
            "esp_idf/private/repositories/python_runtime_entry.bzl",
            "esp_idf/private/repositories/python_inputs.bzl",
            "esp_idf/private/repositories/python_wheels.bzl",
            "esp_idf/private/repositories/python_source.bzl",
            "esp_idf/private/repositories/python_install.py",
            "esp_idf/private/common/serialization.py",
            "esp_idf/private/common/paths.py",
            "esp_idf/private/common/quoting.py",
            "esp_idf/private/importer/producers.py",
            "esp_idf/private/runtime/producers.py",
            "esp_idf/private/runtime/source_index.py",
            "esp_idf/private/runtime/compiler.py",
            "esp_idf/private/runtime/compiler_entry.py",
            "esp_idf/private/runtime/linking.py",
            "esp_idf/private/rules/linking.bzl",
            "esp_idf/private/rules/imports.bzl",
            "esp_idf/private/rules/generators.bzl",
            "esp_idf/private/rules/embedded.bzl",
            "esp_idf/private/importer/templates/asm/embedded.S.j2",
            "esp_idf/private/repositories/sdk.bzl",
            "esp_idf/private/repositories/sdk_metadata.bzl",
            "esp_idf/private/commands/BUILD.bazel",
            "esp_idf/private/commands/flash.bzl",
            "esp_idf/private/commands/common.bzl",
            "esp_idf/private/commands/settings.bzl",
            "tools/BUILD.bazel",
            "esp_idf/private/importer/model.py",
            "esp_idf/private/importer/component_manifest.py",
            "esp_idf/private/importer/component_discovery.py",
            "esp_idf/private/importer/component_repository.py",
            "esp_idf/private/rules/execution_policy.bzl",
            "tests/repositories/network_policy_test.py",
            "tests/support/network.py",
        ]:
            self.assertIn("rules_esp_idf/" + name, names)
        self.assertNotIn(
            "rules_esp_idf/esp_idf/private/importer/templates/asm/certificates.S.j2",
            names,
        )
        self.assertFalse(
            any(
                "__pycache__" in name or name.endswith((".pyc", "MODULE.bazel.lock"))
                for name in names
            )
        )
        projects = [
            "security/signed_artifacts",
            "security/tee/tee_basic",
            "security/tee/tee_secure_ota",
            "storage/filesystem_images",
            "get-started/hello_world",
            "storage/nvs/nvs_rw_value",
            "cxx/exceptions",
            "wifi/getting_started/station",
            "protocols/http_server/file_serving",
            "system/ota/native_ota_example",
            "system/unit_test",
            "build_system/cmake/multi_config",
            "build_system/cmake/plugins",
            "build_system/cmakev2/features/conditional_component",
        ]
        for project in projects:
            for filename in [
                "MODULE.bazel",
                "BUILD.bazel",
                "README.md",
                ".bazelrc",
                ".bazelversion",
            ]:
                self.assertIn(
                    "rules_esp_idf/examples/esp-idf/" + project + "/" + filename, names
                )
        self.assertFalse(
            any(
                name.startswith("rules_esp_idf/examples/esp-idf/")
                and name.endswith((".c", ".cpp", ".h", ".pem", ".ico"))
                for name in names
            )
        )
        self.assertIn(
            "rules_esp_idf/examples/esp-idf/protocols/http_server/file_serving/sdkconfig.bazel.defaults",
            names,
        )

        integrity = (
            "sha256-"
            + base64.b64encode(hashlib.sha256(archive.read_bytes()).digest()).decode()
        )
        with tempfile.TemporaryDirectory(
            prefix="esp-idf-archive-", dir=os.environ.get("TEST_TMPDIR")
        ) as temporary:
            root = Path(temporary)
            (root / "MODULE.bazel").write_text(
                'module(name="archive_consumer")\nbazel_dep(name="rules_esp_idf", version="0.0.0")\narchive_override(module_name="rules_esp_idf", urls=['
                + json.dumps(archive.as_uri())
                + "], integrity="
                + json.dumps(integrity)
                + ', strip_prefix="rules_esp_idf")\n'
            )
            component = root / "component.tar.gz"
            files = {
                "idf_component.yml": 'version: "1.0.0"\n',
                "source.c": "void component(void) {}\n",
                "include/component.h": "#pragma once\n",
                "include/types.hxx": "#pragma once\n",
                "Kconfig": 'menu "component"\nendmenu\n',
                "nested/BUILD.bazel": "exports_files([])\n",
                ".git": "gitdir: metadata\n",
                "nested/sdkconfig.rename": "CONFIG_OLD CONFIG_NEW\n",
                "linker/component.ld.in": "SECTIONS {}\n",
                "linker/component.lf": "# linker fragment\n",
                "MODULE.bazel": "# Excluded module metadata\n",
                "REPO.bazel": "# Excluded repository metadata\n",
            }
            with tarfile.open(component, "w:gz") as stream:
                for name, contents in files.items():
                    payload = contents.encode()
                    member = tarfile.TarInfo(name)
                    member.size = len(payload)
                    stream.addfile(member, io.BytesIO(payload))
            with (root / "MODULE.bazel").open("a") as stream:
                stream.write(
                    'http_archive = use_repo_rule("@bazel_tools//tools/build_defs/repo:http.bzl", "http_archive")\n'
                )
                stream.write(
                    'http_archive(name="raw_component", urls=['
                    + json.dumps(component.as_uri())
                    + "], sha256="
                    + json.dumps(hashlib.sha256(component.read_bytes()).hexdigest())
                    + ", build_file_content="
                    + json.dumps('exports_files(["idf_component.yml"])\n')
                    + ")\n"
                )
                stream.write(
                    'source_view = use_repo_rule("@rules_esp_idf//esp_idf:repositories.bzl", "esp_idf_source_repository")\nsource_view(name="component", root="@raw_component//:idf_component.yml")\n'
                )
            (root / "BUILD.bazel").write_text(
                """load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_project")
esp_idf_component(name="application", srcs=["main.c"])
esp_idf_project(name="project", project_name="archive_consumer", project_version="1", deps=[":application"])
"""
            )
            (root / "main.c").write_text("void app_main(void) {}\n")
            result = subprocess.run(
                [
                    esp_idf_bazel(),
                    "--batch",
                    "--output_base=" + str(root / "output"),
                    "query",
                    "deps(//:project)",
                    "--lockfile_mode=off",
                ],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            command = [
                esp_idf_bazel(),
                "--batch",
                "--output_base=" + str(root / "output"),
            ]
            targets = [
                "@component//:" + name
                for name in files
                if name
                not in (
                    "BUILD.bazel",
                    "nested/BUILD.bazel",
                    ".git",
                    "MODULE.bazel",
                    "REPO.bazel",
                )
            ]
            result = subprocess.run(
                command + ["build", *targets, "--lockfile_mode=off"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            external = root / "output/external"
            generated = next(path for path in external.glob("*+component/BUILD.bazel"))
            exposure = generated.read_text()
            self.assertNotIn("glob(", exposure)
            self.assertIn('filegroup(name="sources"', exposure)
            self.assertIn("nested/sdkconfig.rename", exposure)
            original = next(
                path for path in external.glob("*+raw_component/nested/BUILD.bazel")
            )
            self.assertEqual(original.read_text(), "exports_files([])\n")


if __name__ == "__main__":
    unittest.main()
