"""Exercise the real Starlark resolver through query, without Bazel actions.

Run: PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/repositories/tools_manifest_test.py
Optional: ESP_IDF_TOOLS_ORACLE=/path/to/sdk adds comparisons with that SDK's
idf_tools parsing/selection functions; its install/export commands are never run.
"""

from tests.support.paths import esp_idf_module_root
from tests.support.paths import esp_idf_bazel

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_MODULE = esp_idf_module_root()


def esp_idf_manifest(schema=3):
    tools = []
    for name in ("riscv32-esp-elf", "cmake", "ninja"):
        tools.append({
            "name": name,
            "install": "on_request" if name != "riscv32-esp-elf" else "always",
            "supported_targets": ["esp32c5"] if name == "riscv32-esp-elf" else ["all"],
            "export_paths": [[name, "bin"]] if name == "riscv32-esp-elf" else [[""]],
            "export_vars": {},
            "versions": [{"name": "15.2" if name == "riscv32-esp-elf" else "1.0", "status": "recommended", "linux-amd64": {"url": "https://example.invalid/tool.tar.xz", "sha256": "ab" * 32, "size": 123}}],
        })
    # Unrelated developer tools may have unsupported semantics without becoming
    # dependencies of the native image backend.
    tools.append({"name": "esp-clang-libs", "tool_info_file": "libs.info", "future": True})
    return {"version": schema, "tools": tools}


