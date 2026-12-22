"""Verify tool provisioning reuse with tiny archives and Bazel query only."""

from tests.support.paths import esp_idf_module_root
from tests.support.paths import esp_idf_bazel

import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_MODULE = esp_idf_module_root()

# Origin: tests/repositories/tool_repository_cache_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_FIXTURE = r"""load("@rules_esp_idf//esp_idf/private/repositories:tool_repositories.bzl", "esp_idf_toolset_repository")
# Model the selection extension's transitive loads without using a real SDK.
load("@rules_esp_idf//esp_idf:tools.bzl", "esp_idf_declare_toolset")
def _esp_idf_impl(ctx):
    esp_idf_toolset_repository(name="probe", manifest=Label("//:manifest.json"), resolved=ctx.read(Label("//:tools.json")), chip="esp32c5", host="linux-amd64", compiler="riscv32-esp-elf", triple="riscv32-esp-elf", cpu="riscv32", abi="ilp32")
esp_idf_fixture = module_extension(implementation=_esp_idf_impl)
"""


# Origin: tests/repositories/tool_repository_cache_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_SHARED_INPUTS = r"""def _esp_idf_impl(ctx):
    prefix = "@@" + ctx.name + "//:"
    for label, digest in ctx.attr.archives.items():
        ctx.download(url="file://" + str(ctx.path(label)), output="seed/" + label.name, sha256=digest)
    ctx.file("sdk/Kconfig", "")
    ctx.file("sdk/tools/cmake/toolchain-esp32c5.cmake", "set(_CMAKE_TOOLCHAIN_PREFIX riscv32-esp-elf-)\n")
    ctx.file("sdk/components/soc/esp32c5/.keep", "")
    ctx.file("sdk/tools/tools.json", ctx.read(ctx.attr.manifest))
    ctx.file("release.json", json.encode(dict(schema=1,version="v6.1",series="6.1",source=prefix+"sdk/Kconfig",manifest=prefix+"sdk/tools/tools.json",requirements=prefix+"requirements.txt",constraints=prefix+"constraints.txt")))
    ctx.file("sdks.json", json.encode(dict(schema=1,sdks=[dict(sdk=str(sdk),hosts=["local"]) for sdk in ctx.attr.sdks])))
    ctx.file("requirements.txt", "")
    ctx.file("constraints.txt", "")
    ctx.file("BUILD.bazel", 'exports_files(glob(["**"]),visibility=["//visibility:public"])\n')
esp_idf_fixture_inputs=repository_rule(implementation=_esp_idf_impl,attrs={"manifest":attr.label(mandatory=True,allow_single_file=True),"archives":attr.label_keyed_string_dict(allow_files=True),"sdks":attr.label_list()})
def _esp_idf_sdk_impl(ctx):
    release=json.decode(ctx.read(ctx.attr.release))
    prefix="@@"+ctx.name+"//:"
    ctx.file("_metadata/sdk.json",json.encode(dict(release,kind="esp_idf_sdk",identity=prefix+"sdk",runtime=prefix+"runtime.json",python_metadata=prefix+"metadata.json")))
    ctx.file("BUILD.bazel",'exports_files(["_metadata/sdk.json"],visibility=["//visibility:private"])\nfilegroup(name="sdk",visibility=["//visibility:public"])\n')
