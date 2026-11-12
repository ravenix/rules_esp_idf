"""A relocated contents-cache replay must preserve the hermetic host interpreter."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel


class EspIdfBazelCompatibilityTest(unittest.TestCase):
    def test_python_contents_cache_replays_after_original_output_base_is_removed(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-bazel-compatibility-") as directory:
            root = Path(directory)
            workspace = root / "workspace"
            workspace.mkdir()
            (workspace / "MODULE.bazel").write_text('''module(name="interpreter_cache_consumer")
bazel_dep(name="rules_python",version="2.5.0")
python=use_extension("@rules_python//python/extensions:python.bzl","python")
python.toolchain(python_version="3.12")
use_repo(python,py="python_3_12_host")
''')
            (workspace / "BUILD.bazel").write_text('filegroup(name="interpreter",srcs=["@py//:python"])\n')
            for name in ("first", "replay"):
                output = root / name
                command = [esp_idf_bazel(), "--batch", "--output_base=" + str(output), "build", "//:interpreter", "--repo_contents_cache=" + str(root / "contents"), "--noshow_progress"]
                result = subprocess.run(command, cwd=workspace, env=dict(os.environ), capture_output=True, text=True, timeout=240)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                if name == "first":
                    shutil.rmtree(output)


if __name__ == "__main__":
    unittest.main()
