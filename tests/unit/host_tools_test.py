"""Portable import behavior, including Windows inputs tested on any host."""

from esp_idf.private.importer import ninja

import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from tests.support.paths import esp_idf_module_root

from esp_idf.private.importer import host_tools


class EspIdfHostToolsTest(unittest.TestCase):
    def test_host_policy_requires_selection_and_never_reads_environment(self):
        path = esp_idf_module_root() / "esp_idf/private/repositories/host_platforms.bzl"
        node = next(
            item
            for item in ast.parse(path.read_text()).body
            if isinstance(item, ast.FunctionDef) and item.name == "esp_idf_current_host"
        )

        def fail(message):
            raise ValueError(message)

        namespace = dict(
            fail=fail,
            esp_idf_host_platform=lambda name: SimpleNamespace(name=name),
            esp_idf_detect_host=lambda os, arch: SimpleNamespace(
                error=None, name="linux-amd64"
            ),
        )
        exec(
            compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"),
            namespace,
        )
        select = namespace["esp_idf_current_host"]
        getenv = Mock(side_effect=AssertionError("Ambient host selection is forbidden"))
        ctx = SimpleNamespace(
            os=SimpleNamespace(name="linux", arch="x86_64"), getenv=getenv
        )
        with self.assertRaisesRegex(ValueError, "Explicit host"):
            select(ctx)
        self.assertEqual(select(ctx, "local").name, "linux-amd64")
        self.assertEqual(select(ctx, "linux-armhf").name, "linux-armhf")
        getenv.assert_not_called()

    def test_windows_command_arguments_round_trip_without_losing_paths(self):
        cases = [
            [
                r"C:\Program Files\Espressif\gcc.exe",
                "-I" + r"C:\SDK path\include",
                "-DNAME=hello world",
            ],
            [
                "",
                'embedded"quote',
                "trailing\\",
                "two trailing\\\\",
                'backslash\\"quote',
            ],
            ["single'quote", r"C:\src\main.c", "&&", "next"],
        ]
        for arguments in cases:
            with self.subTest(arguments=arguments):
                self.assertEqual(
                    host_tools.esp_idf_split_command(
                        subprocess.list2cmdline(arguments), windows=True
                    ),
                    arguments,
                )

    def test_ninja_windows_command_wrapper_exposes_generator_arguments(self):
        command = r'cmd.exe /C "cd /D C:\build && "C:\Program Files\Python\python.exe" C:\sdk\tools\ldgen.py --config C:\build\sdkconfig && next"'
        self.assertEqual(
            host_tools.esp_idf_split_command(command, windows=True)[-6:],
            [
                r"C:\Program Files\Python\python.exe",
                r"C:\sdk\tools\ldgen.py",
                "--config",
                r"C:\build\sdkconfig",
                "&&",
                "next",
            ],
        )

    def test_windows_paths_normalize_and_unmapped_drives_are_rejected(self):
        paths = ninja.EspIdfPaths({"$IDF": r"C:\SDK path", "$PROJECT": r"D:\project"})
        for value in [
            r"C:\SDK path\components\main.c",
            "C:/SDK path/components/main.c",
        ]:
            self.assertEqual(paths.normalize(value), "$IDF/components/main.c")
        self.assertEqual(paths.normalize(r"-ID:\project\include"), "-I$PROJECT/include")
        for value in [
            r"C:\unmapped\main.c",
            "-IC:/unmapped/include",
            r"\\server\share\main.c",
            "//server/share/main.c",
        ]:
            with self.assertRaisesRegex(ValueError, "Unmapped absolute path"):
                paths.normalize(value)

    def test_ninja_drive_colons_and_gnu_response_file_quoting(self):
        self.assertEqual(
            ninja.esp_idf_ninja_words(r"C$:/SDK$ path/main.c"), ["C:/SDK path/main.c"]
        )
        with tempfile.TemporaryDirectory() as temporary:
            response = Path(temporary) / "flags.rsp"
            response.write_text(
                "'-IC:/SDK path/include' '-DNAME=hello world' '-DQUOTE=\\\"value\\\"'",
                encoding="utf-8",
            )
            # GNU response-file quoting is independent of the outer command's
            # Windows quoting rules, including quoted @file paths.
            invocation = subprocess.list2cmdline(["@" + str(response)])
            self.assertEqual(
                ninja.esp_idf_response_arguments(invocation, windows=True),
                ["-IC:/SDK path/include", "-DNAME=hello world", '-DQUOTE=\\"value\\"'],
            )

    def test_environment_keeps_windows_system_paths_and_discards_user_configuration(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary:
            source = {
                "SystemRoot": r"C:\Windows",
                "ComSpec": r"C:\Windows\System32\cmd.exe",
                "PATHEXT": ".EXE;.BAT",
                "PATH": "poison",
                "UV_INDEX": "poison",
                "PIP_INDEX_URL": "poison",
            }
            env = host_tools.esp_idf_clean_environment(
                temporary, ["C:/tools/bin"], windows=True, source=source
            )
            self.assertEqual(env["SYSTEMROOT"], source["SystemRoot"])
            self.assertEqual(env["COMSPEC"], source["ComSpec"])
            self.assertEqual(
                env["PATH"].split(";"),
                ["C:/tools/bin", r"C:\Windows/System32", r"C:\Windows"],
            )
            self.assertEqual(env["USERPROFILE"], temporary)
            self.assertNotIn("UV_INDEX", env)
            self.assertNotIn("PIP_INDEX_URL", env)

    def test_launcher_uses_only_the_explicit_metadata_backend(self):
        with tempfile.TemporaryDirectory() as temporary:
            backend = Path(temporary) / "metadata-backend"
            backend.mkdir()
            (backend / "esp_idf_backend.py").write_text('VALUE = "declared"\n')
            command = [
                sys.executable,
                str(Path(host_tools.__file__)),
                temporary,
                "--python-path=" + str(backend),
                sys.executable,
                "-c",
                "import esp_idf_backend; print(esp_idf_backend.VALUE)",
            ]
            result = subprocess.run(
                command,
                env=dict(os.environ, PYTHONPATH="undeclared"),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(result.stdout.strip(), "declared")

    def test_launcher_passes_arguments_and_sanitizes_the_child_environment(self):
        with tempfile.TemporaryDirectory() as temporary:
            program = "import json, os, sys; print(json.dumps([sys.argv[1:], os.environ.get('UV_INDEX'), os.environ['HOME']]))"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(Path(host_tools.__file__)),
                    temporary,
                    sys.executable,
                    "-c",
                    program,
                    "a b",
                    'a"b',
                ],
                env=dict(os.environ, UV_INDEX="poison"),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(
                json.loads(completed.stdout), [["a b", 'a"b'], None, temporary]
            )

    def test_cross_macos_resolution_uses_only_the_explicit_deployment_floor(self):
        with tempfile.TemporaryDirectory() as temporary:
            for flags, expected in [([], None), (["--macos-deployment-target=11.0"], "11.0")]:
                completed = subprocess.run(
                    [sys.executable, str(Path(host_tools.__file__)), temporary,
                     *flags, sys.executable, "-c",
                     "import json,os; print(json.dumps(os.environ.get('MACOSX_DEPLOYMENT_TARGET')))"],
                    env=dict(os.environ, MACOSX_DEPLOYMENT_TARGET="99.0"),
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(json.loads(completed.stdout), expected)


if __name__ == "__main__":
    unittest.main()
