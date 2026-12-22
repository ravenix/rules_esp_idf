"""Materialize and analyze foreign-host toolchains using fixtures, never actions."""

from tests.support.paths import esp_idf_module_root
from tests.support.paths import esp_idf_bazel

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tests.repositories.tool_repository_cache_test import esp_idf_archive

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_MODULE = esp_idf_module_root()
# Origin: tests/repositories/host_repositories_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_HOSTS = ("linux-amd64", "linux-i686", "linux-arm64", "linux-armel", "linux-armhf",
         "macos", "macos-arm64", "win32", "win64", "win-arm64")

# Origin: tests/repositories/host_repositories_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_FIXTURE = r'''load("@rules_esp_idf//esp_idf/private/repositories:shared_tools.bzl", "esp_idf_bind_toolset", "esp_idf_declare_shared")
load("@rules_esp_idf//esp_idf/private/repositories:execution_registration.bzl", "esp_idf_runtime_registration")
def _esp_idf_registry_impl(ctx):
    ctx.file("registry.json",json.encode({ctx.attr.host:ctx.attr.target}))
    ctx.file("BUILD.bazel",'exports_files(["registry.json"])\n')
_esp_idf_registry=repository_rule(implementation=_esp_idf_registry_impl,attrs={"host":attr.string(),"target":attr.string()})
def _esp_idf_impl(ctx):
    registry = {}
    for name, request in json.decode(ctx.read(Label("//:requests.json"))).items():
        esp_idf_bind_toolset(ctx, name, request, [], registry)
        _esp_idf_registry(name=name+"_registry",host=request["host"],target="@"+name+"//:tools")
        esp_idf_runtime_registration(name=name+"_toolchains",registry="@"+name+"_registry//:registry.json")
    esp_idf_declare_shared(registry)
esp_idf_fixtures = module_extension(implementation=_esp_idf_impl)
'''


class EspIdfHostRepositoriesTest(unittest.TestCase):
    def test_every_host_binds_executables_and_analyzes_its_native_configuration(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-host-repositories-") as temporary:
            root = Path(temporary)
            requests, repos = {}, []
            for host in ESP_IDF_HOSTS:
                directory = root / host
                directory.mkdir()
                suffix = ".exe" if host.startswith("win") else ""
                compiler = esp_idf_archive(directory, "riscv32-esp-elf", [
                    "riscv32-esp-elf/bin/riscv32-esp-elf-" + tool + suffix
                    for tool in ("gcc", "g++", "ld", "ar", "cpp", "gcov", "nm", "objdump", "strip")
                ] + ["riscv32-esp-elf/lib/gcc/riscv32-esp-elf/15.2.0/include/stub.h"])
                cmake_path = "CMake.app/Contents/bin" if host.startswith("macos") else "bin"
                cmake = esp_idf_archive(directory, "cmake", [cmake_path + "/cmake" + suffix])
                ninja = esp_idf_archive(directory, "ninja", ["ninja" + suffix])
                for tool, paths in [(compiler, ["riscv32-esp-elf/bin"]), (cmake, [cmake_path]), (ninja, [""])]:
                    tool["export_paths"] = paths
                name = host.replace("-", "_")
                requests[name] = dict(schema=2, kind="esp_idf_toolset_request", host=host, chip="esp32c5",
                                      compiler="riscv32-esp-elf", triple="riscv32-esp-elf", cpu="riscv32", abi="ilp32",
                                      manifest="//:manifest.json", manifest_content="{}",
                                      tools={tool["name"]: tool for tool in [compiler, cmake, ninja]})
                repos.extend([name, name + "_toolchains"])
            (root / "requests.json").write_text(json.dumps(requests))
            (root / "manifest.json").write_text("{}")
            (root / "fixture.bzl").write_text(ESP_IDF_FIXTURE)
            (root / "BUILD.bazel").write_text('exports_files(["requests.json", "manifest.json"])\n')
            (root / "MODULE.bazel").write_text(
                'module(name="host_fixture_consumer")\n'
                'bazel_dep(name="rules_esp_idf", version="0.0.0")\n'
                f'local_path_override(module_name="rules_esp_idf", path={json.dumps(str(ESP_IDF_MODULE))})\n'
                'fixture=use_extension("//:fixture.bzl", "esp_idf_fixtures")\n'
                'use_repo(fixture, ' + ', '.join(json.dumps(name) for name in repos) + ')\n')
            output = root / "output"

            def query(command, expression, *options):
                completed = subprocess.run([esp_idf_bazel(), "--batch", "--output_base=" + str(output), command,
                                            expression, "--lockfile_mode=off", *options],
                                           cwd=root, env=dict(os.environ),
                                           capture_output=True, text=True, timeout=180)
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                return completed.stdout

            query("query", "set(" + " ".join("@" + name + "//:toolset.json" for name in requests) + ")")
            configs = []
            for host in ESP_IDF_HOSTS:
                name = host.replace("-", "_")
                descriptor_path = next((output / "external").glob("*+" + name + "/toolset.json"))
                descriptor = json.loads(descriptor_path.read_text())
                suffix = ".exe" if host.startswith("win") else ""
                self.assertEqual(descriptor["host"], host)
                self.assertTrue(descriptor["labels"]["compiler"].endswith("-gcc" + suffix))
                self.assertTrue(descriptor["labels"]["ninja"].endswith("ninja" + suffix))
                if host.startswith("macos"):
                    self.assertTrue(descriptor["labels"]["cmake"].endswith("CMake.app/Contents/bin/cmake"))
                compiler_repo = descriptor["cc_toolchain"].split("//:")[0]
                configs.append(compiler_repo + "//:cc_riscv32-esp-elf_config")
            # Analyze all foreign configurations on this host without invoking
            # any of their deliberately nonfunctional fixture executables.
            query("cquery", "set(" + " ".join(configs) + ")")
            registrations = query("query", "set(" + " ".join("@" + name + "_toolchains//:execution_" + name for name in requests) + ")", "--output=build")
            for os_constraint in ("linux", "osx", "windows"):
                self.assertIn("//os:" + os_constraint, registrations)
            for abi in ("linux-armel", "linux-armhf"):
                self.assertIn("//esp_idf/constraints:" + abi, registrations)


if __name__ == "__main__":
    unittest.main()
