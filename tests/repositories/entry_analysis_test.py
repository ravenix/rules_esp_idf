"""Public BUILD declarations remain independent of SDK materialization."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel, esp_idf_module_root


class EspIdfEntryAnalysisTest(unittest.TestCase):
    def test_declarations_build_without_sdk_or_python_runtime(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-declarations-") as temporary:
            root = Path(temporary)
            (root / "MODULE.bazel").write_text('module(name="consumer")\nbazel_dep(name="rules_esp_idf",version="0.0.0")\nlocal_path_override(module_name="rules_esp_idf",path=' + json.dumps(str(esp_idf_module_root())) + ')\n')
            (root / "BUILD.bazel").write_text("""load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_import_component", "esp_idf_dependency_group", "esp_idf_kconfig", "esp_idf_project", "esp_idf_import_project")
esp_idf_import_component(name="imported",cmake_lists="CMakeLists.txt",srcs=["source.c"])

esp_idf_dependency_group(name="group",deps=[":imported"])
esp_idf_dependency_group(name="nested",deps=[":group"],kconfig_conditions=[esp_idf_kconfig.not_(esp_idf_kconfig.equals("UNKNOWN_AT_ANALYSIS",True))])
esp_idf_component(name="application",srcs=["source.c"],project_kconfigs = ["Kconfig.projbuild"],kconfig_inputs=["config/Kconfig.feature"],deps=[":nested"])
esp_idf_project(name="project",project_name="declarations",project_version="2",deps=[":application"])
esp_idf_import_project(name="imported_project",cmake_lists="project/CMakeLists.txt",srcs=["project/CMakeLists.txt"])
""")
            (root / "partitions.csv").write_text("factory,app,factory,0x10000,1M\n")
            (root / "config").mkdir()
            (root / "config/Kconfig.feature").write_text("config FEATURE\n bool\n default y\n")
            (root / "Kconfig.projbuild").write_text('rsource "config/Kconfig.feature"\n')
            (root / "source.c").write_text("void app_main(void) {}\n")
            (root / "CMakeLists.txt").write_text('idf_component_register(SRCS "source.c")\n')
            (root / "project").mkdir()
            (root / "project/CMakeLists.txt").write_text('project(arbitrary VERSION 2.3 LANGUAGES C)\n')
            (root / "idf_component.yml").write_text("dependencies: {}\n")
            result = subprocess.run([esp_idf_bazel(), "--batch", "--output_base=" + str(root / "output"), "build", "//:nested", "//:project", "//:imported_project", "--noshow_progress"], cwd=root, capture_output=True, text=True, timeout=180)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(list((root / "output/external").glob("*+esp_idf+*_sources")))
            self.assertFalse(list((root / "output/external").glob("*+esp_idf_python*")))


if __name__ == "__main__":
    unittest.main()