esp_idf_fixture_sdk=repository_rule(implementation=_esp_idf_sdk_impl,attrs={"release":attr.label(mandatory=True)})
"""


def esp_idf_archive(root, name, members):
    file = root / (name + ".tar.gz")
    with tarfile.open(file, "w:gz") as stream:
        for path in members:
            content = b"#!/bin/sh\nexit 99\n"
            member = tarfile.TarInfo(path)
            member.size = len(content)
            member.mode = 0o755
            stream.addfile(member, io.BytesIO(content))
    return dict(
        name=name,
        version="fixture",
        archive=file.name,
        url=file.as_uri(),
        sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
        strip_container_dirs=0,
        export_vars={},
    )


class EspIdfToolRepositoryCacheTest(unittest.TestCase):
    def test_independent_sdk_requests_share_extraction_across_restarts(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-shared-tools-") as temporary:
            root = Path(temporary)
            rules = root / "rules"
            shutil.copytree(
                ESP_IDF_MODULE,
                rules,
                ignore=shutil.ignore_patterns(
                    "__pycache__", "MODULE.bazel.lock", "bazel-*"
                ),
            )
            compiler = esp_idf_archive(
                root,
                "riscv32-esp-elf",
                [
                    "riscv32-esp-elf/bin/riscv32-esp-elf-gcc",
                    "riscv32-esp-elf/lib/gcc/riscv32-esp-elf/15.2.0/include/stub.h",
                ],
            )
            cmake = esp_idf_archive(root, "cmake", ["bin/cmake"])
            ninja = esp_idf_archive(root, "ninja", ["ninja"])
            manifest = dict(version=3, tools=[])
            for tool, paths in [
                (compiler, [["riscv32-esp-elf", "bin"]]),
                (cmake, [["bin"]]),
                (ninja, [[""]]),
            ]:
                manifest["tools"].append(
                    dict(
                        name=tool["name"],
                        install="always",
                        supported_targets=["esp32c5"] if tool is compiler else ["all"],
                        export_paths=paths,
                        export_vars={},
                        strip_container_dirs=0,
                        versions=[
                            dict(
                                name="fixture",
                                status="recommended",
                                **{
                                    "linux-amd64": dict(
                                        url="https://example.invalid/"
                                        + tool["archive"],
                                        sha256=tool["sha256"],
                                        size=(root / tool["archive"]).stat().st_size,
                                    )
                                },
                            )
                        ],
                    )
                )
            archives = {
                "//:" + tool["archive"]: tool["sha256"]
                for tool in [compiler, cmake, ninja]
            }
            (root / "manifest.json").write_text(json.dumps(manifest))
            (root / "fixture.bzl").write_text(ESP_IDF_SHARED_INPUTS)
            (root / "partitions.csv").write_text(
                "factory,app,factory,0x10000,0x200000\n"
            )
            (root / "BUILD.bazel").write_text(
                "exports_files("
                + repr(
                    ["manifest.json", "partitions.csv"]
                    + [tool["archive"] for tool in [compiler, cmake, ninja]]
                )
                + ")\n"
            )
            (root / "MODULE.bazel").write_text(
                'module(name="shared_tool_consumer")\n'
                'bazel_dep(name="rules_esp_idf",version="0.0.0")\n'
                f'local_path_override(module_name="rules_esp_idf",path={json.dumps(str(rules))})\n'
                'inputs=use_repo_rule("//:fixture.bzl","esp_idf_fixture_inputs")\n'
                f'inputs(name="inputs",manifest="//:manifest.json",archives={archives!r},sdks=["@automatic//:sdk","@manual//:sdk"])\n'
                'sdk_fixture=use_repo_rule("//:fixture.bzl","esp_idf_fixture_sdk")\n'
                'sdk_fixture(name="automatic",release="@inputs//:release.json")\n'
                'sdk_fixture(name="manual",release="@inputs//:release.json")\n'
                'tools=use_extension("@rules_esp_idf//esp_idf:tools.bzl","esp_idf_tools")\n'
                'tools.toolset(host = "local", name="explicit",sdk="@automatic//:sdk",chip="esp32c5")\n'
                'use_repo(tools,"explicit")\n'
                'idf=use_extension("@rules_esp_idf//esp_idf:extensions.bzl","esp_idf")\n'
                'override_repo(idf,esp_idf_sdks="inputs")\n'
                'execution=use_extension("@rules_esp_idf//esp_idf/private/repositories:execution_extension.bzl","esp_idf_sdk_tools")\n'
                'use_repo(execution,"esp_execution_tools")\n'
            )
            output = root / "output"

            def query(payload=""):
                result = subprocess.run(
                    [
                        esp_idf_bazel(),
                        "--batch",
                        "--output_base=" + str(output),
                        "query",
                        "deps(set(@esp_execution_tools//:toolset_0 @esp_execution_tools//:toolset_1 "
                        + payload
                        + "))",
                        "--lockfile_mode=off",
                    ],
                    cwd=root,
                    env=dict(os.environ),
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                external = output / "external"
                descriptors = [json.loads(path.read_text()) for path in external.glob("*+esp_tools_*_esp32c5_linux_amd64/toolset.json")]
                self.assertEqual(len(descriptors), 2)
                self.assertEqual(descriptors[0]["labels"], descriptors[1]["labels"])
                self.assertEqual(descriptors[0]["platform"], descriptors[1]["platform"])
                files = list(external.glob("*+esp_dist_*/distribution.json"))
                self.assertEqual(len(files), 3)
                self.assertFalse(
                    list(external.glob("*+automatic/data.bzl")),
                    "Tool selection imported image",
                )
                return {p.parent.name: p.stat().st_mtime_ns for p in files}

            before = query()
            payloads = list(
                (output / "external").glob("*+esp_dist_*_payload/payload.json")
            )
            self.assertEqual(len(payloads), 1)
            self.assertTrue(json.loads(payloads[0].read_text())["target_digest"])
            payload = "@@" + payloads[0].parent.name + "//:payload.json"
            # Request inspection itself as well as its cached downstream bindings.
            self.assertEqual(query(payload), before)
            inspector = rules / "esp_idf/private/importer/compiler_contract.py"
            original = inspector.read_text()
            try:
                inspector.write_text(
                    original + "\nraise SystemExit('ESP_IDF_INSPECTION_INPUT_PROBE')\n"
                )
                result = subprocess.run(
                    [
                        esp_idf_bazel(),
                        "--batch",
                        "--output_base=" + str(output),
                        "query",
                        payload,
                        "--lockfile_mode=off",
                    ],
                    cwd=root,
                    env=dict(os.environ),
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ESP_IDF_INSPECTION_INPUT_PROBE", result.stderr)
                physical = (output / "external").glob("*+esp_dist_*/distribution.json")
                self.assertEqual(
                    {path.parent.name: path.stat().st_mtime_ns for path in physical},
                    before,
                )
            finally:
                inspector.write_text(original)
            self.assertEqual(query(payload), before)

            for file in [
                "esp_idf/private/repositories/targets.bzl",
                "esp_idf/private/repositories/tool_selection.bzl",
                "esp_idf/tools.bzl",
                "esp_idf/private/importer/compiler_contract.py",
                "esp_idf/private/repositories/compiler_payload.bzl",
                "esp_idf/private/repositories/python_inspector.txt",
                "esp_idf/private/repositories/compiler_compatibility.bzl",
                "esp_idf/private/repositories/compatibility_repositories.bzl",
                "esp_idf/toolchains/operator_platforms.bzl",
                "esp_idf/private/rules/flash_runtime.bzl",
                "esp_idf/private/runtime/flash_command_entry.py",
                "esp_idf/private/runtime/flash_command.py",
                "esp_idf/private/rules/request.bzl",
                "esp_idf/private/rules/components.bzl",
                "esp_idf/private/rules/catalogs.bzl",
                "esp_idf/private/rules/projects.bzl",
                "esp_idf/private/rules/config.bzl",
                "esp_idf/private/rules/image.bzl",
                "esp_idf/private/rules/toolsets.bzl",
                "esp_idf/toolchains/python_tool.bzl",
            ]:
                p = rules / file
                p.write_text(p.read_text() + "\n# Selection-only maintenance.\n")
                self.assertEqual(
                    query(payload), before, file + " re-extracted shared tools"
                )

    def test_selection_maintenance_preserves_materialized_toolsets(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-tool-cache-") as temporary:
            root = Path(temporary)
            rules = root / "rules"
            shutil.copytree(
                ESP_IDF_MODULE,
                rules,
                ignore=shutil.ignore_patterns(
                    "__pycache__", "MODULE.bazel.lock", "bazel-*"
                ),
            )
            compiler = esp_idf_archive(
                root,
                "riscv32-esp-elf",
                [
                    "riscv32-esp-elf/bin/riscv32-esp-elf-gcc",
                    "riscv32-esp-elf/lib/gcc/riscv32-esp-elf/15.2.0/include/stub.h",
                ],
            )
            cmake = esp_idf_archive(root, "cmake", ["bin/cmake"])
            ninja = esp_idf_archive(root, "ninja", ["ninja"])
            compiler["export_paths"] = ["riscv32-esp-elf/bin"]
            cmake["export_paths"] = ["bin"]
            ninja["export_paths"] = [""]
            (root / "tools.json").write_text(
                json.dumps({tool["name"]: tool for tool in [compiler, cmake, ninja]})
            )
            (root / "manifest.json").write_text("{}")
            (root / "fixture.bzl").write_text(ESP_IDF_FIXTURE)
            (root / "BUILD.bazel").write_text(
                'exports_files(["tools.json", "manifest.json"])\n'
            )
            (root / "MODULE.bazel").write_text(
                'module(name="tool_cache_consumer")\n'
                'bazel_dep(name="rules_esp_idf", version="0.0.0")\n'
                f'local_path_override(module_name="rules_esp_idf", path={json.dumps(str(rules))})\n'
                'selected = use_extension("//:fixture.bzl", "esp_idf_fixture")\n'
                'use_repo(selected, "probe")\n'
            )
            output = root / "output"

            def query():
                result = subprocess.run(
                    [
                        esp_idf_bazel(),
                        "--batch",
                        "--output_base=" + str(output),
                        "query",
                        "@probe//:toolset.json",
                        "--lockfile_mode=off",
                    ],
                    cwd=root,
                    env=dict(os.environ),
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                descriptor = next((output / "external").glob("*probe/toolset.json"))
                return descriptor.stat().st_mtime_ns, descriptor.read_bytes()

            before = query()
            self.assertEqual(
                query(),
                before,
                "Unchanged tools were reprovisioned after server restart",
            )
            for file in [
                "esp_idf/private/repositories/targets.bzl",
                "esp_idf/tools.bzl",
            ]:
                selection = rules / file
                selection.write_text(
                    selection.read_text() + "\n# Unrelated selection maintenance.\n"
                )
                self.assertEqual(
                    query(), before, file + " maintenance reprovisioned unchanged tools"
                )
            materializer = rules / "esp_idf/private/repositories/tool_repositories.bzl"
            materializer.write_text(
                materializer.read_text() + "\n# Materializer implementation changed.\n"
            )
            after = query()
            self.assertNotEqual(
                after[0], before[0], "A changed materializer reused a stale repository"
            )
            self.assertEqual(
                after[1], before[1], "Fixture tool provenance changed unexpectedly"
            )


if __name__ == "__main__":
    unittest.main()