def esp_idf_cases():
    result = [{"name": "schema-1", "manifest": esp_idf_manifest(1)}, {"name": "schema-2", "manifest": esp_idf_manifest(2)}, {"name": "schema-3", "manifest": esp_idf_manifest()}]

    def add(name, mutate, error=None, expected=None, **arguments):
        data = esp_idf_manifest()
        mutate(data)
        result.append(dict(name=name, manifest=data, error=error, expected=expected or {}, **arguments))

    for host in ("linux-amd64", "linux-i686", "linux-arm64", "linux-armel", "linux-armhf", "macos", "macos-arm64", "win32", "win64", "win-arm64"):
        def adapt(data, host=host):
            for tool in data["tools"][:3]:
                version = tool["versions"][0]
                version[host] = version.pop("linux-amd64")
            data["tools"][1]["platform_overrides"] = [
                {"platforms": ["macos", "macos-arm64"], "export_paths": [["CMake.app", "Contents", "bin"]]}]
        add("host-" + host, adapt, host=host,
            expected={"cmake": {"export_paths": ["CMake.app/Contents/bin"]}} if host.startswith("macos") else {})
    def windows_fallback(data):
        for tool in data["tools"][:3]:
            version = tool["versions"][0]
            version["win64"] = version.pop("linux-amd64")
            version["any"] = {"invalid": True}
    add("windows-arm64-x64-fallback", windows_fallback, host="win-arm64",
        expected={name: {"download_host": "win64"} for name in ("riscv32-esp-elf", "cmake", "ninja")})
    def windows_native(data):
        windows_fallback(data)
        for tool in data["tools"][:3]:
            version = tool["versions"][0]
            version["win-arm64"] = dict(version["win64"], sha256="cd" * 32)
    add("windows-arm64-native-first", windows_native, host="win-arm64",
        expected={name: {"download_host": "win-arm64", "sha256": "cd" * 32} for name in ("riscv32-esp-elf", "cmake", "ninja")})
    add("missing-host-download", lambda m: None, "one downloadable", host="macos-arm64")
    add("unknown-schema", lambda m: m.update(version=4), "format versions")
    add("bool-schema", lambda m: m.update(version=True), "format versions")
    add("unknown-chip", lambda m: None, "compiler backend", chip="unknown")
    add("unknown-host", lambda m: None, "Unknown ESP-IDF tool host", host="plan9-amd64")
    add("duplicate-tool", lambda m: m["tools"].append(m["tools"][0]), "Duplicate tool")
    add("missing-tool", lambda m: m["tools"].pop(1), "required tool")
    add("unknown-semantic-field", lambda m: m["tools"][0].update(future=True), "Unknown metadata")
    add("unsupported-target", lambda m: m["tools"][0].update(supported_targets=["esp32s3"]), "does not support", compiler="riscv32-esp-elf")
    add("never-install", lambda m: m["tools"][1].update(install="never"), "not installable")
    add("platform-overrides", lambda m: m["tools"][1].update(platform_overrides=[{"platforms": ["linux-amd64"], "export_paths": [["first"]]}, {"platforms": ["macos"], "export_paths": [["ignored"]]}, {"platforms": ["linux-amd64"], "export_paths": [["last"]]}]), expected={"cmake": {"export_paths": ["last"]}})
    add("unknown-override-field", lambda m: m["tools"][1].update(platform_overrides=[{"platforms": ["linux-amd64"], "future": True}]), "Invalid platform override")
    add("override-install", lambda m: m["tools"][1].update(platform_overrides=[{"platforms": ["linux-amd64"], "install": "never"}]), "not installable")
    add("missing-host", lambda m: m["tools"][1]["versions"][0].pop("linux-amd64"), "one downloadable")
    add("any-fallback", lambda m: m["tools"][1]["versions"][0].update(any=m["tools"][1]["versions"][0].pop("linux-amd64")))
    add("host-before-any", lambda m: m["tools"][1]["versions"][0].update(any={"invalid": True}))
    add("multiple-recommended", lambda m: m["tools"][1]["versions"].append(dict(m["tools"][1]["versions"][0], name="2.0")), "one downloadable")
    add("duplicate-version", lambda m: m["tools"][1]["versions"].append(m["tools"][1]["versions"][0]), "Duplicate version")
    add("explicit-version", lambda m: m["tools"][1]["versions"].append(dict(m["tools"][1]["versions"][0], name="2.0", status="supported")), versions={"cmake": "2.0"}, expected={"cmake": {"version": "2.0", "overridden": True}})
    add("missing-explicit-version", lambda m: None, "one downloadable", versions={"cmake": "missing"})
    add("unknown-override-tool", lambda m: None, "Version overrides", versions={"gdb": "1"})
    add("empty-hash", lambda m: m["tools"][1]["versions"][0]["linux-amd64"].update(sha256=""), "SHA-256")
    add("invalid-hash", lambda m: m["tools"][1]["versions"][0]["linux-amd64"].update(sha256="z" * 64), "SHA-256")
    add("unsafe-export", lambda m: m["tools"][1].update(export_paths=[["..", "bin"]]), "export path")
    add("unsafe-drive-export", lambda m: m["tools"][1].update(export_paths=[["C:", "bin"]]), "export path")
    add("strip-container", lambda m: m["tools"][1].update(strip_container_dirs=1), expected={"cmake": {"strip_container_dirs": 1}})
    add("invalid-strip", lambda m: m["tools"][1].update(strip_container_dirs=-1), "strip_container_dirs")
    add("rename-archive", lambda m: m["tools"][1]["versions"][0]["linux-amd64"].update(rename_dist="cmake.tar.gz"), expected={"cmake": {"archive": "cmake.tar.gz"}})
    add("unsafe-archive", lambda m: m["tools"][1]["versions"][0]["linux-amd64"].update(rename_dist="../cmake.tar.gz"), "archive name")
    add("tool-path-substitution", lambda m: m["tools"][1].update(export_vars={"EXAMPLE": "${TOOL_PATH}/share"}), expected={"cmake": {"export_vars": {"EXAMPLE": "${TOOL_PATH}/share"}}})
    add("unknown-substitution", lambda m: m["tools"][1].update(export_vars={"EXAMPLE": "${HOME}/share"}), "export_vars")
    def xtensa(data):
        data["tools"][0]["name"] = "xtensa-esp-elf"
        data["tools"][0]["supported_targets"] = ["esp32s3"]
        data["tools"][0]["export_paths"] = [["xtensa-esp-elf", "bin"]]
    add("xtensa-compiler", xtensa, chip="esp32s3", selected=["cmake", "ninja", "xtensa-esp-elf"])
    add("new-sdk-chip", lambda m: m["tools"][0].update(supported_targets=["esp32future"]), chip="esp32future")
    add("ambiguous-compilers", lambda m: m["tools"].append(dict(m["tools"][0], name="xtensa-esp-elf")), "compiler backend")
    add("explicit-compiler-role", lambda m: m["tools"].append(dict(m["tools"][0], name="xtensa-esp-elf")), compiler="riscv32-esp-elf")
    return result


