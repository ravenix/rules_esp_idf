"""Compiler protocol equivalence, GNU response quoting and small process imports."""

import contextlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from esp_idf.private.runtime import compilation, entry, launch

# Origin: Explicit optional --compiler= test argument.
# Rationale: Real compiler tests run only with a caller-selected declared executable.
ESP_IDF_COMPILER = next(
    (
        value.split("=", 1)[1]
        for value in sys.argv[1:]
        if value.startswith("--compiler=")
    ),
    None,
)
sys.argv[:] = [value for value in sys.argv if not value.startswith("--compiler=")]


@contextlib.contextmanager
def _esp_idf_directory(directory):
    original = Path.cwd()
    os.chdir(directory)
    try:
        yield
    finally:
        os.chdir(original)


def _esp_idf_expand(arguments):
    result = []
    for argument in arguments:
        if argument.startswith("@"):
            result.extend(_esp_idf_expand(shlex.split(Path(argument[1:]).read_text())))
        else:
            result.append(argument)
    return result


class EspIdfLaunchTest(unittest.TestCase):
    @unittest.skipUnless(ESP_IDF_COMPILER, "requires an explicitly selected GCC")
    def test_sdk_header_macro_paths_resolve_without_widening_include_search(self):
        with tempfile.TemporaryDirectory() as directory, _esp_idf_directory(directory):
            Path("sdk").mkdir(); Path("src").mkdir()
            Path("sdk/config.h").write_text("#define SELECTED_VALUE 7\n")
            Path("src/unit.c").write_text('#include MBEDTLS_CONFIG_FILE\nint value=SELECTED_VALUE;\nconst char *scalar=DATA_PATH;\n')
            spec = dict(compiler=ESP_IDF_COMPILER, output="objects/json.o", source="src/unit.c",
                options=["-Werror"], includes=[], defines=['MBEDTLS_CONFIG_FILE="sdk/config.h"', 'DATA_PATH="sdk/config.h"'],
                identity="SDK macro header", sdk="sdk", configuration="config", tool_environment={},
                macro_files={"MBEDTLS_CONFIG_FILE": "sdk/config.h"})
            launch.esp_idf_unit_action(spec)
            self.assertIn(b"sdk/config.h", Path(spec["output"]).read_bytes())
            before, after = launch.esp_idf_unit_arguments(dict(spec, output="objects/response.o"))
            compilation.esp_idf_write_response("before.rsp", before)
            compilation.esp_idf_write_response("after.rsp", after)
            launch.esp_idf_response_action("build_unit", "objects/response.o", ESP_IDF_COMPILER,
                ["before.rsp", "after.rsp"], {}, sorted(spec["macro_files"].items()))
            self.assertEqual(Path("objects/json.o").read_bytes(), Path("objects/response.o").read_bytes())

    @unittest.skipUnless(ESP_IDF_COMPILER, "requires an explicitly selected GCC")
    def test_native_archive_names_preserve_sdk_linker_selectors_and_duplicates(self):
        with tempfile.TemporaryDirectory() as directory, _esp_idf_directory(directory):
            Path("src").mkdir(); Path("objects/one").mkdir(parents=True); Path("objects/two").mkdir(parents=True)
            for name in ("one", "two"):
                Path("src/" + name + ".c").write_text("int " + name + "(void) { return 1; }\n")
                subprocess.run([ESP_IDF_COMPILER, "-ffunction-sections", "-c", "src/" + name + ".c", "-o", "objects/" + name + "/unit.o"], check=True)
            members = ["objects/one/unit.o", "objects/two/unit.o"]
            native = ["unit.c.obj", "unit.c.obj"]
            spec = dict(compiler=ESP_IDF_COMPILER, members=members, member_names=native,
                        output="libmain.a", tool_environment={})
            launch.esp_idf_archive_action(spec)
            ar = launch.esp_idf_driver(ESP_IDF_COMPILER, "ar")
            self.assertEqual(subprocess.check_output([ar, "t", "libmain.a"], text=True).splitlines(), native)
            launch.esp_idf_response_action("build_archive", "response.a", ar, ["unused.rsp"], {}, member_names=list(zip(native, members)))
            self.assertEqual(Path("libmain.a").read_bytes(), Path("response.a").read_bytes())
            Path("selector.ld").write_text("SECTIONS { .sdk_selected : { *libmain.a:unit.c*(.text .text.*) } } INSERT BEFORE .text;\n")
            subprocess.run([ESP_IDF_COMPILER, "-r", "-nostdlib", "-Wl,-T,selector.ld", "-Wl,--whole-archive", "libmain.a", "-Wl,--no-whole-archive", "-o", "selected.o"], check=True)
            sections = subprocess.check_output([launch.esp_idf_driver(ESP_IDF_COMPILER, "objdump"), "-h", "selected.o"], text=True)
            selected = next(line.split() for line in sections.splitlines() if ".sdk_selected" in line)
            self.assertGreater(int(selected[2], 16), 0)

    def test_response_quoting_and_nested_files(self):
        with tempfile.TemporaryDirectory() as directory, _esp_idf_directory(directory):
            arguments = [
                "",
                "space value",
                'quote"value',
                "slash\\value",
                "line\nvalue",
                "tab\tvalue",
                "ü",
                "'single'",
            ]
            compilation.esp_idf_write_response("nested.rsp", arguments)
            compilation.esp_idf_write_response("outer.rsp", ["@nested.rsp", "last"])
            self.assertEqual(_esp_idf_expand(["@outer.rsp"]), arguments + ["last"])
            with self.assertRaisesRegex(ValueError, "NUL"):
                compilation.esp_idf_write_response("bad.rsp", ["bad\0argument"])

    def test_json_and_response_commands_preserve_order_and_environment(self):
        with tempfile.TemporaryDirectory() as directory, _esp_idf_directory(directory):
            spec = dict(
                compiler="tools/target-gcc",
                output="objects/unit.o",
                source="some source.cpp",
                options=["-Og", "-g", "@flags.rsp"],
                includes=["headers with spaces"],
                defines=[' VALUE="a b" '],
                identity="unchanged identity",
                sdk="sdk",
                configuration="configuration",
                tool_environment={"ESP_IDF_LAUNCH_TEST": "declared"},
            )
            compilation.esp_idf_write_response("flags.rsp", ["-fno-common"])
            before, after = launch.esp_idf_unit_arguments(spec)
            compilation.esp_idf_write_response(
                "arguments/compile/unit/before.rsp", before
            )
            compilation.esp_idf_write_response(
                "arguments/compile/unit/after.rsp", after
            )
            commands = []

            def esp_idf_capture(arguments, **kwargs):
                self.assertEqual(os.environ["ESP_IDF_LAUNCH_TEST"], "declared")
                commands.append([arguments[0], *_esp_idf_expand(arguments[1:])])

            with (
                patch.dict(os.environ),
                patch.object(launch.subprocess, "run", esp_idf_capture),
            ):
                compilation.esp_idf_write_json(
                    "legacy.cpp.json", dict(spec, output="ignored-output")
                )
                with (
                    patch.dict(
                        os.environ, {"RULES_ESP_IDF_LAUNCH": '{"cc":"unselected-gcc"}'}
                    ),
                    patch.object(
                        sys,
                        "argv",
                        ["main", "build_unit", "legacy.cpp.json", spec["output"]],
                    ),
                ):
                    entry.esp_idf_main()
                bindings = dict(
                    cxx="tools/target-g++",
                    compile="compile",
                    arguments="arguments",
                    environment=spec["tool_environment"],
                )
                with (
                    patch.dict(
                        os.environ, {"RULES_ESP_IDF_LAUNCH": json.dumps(bindings)}
                    ),
                    patch.object(
                        sys,
                        "argv",
                        [
                            "main",
                            "esp_idf_build_unit",
                            "compile/unit/unread.cpp.json",
                            spec["output"],
                        ],
                    ),
                ):
                    entry.esp_idf_main()
                self.assertEqual(commands[0], commands[1])
                self.assertTrue(commands[0][0].endswith("/tools/target-g++"))
                members = ["objects/b.o", "objects/a.o", "objects/b.o"]
                archive = dict(spec, output="archives/unit.a", members=members)
                compilation.esp_idf_write_response(
                    "archive.rsp", ["rcsD", archive["output"], *members]
                )
                launch.esp_idf_archive_action(archive)
                launch.esp_idf_response_action(
                    "build_archive",
                    archive["output"],
                    "tools/target-ar",
                    ["archive.rsp"],
                    spec["tool_environment"],
                )
                self.assertEqual(commands[2], commands[3])
            self.assertEqual(
                launch.esp_idf_driver("target-gcc.exe", "g++"), "target-g++.exe"
            )
            with self.assertRaisesRegex(ValueError, "Expected an SDK GCC"):
                launch.esp_idf_driver("unselected-cc", "ar")

    def test_compile_entry_does_not_load_graph_or_generator_modules(self):
        code = """import sys
from unittest.mock import patch
from esp_idf.private.runtime import entry, launch
sys.argv = ["main", "esp_idf_build_unit", "compile/unit/unread.c.json", "out.o"]
with patch.dict("os.environ", {"RULES_ESP_IDF_LAUNCH": '{"cc":"gcc","compile":"compile","arguments":"arguments","environment":{}}'}), patch.object(launch, "esp_idf_run"):
    entry.esp_idf_main()
assert not any(name in sys.modules for name in (
    "esp_idf.private.runtime.tools", "esp_idf.private.runtime.build",
    "esp_idf.private.runtime.compilation", "esp_idf.private.importer.source_inputs",
    "esp_idf.private.importer.harness", "esp_idf.private.importer.rendering",
    "esp_idf.private.importer.component_catalog", "elftools", "jinja2", "markupsafe"))
"""
        subprocess.run([sys.executable, "-c", code], check=True)

    @unittest.skipUnless(
        ESP_IDF_COMPILER, "Supply --compiler=<declared SDK GCC> for a real driver probe"
    )
    def test_real_gnu_driver_produces_identical_objects(self):
        with tempfile.TemporaryDirectory() as directory, _esp_idf_directory(directory):
            Path("unit ü space.c").write_text(
                "const char *value=VALUE;\nint unit(void){return 7;}\n"
            )
            compilation.esp_idf_write_response(
                "extra.rsp", ["-g", "-Og", "-ffile-prefix-map=line\nvalue=."]
            )
            spec = dict(
                compiler=ESP_IDF_COMPILER,
                output="objects/unit.o",
                source="unit ü space.c",
                options=["@extra.rsp"],
                includes=["headers with spaces\tand\nü"],
                defines=['VALUE="quote\\" slash\\\\ space ü"'],
                identity="unit",
                sdk="sdk",
                configuration="configuration",
                tool_environment={},
            )
            before, after = launch.esp_idf_unit_arguments(spec)
            compilation.esp_idf_write_response("before.rsp", before)
            compilation.esp_idf_write_response("after.rsp", after)
            launch.esp_idf_unit_action(spec)
            expected = Path(spec["output"]).read_bytes()
            Path(spec["output"]).unlink()
            launch.esp_idf_response_action(
                "build_unit",
                spec["output"],
                spec["compiler"],
                ["before.rsp", "after.rsp"],
                {},
            )
            self.assertEqual(Path(spec["output"]).read_bytes(), expected)
            ar = launch.esp_idf_driver(ESP_IDF_COMPILER, "ar")
            for members in ([spec["output"], spec["output"]], []):
                archive = dict(spec, output="archives/unit.a", members=members)
                launch.esp_idf_archive_action(archive)
                expected = Path(archive["output"]).read_bytes()
                Path(archive["output"]).unlink()
                compilation.esp_idf_write_response(
                    "archive.rsp", ["rcsD", archive["output"], *archive["members"]]
                )
                launch.esp_idf_response_action(
                    "build_archive", archive["output"], ar, ["archive.rsp"], {}
                )
                self.assertEqual(Path(archive["output"]).read_bytes(), expected)
                Path(archive["output"]).unlink()


if __name__ == "__main__":
    unittest.main()
