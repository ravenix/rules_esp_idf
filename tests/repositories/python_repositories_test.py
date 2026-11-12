"""SDK-owned interpreters, native source packages and live/snapshot cache contracts."""

import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel, esp_idf_module_root


class EspIdfPythonRepositoriesTest(unittest.TestCase):
    def test_native_packages_versions_restart_and_resolution_failure(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-python-") as temporary:
            root = Path(temporary) / "consumer"
            root.mkdir()
            rules = root / "rules"
            shutil.copytree(
                esp_idf_module_root(),
                rules,
                ignore=shutil.ignore_patterns(
                    "bazel-*", "MODULE.bazel.lock", "__pycache__"
                ),
            )
            module = rules / "MODULE.bazel"
            module.write_text(
                module.read_text().split("idf = use_extension", 1)[0]
                + '\ntools = use_extension("//esp_idf:python_tools.bzl", "esp_idf_python_tools")\ntools.configure(host="local",interpreter="@python_3_12_host//:python",python_version="3.12")\nuse_repo(tools,"esp_python_tools")\n'
            )
            # Count resolver calls using an explicit fixture repository. Never
            # mutate a shared tooling extraction or rely on a host interpreter.
            (root / "resolver.bzl").write_text(
                """def _esp_idf_impl(ctx):
    tools = json.decode(ctx.read(ctx.attr.tools))
    executable = str(ctx.path(Label(tools["executable"])))
    ctx.file("resolver", "#!" + str(ctx.path(ctx.attr.python)) + "\\nimport os,sys\\nwith open(" + repr(ctx.attr.counter) + ", 'a') as stream: stream.write('resolve\\\\n')\\nos.execv(" + repr(executable) + ", [" + repr(executable) + "] + sys.argv[1:])\\n", executable=True)
    ctx.file("BUILD.bazel", 'exports_files(["resolver"], visibility=["//visibility:public"])\\n')
esp_idf_resolver = repository_rule(implementation=_esp_idf_impl, attrs={"tools":attr.label(),"python":attr.label(),"counter":attr.string()})
"""
            )
            counter = root / "resolutions.txt"
            declarations = [
                'module(name="python_consumer")',
                'bazel_dep(name="rules_esp_idf",version="0.0.0")',
                # These interpreters serve the consumer's own tests. Provisioning
                # uses the module's internal policy and must not change its default.
                'bazel_dep(name="rules_python",version="2.5.0")',
                f'local_path_override(module_name="rules_esp_idf",path={json.dumps(str(rules))})',
                'python = use_extension("@rules_python//python/extensions:python.bzl","python")',
                'python.toolchain(python_version="3.10",is_default=True)',
                'python.toolchain(python_version="3.12")',
                'use_repo(python,py312="python_3_12_host",py310="python_3_10_host")',
                'tools = use_extension("@rules_esp_idf//esp_idf:python_tools.bzl","esp_idf_python_tools")',
                'use_repo(tools,"esp_python_tools")',
                'resolver = use_repo_rule("//:resolver.bzl","esp_idf_resolver")',
                'resolver(name="live_resolver",tools="@esp_python_tools//:resolver.json",python="@py312//:python",counter='
                + json.dumps(str(counter))
                + ")",
                'pipelines = use_extension("@rules_esp_idf//tests/support:python_pipeline.bzl","esp_idf_test_python")',
            ]
            build = [
                'load("@rules_python//python:defs.bzl","py_test")',
                'py_test(name="default",srcs=["default.py"],legacy_create_init=False,env={"PYTHONDONTWRITEBYTECODE":"1"})',
            ]
            (root / "default.py").write_text(
                "import sys\nassert sys.version_info[:2] == (3, 10)\n"
            )
            for key, version, packaging, constraints, jinja_version in [
                ("legacy", "3.10", "23.2", "Jinja2<3.1\n", "3.0.3"),
                ("current", "3.12", "25.0", "# constraints\n", ""),
            ]:
                sdk = root / ("sdk_" + key)
                (sdk / "tools").mkdir(parents=True)
                (sdk / "Kconfig").write_text("# fixture SDK\n")
                (sdk / "requirements.txt").write_text(
                    "-r extra.txt\npackaging==" + packaging + "\n"
                )
                (sdk / "extra.txt").write_text("setuptools==80.9.0\nfuture==1.0.0\n")
                (sdk / "constraints.txt").write_text(constraints)
                (sdk / "tools/python_version_checker.py").write_text(
                    f"import sys\nassert sys.version_info[:2] == {tuple(map(int, version.split('.')))}\n"
                )
                (sdk / "release.json").write_text(
                    json.dumps(
                        dict(
                            schema=1,
                            series="6.1",
                            source=f"@@//:sdk_{key}/Kconfig",
                            requirements=f"@@//:sdk_{key}/requirements.txt",
                            constraints=f"@@//:sdk_{key}/constraints.txt",
                        )
                    )
                )
                interpreter = "@py" + version.replace(".", "") + "//:python"
                declarations += [
                    f'pipelines.runtime(name="runtime_{key}",release="//:sdk_{key}/release.json",python="{interpreter}",python_version="{version}",resolver="@live_resolver//:resolver")',
                    f'use_repo(pipelines,"runtime_{key}","runtime_{key}_snapshot")',
                ]
                build += [
                    f'py_test(name="verify_{key}",srcs=["verify.py"],main="verify.py",python_version="{version}",legacy_create_init=False,env={{"PYTHONDONTWRITEBYTECODE":"1"}},args=["{version}","{packaging}","{jinja_version or "unconstrained"}","$(rlocationpath @runtime_{key}_snapshot//:requirements_lock.txt)"],data=["@runtime_{key}_snapshot//:requirements_lock.txt"],deps=["@runtime_{key}//:flash","@rules_python//python/runfiles"])'
                ]
            host = (
                "linux-arm64"
                if platform.machine() in ("aarch64", "arm64")
                else "linux-amd64"
            )
            declarations += [
                f'pipelines.runtime(name="worker",release="//:sdk_current/release.json",execution_host="{host}",base="@runtime_current//:python.json",resolver="@live_resolver//:resolver")',
                'use_repo(pipelines,"worker")',
            ]
            build.append('py_test(name="verify_worker",srcs=["verify.py"],main="verify.py",python_version="3.12",legacy_create_init=False,env={"PYTHONDONTWRITEBYTECODE":"1"},args=["3.12","25.0","unconstrained","$(rlocationpath @runtime_current_snapshot//:requirements_lock.txt)"],data=["@runtime_current_snapshot//:requirements_lock.txt"],deps=["@worker//:flash","@rules_python//python/runfiles"])')
            shutil.copytree(root / "sdk_legacy", root / "sdk_bad")
            (root / "sdk_bad/extra.txt").write_text("future==0.0.0\n")
            (root / "sdk_bad/tools/python_version_checker.py").write_text(
                "raise RuntimeError('unused SDK checker executed')\n"
            )
            (root / "sdk_bad/release.json").write_text(
                (root / "sdk_bad/release.json").read_text().replace("sdk_legacy", "sdk_bad")
            )
            declarations += [
                'pipelines.runtime(name="unused",release="//:sdk_bad/release.json",python="@py310//:python",python_version="3.10",resolver="@live_resolver//:resolver")',
                'use_repo(pipelines,"unused")',
            ]
            (root / "MODULE.bazel").write_text("\n".join(declarations) + "\n")
            (root / "BUILD.bazel").write_text(
                "\n".join(build) + '\nexports_files(glob(["sdk*/**"]))\n'
            )
            (root / "verify.py").write_text(
                """import importlib.metadata, pathlib, sys
import future, jinja2
from python.runfiles import runfiles
from esp_idf.private.runtime.runtime import esp_idf_check_requirements, esp_idf_check_wheel_platforms
assert f"{sys.version_info.major}.{sys.version_info.minor}" == sys.argv[1]
assert importlib.metadata.version("packaging") == sys.argv[2]
if sys.argv[3] != "unconstrained": assert importlib.metadata.version("Jinja2") == sys.argv[3]
assert jinja2.Environment(undefined=jinja2.StrictUndefined).from_string("{{ value }}").render(value="selected") == "selected"
content = pathlib.Path(runfiles.Create().Rlocation(sys.argv[4])).read_text()
esp_idf_check_requirements(content, sys.argv[1])
esp_idf_check_wheel_platforms(content)
"""
            )
            output = Path(temporary) / "output"

            def command(*arguments, success=True, batch=True, output_base=None):
                environment = {
                    key: value
                    for key, value in os.environ.items()
                    if not key.startswith(("TEST_", "RUNFILES_"))
                    and key
                    not in ("XML_OUTPUT_FILE", "JAVA_RUNFILES", "PYTHON_RUNFILES")
                }
                environment.update(
                    USE_BAZEL_VERSION="9.3.1", PYTHONPATH="undeclared-python"
                )
                result = subprocess.run(
                    [
                        esp_idf_bazel(),
                        *(["--batch"] if batch else []),
                        "--output_base=" + str(output_base or output),
                        *arguments,
                        *(
                            ["--test_output=errors", "--strategy=TestRunner=standalone"]
                            if arguments[0] == "test"
                            else []
                        ),
                        "--noshow_progress",
                        "--repo_contents_cache=",
                    ],
                    cwd=root,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=1200,
                )
                self.assertEqual(
                    result.returncode == 0, success, result.stdout + result.stderr
                )
                return result

            def repository(name, output_base=output):
                return next(
                    (output_base / "external").glob("*+esp_idf_test_python+" + name)
                )

            command("query", "@runtime_legacy//:environment", "--lockfile_mode=update")
            self.assertEqual(len(counter.read_text().splitlines()), 1)
            self.assertFalse(
                list(
                    (output / "external").glob(
                        "*+esp_idf_test_python+runtime_current_resolution"
                    )
                )
            )
            self.assertFalse(
                list(
                    (output / "external").glob(
                        "*+esp_idf_test_python+unused_resolution"
                    )
                )
            )
            command(
                "test",
                "//:verify_legacy",
                "//:verify_current",
                "//:default",
                "--lockfile_mode=update",
            )
            # Explicit runtime selection must also survive a conflicting incoming
            # Python setting, independently of the consumer's default test above.
            command(
                "test",
                "//:verify_legacy",
                "--@rules_python//python/config_settings:python_version=3.12",
                "--lockfile_mode=error",
            )
            snapshot = repository("runtime_legacy_snapshot")
            package = repository("runtime_legacy_future")
            binary = repository("runtime_legacy_binary")
            self.assertIn("future==1.0.0", (snapshot / "future.txt").read_text())
            self.assertNotIn("future==", (snapshot / "binary.txt").read_text())
            self.assertFalse((repository("runtime_legacy") / "site-packages").exists())
            watched = [
                snapshot / "python.json",
                package / "BUILD.bazel",
                binary / "BUILD.bazel",
            ]
            before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in watched]
            markers = [
                output / "external" / ("@" + p.parent.name + ".marker") for p in watched
            ]
            before_markers = [p.read_text() for p in markers]
            before_lock = (snapshot / "requirements_lock.txt").read_text()
            calls = len(counter.read_text().splitlines())
            command("query", "@runtime_legacy//:environment", "--lockfile_mode=error")
            self.assertEqual(len(counter.read_text().splitlines()), calls + 1)
            self.assertEqual(
                (snapshot / "requirements_lock.txt").read_text(), before_lock
            )
            self.maxDiff = None
            for marker, original in zip(markers, before_markers):
                self.assertEqual(marker.read_text(), original, str(marker))
            self.assertEqual(
                [(p.read_bytes(), p.stat().st_mtime_ns) for p in watched], before
            )
            try:
                command(
                    "query",
                    "@runtime_legacy//:environment",
                    "--lockfile_mode=error",
                    batch=False,
                )
                calls = counter.read_text()
                command(
                    "query",
                    "@runtime_legacy//:environment",
                    "--lockfile_mode=error",
                    batch=False,
                )
                self.assertEqual(counter.read_text(), calls)
            finally:
                subprocess.run(
                    [esp_idf_bazel(), "--output_base=" + str(output), "shutdown"],
                    cwd=root,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
            command("query", "@worker//:runtime.json", "--lockfile_mode=error")
            worker = json.loads((repository("worker") / "python.json").read_text())
            self.assertTrue(worker["execution_only"])
            self.assertEqual(worker["python_version"], "3.12")
            command("test", "//:verify_worker", "--lockfile_mode=error")
            self.assertTrue((repository("worker_future") / "site-packages/future/__init__.py").is_file())
            self.assertNotIn("future==", (repository("worker_snapshot") / "binary.txt").read_text())
            self.assertFalse(
                (repository("worker") / "environment")
                .read_text()
                .find('"execution_only": false')
                >= 0
            )
            legacy_roots = json.loads((repository("runtime_legacy") / "paths.json").read_text())
            current_roots = json.loads((repository("runtime_current") / "paths.json").read_text())
            self.assertTrue(set(legacy_roots).isdisjoint(current_roots))
            # A different output base reproduces pins and package declarations;
            # this checks identity, not an action-cache hit.
            other = Path(temporary) / "other-output"
            command(
                "query",
                "deps(@runtime_legacy//:flash)",
                "--lockfile_mode=error",
                output_base=other,
            )
            for name, relative in [
                ("runtime_legacy_snapshot", "requirements_lock.txt"),
                ("runtime_legacy_future", "BUILD.bazel"),
                ("runtime_legacy_binary", "BUILD.bazel"),
            ]:
                self.assertEqual(
                    (repository(name) / relative).read_bytes(),
                    (repository(name, other) / relative).read_bytes(),
                )
            source_marker = output / "external" / ("@" + package.name + ".marker")
            binary_marker = output / "external" / ("@" + binary.name + ".marker")
            before_source, before_binary = (
                source_marker.read_bytes(),
                binary_marker.read_bytes(),
            )
            # A deliberate edit is limited to a private output base. Binary
            # installations must not acquire a dependency on SDK build backends.
            backend = (
                repository("runtime_legacy_backend")
                / "site-packages/setuptools/__init__.py"
            )
            backend.write_text(backend.read_text() + "\n# Changed backend input.\n")
            command("query", "@runtime_legacy//:environment", "--lockfile_mode=error")
            self.assertNotEqual(source_marker.read_bytes(), before_source)
            self.assertEqual(binary_marker.read_bytes(), before_binary)
            requirements = root / "sdk_legacy/requirements.txt"
            requirements.write_text(
                requirements.read_text().replace("packaging==23.2", "packaging==25.0")
            )
            command("query", "@runtime_legacy//:environment", "--lockfile_mode=error")
            self.assertIn(
                "packaging==25.0", (snapshot / "requirements_lock.txt").read_text()
            )
            (root / "sdk_legacy/extra.txt").write_text(
                "setuptools==80.9.0\nfuture==0.0.0\n"
            )
            calls = len(counter.read_text().splitlines())
            command("query", "@runtime_current//:environment", "--lockfile_mode=error")
            self.assertEqual(len(counter.read_text().splitlines()), calls + 1)
            failed = command(
                "query",
                "@runtime_legacy//:environment",
                "--lockfile_mode=error",
                success=False,
            )
            self.assertIn(
                "ESP-IDF Python resolution failed", failed.stdout + failed.stderr
            )


if __name__ == "__main__":
    unittest.main()
