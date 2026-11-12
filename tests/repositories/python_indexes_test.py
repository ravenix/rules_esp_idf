"""Local Simple-index integration for SDK-owned resolution, hashed downloads and guarded runtimes."""

import base64
import csv
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import metadata
import io
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from urllib.parse import urlsplit
import zipfile

from tests.support.paths import esp_idf_bazel, esp_idf_module_root


def esp_idf_wheel(name, version, files, requirements=(), tag="py3-none-any"):
    """Create a tiny valid fixture wheel without invoking a packaging backend."""
    files = dict(files)
    info = f"{name}-{version}.dist-info"
    files[info + "/METADATA"] = (
        f"Metadata-Version: 2.1\nName: {name.replace('_', '-')}\nVersion: {version}\n".encode()
        + "".join(f"Requires-Dist: {item}\n" for item in requirements).encode()
    )
    files[info + "/WHEEL"] = (
        f"Wheel-Version: 1.0\nRoot-Is-Purelib: {'true' if tag == 'py3-none-any' else 'false'}\nTag: {tag}\n".encode()
    )
    record = io.StringIO()
    writer = csv.writer(record, lineterminator="\n")
    for path, content in sorted(files.items()):
        digest = (
            base64.urlsafe_b64encode(hashlib.sha256(content).digest())
            .decode()
            .rstrip("=")
        )
        writer.writerow([path, "sha256=" + digest, len(content)])
    writer.writerow([info + "/RECORD", "", ""])
    files[info + "/RECORD"] = record.getvalue().encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, content in sorted(files.items()):
            archive.writestr(
                zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0)), content
            )
    return f"{name}-{version}-{tag}.whl", stream.getvalue()