def esp_idf_target_cases(sdk=None):
    if sdk:
        import ast
        sdk = Path(sdk)
        constants = ast.parse((sdk / "tools/idf_py_actions/constants.py").read_text())
        targets = []
        for statement in constants.body:
            if isinstance(statement, (ast.Assign, ast.AnnAssign)):
                names = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                if any(isinstance(name, ast.Name) and name.id in ("SUPPORTED_TARGETS", "PREVIEW_TARGETS") for name in names):
                    targets.extend(ast.literal_eval(statement.value))
        return [dict(chip=chip, toolchain=(sdk / f"tools/cmake/toolchain-{chip}.cmake").read_text(),
                     manifest=json.loads((sdk / "tools/tools.json").read_text()))
                for chip in targets if chip != "linux"]
    xtensa = esp_idf_manifest()
    xtensa["tools"][0].update(name="xtensa-esp-elf", supported_targets=["esp32s3"])
    # This SDK also has a RISC-V ULP compiler for the Xtensa target. The CMake
    # prefix, rather than supported_targets alone, must select the main CPU.
    xtensa["tools"].append(dict(xtensa["tools"][0], name="riscv32-esp-elf"))
    return [dict(chip="esp32c5", toolchain="set(_CMAKE_TOOLCHAIN_PREFIX riscv32-esp-elf-)", manifest=esp_idf_manifest(), triple="riscv32-esp-elf", compiler="riscv32-esp-elf", cpu="riscv32"),
            dict(chip="esp32s3", toolchain="set(_CMAKE_TOOLCHAIN_PREFIX xtensa-esp32s3-elf-)", manifest=xtensa, triple="xtensa-esp32s3-elf", compiler="xtensa-esp-elf", cpu="xtensa"),
            dict(chip="esp32s3", toolchain='set(CMAKE_C_COMPILER "xtensa-esp32s3-elf-gcc")', manifest=xtensa, triple="xtensa-esp32s3-elf", compiler="xtensa-esp-elf", cpu="xtensa")]


def esp_idf_oracle_cases(sdk):
    # Run SDK Python code in a fresh process. Only parsing, platform adaptation
    # and recommended-version lookup are used. No installation or IDFEnv state.
    program = r'''
import json, pathlib, sys
sys.dont_write_bytecode = True
sdk = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(sdk / "tools"))
import idf_tools
manifest = json.loads((sdk / "tools/tools.json").read_text())
tools = idf_tools.parse_tools_info_json(manifest)
# Explicit hypothetical platforms must not be reinterpreted using this test
# process's ELF ABI when running the oracle on a native ARM machine.
if hasattr(idf_tools.Platforms, "detect_linux_arm_platform"):
    idf_tools.Platforms.detect_linux_arm_platform = staticmethod(lambda name: name)
cases = []
for host in ("linux-amd64", "linux-i686", "linux-arm64", "linux-armel", "linux-armhf", "macos", "macos-arm64", "win32", "win64", "win-arm64"):
    expected = {}
    error = None
    for name in ("cmake", "ninja", "riscv32-esp-elf"):
        tool = tools[name].copy_for_platform(host)
        version = tool.get_recommended_version()
        if version is None:
            error = "one downloadable"
            break
        download = tool.versions[version].get_download_for_platform(host)
        expected[name] = dict(version=version, url=download.url, sha256=download.sha256, size=download.size,
                              export_paths=["/".join(x for x in parts if x) for parts in tool._current_options.export_paths],
                              export_vars=tool._current_options.export_vars, strip_container_dirs=tool._current_options.strip_container_dirs)
    cases.append(dict(name="upstream-oracle-" + host, host=host, manifest=manifest, expected=expected, error=error))
print(json.dumps(cases))
'''
    completed = subprocess.run([sys.executable, "-c", program, sdk], check=True, capture_output=True, text=True)
    return json.loads(completed.stdout)


class EspIdfManifestTests(unittest.TestCase):
    def test_starlark_resolver(self):
        inputs = esp_idf_cases()
        if sdk := os.environ.get("ESP_IDF_TOOLS_ORACLE"):
            inputs.extend(esp_idf_oracle_cases(sdk))
        with tempfile.TemporaryDirectory(prefix="esp-idf-manifest-tests-") as temporary:
            root = Path(temporary)
            (root / "cases.json").write_text(json.dumps(inputs))
            (root / "targets.json").write_text(json.dumps(esp_idf_target_cases(os.environ.get("ESP_IDF_TOOLS_ORACLE"))))
            (root / "BUILD.bazel").write_text('exports_files(["cases.json", "targets.json"])\n')
            (root / "MODULE.bazel").write_text(
                'module(name="esp_idf_manifest_tests")\n'
                'bazel_dep(name="rules_esp_idf", version="0.0.0")\n'
                f'local_path_override(module_name="rules_esp_idf", path={json.dumps(str(ESP_IDF_MODULE))})\n'
                'tests = use_repo_rule("@rules_esp_idf//tests/support:tools_manifest_test.bzl", "esp_idf_manifest_tests")\n'
                'tests(name="manifest_cases", cases="//:cases.json", targets="//:targets.json")\n'
            )
            completed = subprocess.run(
                [esp_idf_bazel(), "--batch", "--output_base=" + str(root / "output"), "query", "@manifest_cases//:passed"],
                cwd=root, env=dict(os.environ), capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertEqual(next((root / "output/external").glob("*manifest_cases/passed")).read_text(), f"{len(inputs)} resolver cases passed\n")


if __name__ == "__main__":
    unittest.main()
