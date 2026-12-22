"""Executed Linux sandbox checks for image actions, templates and child processes."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tests.repositories.action_templates_test import ESP_IDF_BUILD, ESP_IDF_CONFIG_VALUES, ESP_IDF_DRIVER, ESP_IDF_RULES, ESP_IDF_TOOL_DRIVER
from tests.support.execution_cache import esp_idf_cached_spawn, esp_idf_execution_records
from tests.support.paths import esp_idf_bazel, esp_idf_module_root
from tests.support.network import esp_idf_network_listener, esp_idf_network_probe


class EspIdfNetworkPolicyTest(unittest.TestCase):
    def test_image_processes_are_isolated_while_bazel_can_fetch(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-network-", dir=os.environ.get("TEST_TMPDIR")) as temporary, esp_idf_network_listener() as listener:
            root = Path(temporary)
            probe = esp_idf_network_probe(listener.endpoint)
            (root / "MODULE.bazel").write_text('module(name="network_policy")\nbazel_dep(name="rules_python",version="2.5.0")\nbazel_dep(name="rules_esp_idf",version="0.0.0")\nlocal_path_override(module_name="rules_esp_idf",path='
                + json.dumps(str(esp_idf_module_root())) + ')\nregister_toolchains("//:toolchain")\n')
            (root / "fixture.bzl").write_text(ESP_IDF_RULES)
            (root / "BUILD.bazel").write_text(ESP_IDF_BUILD)
            (root / "driver.py").write_text(probe + ESP_IDF_DRIVER)
            # This runs below the template's Python entry and shell driver.
            (root / "tool_driver.py").write_text(probe + ESP_IDF_TOOL_DRIVER)
            for name, body in {"Kconfig": "# SDK\n", "requirements.txt": "", "partitions.csv": "factory,app,factory,0x10000,0x100000\n",
                               "poison.c": "#error inactive\n", "src/a.c": "int a;\n", "src/b.c": "int b;\n",
                               "independent/standalone.c": "int standalone;\n", "include/shared.h": "", "textual/value.c": ""}.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(body)
            for name in ("target-gcc", "target-g++", "target-ar"):
                path = root / name
                path.write_text('#!/bin/sh\nexec "$ESP_IDF_TEST_PYTHON" tool_driver.py ' + ("ar" if name.endswith("-ar") else "cc") + ' "$@"\n')
                path.chmod(0o755)
            profile = dict(common_components=[], default_closure=[], config_values=dict(ESP_IDF_CONFIG_VALUES), manifests={}, sdk_components={}, components={}, image=dict(arguments=[]),
                           application_settings={lang: dict(options=["-include", "$GEN/config/sdkconfig.h"], includes=[], defines=[]) for lang in ("C", "CXX")})
            model = dict(profiles={"build": profile}, components={}, profile_contexts={"build": "context"},
                         machine=dict(contexts={"context": "machine"}, toolchains={"machine": dict(target_flags=[], c_flags=[])}))
            (root / "fixture_model.json").write_text(json.dumps(model))
            command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
            try:
                options = ["build", "//:image", "--spawn_strategy=linux-sandbox", "--sandbox_default_allow_network=true", "--jobs=4",
                           "--repository_cache=" + str(root / "repository-cache"), "--repo_contents_cache=", "--disk_cache=" + str(root / "disk-cache")]
                log = root / "first.json"
                first = subprocess.run(command + options + ["--execution_log_json_file=" + str(log)], cwd=root, capture_output=True, text=True, timeout=600)
                self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
                mnemonics = {record["mnemonic"] for record in esp_idf_execution_records(log)
                             if not esp_idf_cached_spawn(record) and record.get("mnemonic", "").startswith("EspIdf")}
                expected = {"EspIdfConfigure", "EspIdfGeneratorPlan", "EspIdfGenerateSources", "EspIdfSdkSourceIndex", "EspIdfSourceIndex", "EspIdfCompilePlan", "EspIdfCompile", "EspIdfArchive", "EspIdfLinkPlan", "EspIdfLink", "EspIdfLinkOutputs", "EspIdfImage"}
                self.assertEqual(mnemonics, expected)
                # Removing just one action's restriction proves its probe
                # actually reaches the listener; each action gets its own control.
                for mnemonic in sorted(expected):
                    with self.subTest(mnemonic=mnemonic):
                        result = subprocess.run(command + options + ["--disk_cache=", "--modify_execution_info=" + mnemonic + "=-block-network"],
                                                cwd=root, capture_output=True, text=True, timeout=240)
                        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                        self.assertIn("ESP_IDF_NETWORK_POLICY_BYPASSED", result.stdout + result.stderr)
                self.assertGreaterEqual(len(listener.connections), len(expected) + 1)
            finally:
                subprocess.run(command + ["shutdown"], cwd=root, capture_output=True, timeout=90)


if __name__ == "__main__":
    unittest.main()