class EspIdfPythonIndexesTest(unittest.TestCase):
    def test_index_switch_imports_and_guarded_runtime(self):
        # Repackage the declared test dependency, never use host-installed packages.
        packaging = metadata.distribution("packaging")
        package_files = {
            str(path): Path(packaging.locate_file(path)).read_bytes()
            for path in packaging.files
            if str(path).startswith("packaging/") and str(path).endswith(".py")
        }
        self.assertTrue(package_files)
        wheels = [
            esp_idf_wheel("packaging", packaging.version, package_files),
            esp_idf_wheel(
                "jinja2",
                "3.1.6",
                {"jinja2/__init__.py": b"# resolver fixture\n"},
                ["MarkupSafe>=2.0"],
            ),
            esp_idf_wheel(
                "markupsafe",
                "3.0.3",
                {"markupsafe/__init__.py": b"# resolver fixture\n"},
            ),
            esp_idf_wheel(
                "setuptools",
                "80.9.0",
                {"setuptools/__init__.py": b"# fixture, no source builds\n"},
            ),
            *[
                esp_idf_wheel(
                    "esp_idf_index_native",
                    "1.0",
                    {"esp_idf_index_native/fixture.so": architecture.encode()},
                    tag="cp312-cp312-manylinux_2_17_" + architecture,
                )
                for architecture in ["x86_64", "aarch64"]
            ],
            *[
                esp_idf_wheel(
                    "esp_idf_index_probe",
                    version,
                    {"esp_idf_index_probe.py": f"VERSION = '{version}'\n".encode()},
                )
                for version in ("1.0", "2.0")
            ],
        ]
        resources, requests = {}, []
        for index in ("a", "b"):
            projects = {}
            for filename, content in wheels:
                if index == "a" and filename.startswith("esp_idf_index_probe-2.0"):
                    continue
                project = filename.split("-", 1)[0].replace("_", "-")
                resources[f"/{index}/files/{filename}"] = content
                digest = hashlib.sha256(content).hexdigest()
                projects.setdefault(project, []).append(
                    f'<a href="/{index}/files/{filename}#sha256={digest}">{filename}</a>'
                )
            resources[f"/{index}/simple"] = "\n".join(
                f'<a href="/{index}/simple/{project}/">{project}</a>'
                for project in projects
            ).encode()
            for project, links in projects.items():
                resources[f"/{index}/simple/{project}"] = "\n".join(links).encode()

        class EspIdfIndexHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_resource(True)

            def do_HEAD(self):
                self.send_resource(False)

            def send_resource(self, body):
                path = urlsplit(self.path).path.rstrip("/")
                requests.append(path)
                content = resources.get(path)
                self.send_response(200 if content is not None else 404)
                self.send_header(
                    "Content-Type",
                    (
                        "application/octet-stream"
                        if path.endswith(".whl")
                        else "text/html"
                    ),
                )
                self.send_header("Content-Length", str(len(content or b"")))
                self.end_headers()
                if body:
                    self.wfile.write(content or b"")

            def log_message(self, *_arguments):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), EspIdfIndexHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory(prefix="esp-idf-index-") as temporary:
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
                # Only bootstrap registrations are needed from the dependency.
                module = rules / "MODULE.bazel"
                module.write_text(
                    module.read_text().split("idf = use_extension", 1)[0]
                    + 'tools = use_extension("//esp_idf:python_tools.bzl", "esp_idf_python_tools")\ntools.configure(host="local",interpreter="@python_3_12_host//:python",python_version="3.12")\nuse_repo(tools, "esp_python_tools")\n'
                )
                sdk = root / "sdk"
                (sdk / "tools").mkdir(parents=True)
                (sdk / "Kconfig").write_text("# SDK fixture\n")
                (sdk / "requirements.txt").write_text(
                    f"packaging=={packaging.version}\nsetuptools==80.9.0\nesp-idf-index-probe\nesp-idf-index-native==1.0\n"
                )
                (sdk / "constraints.txt").write_text("# constraints\n")
                (sdk / "tools/python_version_checker.py").write_text(
                    "import sys\nassert sys.version_info[:2] == (3, 12)\n"
                )
                (sdk / "release.json").write_text(
                    json.dumps(
                        dict(
                            schema=1,
                            series="6.1",
                            source="@@//:sdk/Kconfig",
                            requirements="@@//:sdk/requirements.txt",
                            constraints="@@//:sdk/constraints.txt",
                        )
                    )
                )
                template = """module(name="index_consumer")
bazel_dep(name="rules_esp_idf", version="0.0.0")
bazel_dep(name="rules_python", version="2.5.0")
local_path_override(module_name="rules_esp_idf", path=RULES_PATH)
python = use_extension("@rules_python//python/extensions:python.bzl", "python")
python.toolchain(python_version="3.12")
use_repo(python,"python_3_12_host")
pipelines = use_extension("@rules_esp_idf//tests/support:python_pipeline.bzl", "esp_idf_test_python")
pipelines.runtime(name="sdk_runtime", python="@python_3_12_host//:python", python_version="3.12", release="//:sdk/release.json", index_url="INDEX_URL")
pipelines.runtime(name="unused", python="@python_3_12_host//:python", python_version="3.12", release="//:sdk/release.json", index_url="http://127.0.0.1:1/unavailable")
pipelines.runtime(name="worker", release="//:sdk/release.json", execution_host="WORKER_HOST", base="@sdk_runtime//:python.json")
use_repo(pipelines, "sdk_runtime", "sdk_runtime_binding", "sdk_runtime_snapshot", "unused", "worker")
""".replace(
                    "RULES_PATH", json.dumps(str(rules))
                )
                (root / "BUILD.bazel").write_text(
                    """load("@rules_python//python:defs.bzl", "py_test")
exports_files(glob(["sdk/**"]))
py_test(name="verify", srcs=["verify.py"], main="verify.py", python_version="3.12", legacy_create_init=False,env={"PYTHONDONTWRITEBYTECODE":"1"},
    args=["$(rlocationpath @sdk_runtime_snapshot//:requirements_lock.txt)"],
    data=["@sdk_runtime_snapshot//:requirements_lock.txt"], deps=["@sdk_runtime//:flash", "@rules_python//python/runfiles"])
"""
                )
                (root / "verify.py").write_text(
                    """from pathlib import Path
import sys
from python.runfiles import runfiles
from esp_idf.private.runtime.runtime import esp_idf_check_requirements, esp_idf_check_wheel_platforms
content = Path(runfiles.Create().Rlocation(sys.argv[1])).read_text()
esp_idf_check_requirements(content, "3.12")
esp_idf_check_wheel_platforms(content)
"""
                )
                output = Path(temporary) / "output"

                def configure(index):
                    url = f"http://127.0.0.1:{server.server_port}/{index}/simple"
                    (root / "MODULE.bazel").write_text(
                        template.replace("INDEX_URL", url).replace(
                            "WORKER_HOST",
                            (
                                "linux-amd64"
                                if platform.machine() in ("aarch64", "arm64")
                                else "linux-arm64"
                            ),
                        )
                    )
                    return url

                def command(*arguments, success=True):
                    result = subprocess.run(
                        [
                            esp_idf_bazel(),
                            "--batch",
                            "--output_base=" + str(output),
                            *arguments,
                            "--noshow_progress",
                            "--repo_contents_cache=",
                            *(
                                [
                                    "--test_output=errors",
                                    "--strategy=TestRunner=standalone",
                                ]
                                if arguments[0] == "test"
                                else []
                            ),
                        ],
                        cwd=root,
                        capture_output=True,
                        text=True,
                        env=dict(
                            {
                                key: value
                                for key, value in os.environ.items()
                                if not key.startswith(("TEST_", "RUNFILES_"))
                                and key
                                not in (
                                    "XML_OUTPUT_FILE",
                                    "JAVA_RUNFILES",
                                    "PYTHON_RUNFILES",
                                )
                            },
                            USE_BAZEL_VERSION="9.3.1",
                            PIP_INDEX_URL="http://127.0.0.1:1/poison",
                            UV_DEFAULT_INDEX="http://127.0.0.1:1/poison",
                        ),
                        # A cold consumer also provisions reviewed bootstrap
                        # wheels before it can contact the fixture index.
                        timeout=1200,
                    )
                    self.assertEqual(
                        result.returncode == 0, success, result.stdout + result.stderr
                    )
                    return result

                first_index = configure("a")
                command("test", "//:verify", "--lockfile_mode=update")
                external = output / "external"
                binding = json.loads(
                    next(
                        external.glob(
                            "*+esp_idf_test_python+sdk_runtime_binding/python.json"
                        )
                    ).read_text()
                )
                snapshot = external / binding["lock"].split("//", 1)[0].removeprefix(
                    "@@"
                )
                first_lock = (snapshot / "requirements_lock.txt").read_text()
                self.assertIn("esp-idf-index-probe==1.0", first_lock)
                self.assertEqual(binding["index_url"], first_index)
                descriptor = next(
                    external.glob("*+esp_idf_test_python+sdk_runtime/runtime.json")
                )
                runtime = json.loads(descriptor.read_text())
                self.assertIn(
                    "sdk_runtime_installed//:requirements.bzl", runtime["packages"]
                )
                self.assertFalse((descriptor.parent / "site-packages").exists())
                self.assertFalse(
                    list(external.glob("*+esp_idf_test_python+unused_resolution"))
                )
                watched = [
                    snapshot / "requirements_lock.txt",
                    next(
                        external.glob(
                            "*+esp_idf_test_python+sdk_runtime_binary/BUILD.bazel"
                        )
                    ),
                ]
                before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in watched]
                marker = (
                    output / "external" / ("@" + watched[1].parent.name + ".marker")
                )
                before_marker = marker.read_text()
                requests.clear()
                command("test", "//:verify", "--lockfile_mode=error")
                self.assertIn(
                    "/a/simple/esp-idf-index-probe",
                    requests,
                    "A cached snapshot bypassed live resolution after restart",
                )
                self.assertEqual(marker.read_text(), before_marker)
                self.assertEqual(
                    [(p.read_bytes(), p.stat().st_mtime_ns) for p in watched], before
                )
                second_index = configure("b")
                requests.clear()
                command("test", "//:verify", "--lockfile_mode=update")
                self.assertIn(
                    "esp-idf-index-probe==2.0",
                    (snapshot / "requirements_lock.txt").read_text(),
                )
                self.assertEqual(
                    json.loads(descriptor.read_text())["index_url"], second_index
                )
                self.assertTrue(any(path.startswith("/b/files/") for path in requests))
                self.assertFalse(any(path.startswith("/a/") for path in requests))
                command("query", "@worker//:runtime.json", "--lockfile_mode=error")
                worker = json.loads(
                    next(
                        external.glob(
                            "*+esp_idf_test_python+worker_binding/python.json"
                        )
                    ).read_text()
                )
                self.assertEqual(worker["index_url"], second_index)
                self.assertTrue(worker["execution_only"])
                expected_architecture = (
                    "x86_64" if worker["host"] == "linux-amd64" else "aarch64"
                )
                installed = next(
                    external.glob(
                        "*+esp_idf_test_python+worker_binary/site-packages/esp_idf_index_native/fixture.so"
                    )
                )
                self.assertEqual(installed.read_text(), expected_architecture)
                self.assertNotEqual(worker["host"], worker["resolution_host"])

                configure("unavailable")
                unavailable = command(
                    "query",
                    "@sdk_runtime//:runtime.json",
                    "--lockfile_mode=update",
                    success=False,
                )
                self.assertIn(
                    "ESP-IDF Python resolution failed",
                    unavailable.stdout + unavailable.stderr,
                )

        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
