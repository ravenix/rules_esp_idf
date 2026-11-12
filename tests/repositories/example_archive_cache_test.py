"""Independent root modules share archive bytes and replay cached repositories."""

import functools
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import threading
import unittest

from tests.support.paths import esp_idf_bazel


class EspIdfExampleArchiveCacheTest(unittest.TestCase):
    def test_download_and_contents_reuse_between_independent_projects(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-example-cache-", dir=os.environ.get("TEST_TMPDIR")) as temporary:
            root = Path(temporary)
            source = "examples/get-started/hello_world/main/source.c"
            archive = root / "source.tar.gz"
            with tarfile.open(archive, "w:gz") as stream:
                for name, value in {source: b"int example;\n", "components/partition_table/table.csv": b"factory,app,factory,,1M\n", "LICENSE": b"fixture license\n"}.items():
                    entry = tarfile.TarInfo("snapshot/" + name)
                    entry.size = len(value)
                    stream.addfile(entry, io.BytesIO(value))
            requests = []
            available = [True]

            class EspIdfArchiveHandler(SimpleHTTPRequestHandler):
                def do_GET(self):
                    requests.append(self.path)
                    if not available[0]:
                        self.send_error(503)
                        return
                    super().do_GET()

                def log_message(self, *_args):
                    pass

            server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(EspIdfArchiveHandler, directory=str(root)))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = "http://127.0.0.1:" + str(server.server_port) + "/source.tar.gz"
            checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
            overlay = 'exports_files(glob(["examples/**", "components/partition_table/*.csv", "LICENSE"]), visibility = ["//visibility:public"])\n'

            def esp_idf_build(name, *, contents, downloads):
                project = root / name
                project.mkdir()
                (project / "MODULE.bazel").write_text('module(name=' + json.dumps(name) + ')\nhttp_archive = use_repo_rule("@bazel_tools//tools/build_defs/repo:http.bzl", "http_archive")\nhttp_archive(name="esp_idf_example_sources", urls=[' + json.dumps(url) + '], sha256=' + json.dumps(checksum) + ', strip_prefix="snapshot", build_file_content=' + json.dumps(overlay) + ')\n')
                (project / "BUILD.bazel").write_text('filegroup(name="source",srcs=["@esp_idf_example_sources//:' + source + '"])\n')
                output = root / (name + "-output")
                result = subprocess.run([esp_idf_bazel(), "--batch", "--output_base=" + str(output), "build", "//:source", "--repository_cache=" + str(downloads), "--repo_contents_cache=" + str(contents) if contents else "--repo_contents_cache=", "--lockfile_mode=off", "--noshow_progress"], cwd=project, capture_output=True, text=True, timeout=180)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                external = next((output / "external").glob("*+esp_idf_example_sources"))
                self.assertEqual((external / source).read_bytes(), b"int example;\n")
                return output

            try:
                first = esp_idf_build("first", contents=None, downloads=root / "downloads")
                count = len(requests)
                self.assertEqual(count, 1)
                second = esp_idf_build("second", contents=None, downloads=root / "downloads")
                self.assertEqual(len(requests), count, "The second project downloaded an identical archive")
                producer = esp_idf_build("producer", contents=root / "contents", downloads=root / "downloads")
                for output in (first, second, producer):
                    shutil.rmtree(output)
                available[0] = False
                esp_idf_build("replay", contents=root / "contents", downloads=root / "empty-downloads")
                self.assertEqual(len(requests), count, "Contents replay attempted a download")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
