"""A first build reaches a BUILD-owned configure action with empty caches."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel, esp_idf_module_root
from tests.support.execution_cache import esp_idf_execution_records

# Origin: tests/repositories/repository_cache_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_FIXTURE = '''load("@rules_esp_idf//esp_idf:providers.bzl", "EspIdfSdkSourceInfo", "EspIdfToolsetInfo", "EspIdfConfigInfo")
load("@rules_esp_idf//esp_idf/toolchains:python_tool.bzl", "EspIdfPythonActionInfo")
def _esp_idf_sdk_impl(ctx):
    tools = EspIdfToolsetInfo(compiler=ctx.file.tool,cmake=ctx.file.tool,ninja=ctx.file.tool,files=depset([ctx.file.tool]),environment={},host="fixture",contract={})
    return [EspIdfSdkSourceInfo(root=ctx.file.root,files=depset([ctx.file.root]),identity="fixture",release="fixture"), tools]
esp_idf_fixture_sdk=rule(implementation=_esp_idf_sdk_impl,attrs={"tool":attr.label(allow_single_file=True),"root":attr.label(allow_single_file=True)})
def _esp_idf_runtime_impl(ctx):
    tool=ctx.attr.tool[EspIdfPythonActionInfo]
    tools = ctx.attr.sdk[EspIdfToolsetInfo]
    return [platform_common.ToolchainInfo(runtimes={"fixture":tool},toolsets={"fixture|"+chip:tools for chip in ["fixture","first","second"]},imports={"fixture":"fixture"},python_metadata={},host="fixture",path_separator=":")]
esp_idf_fixture_runtime=rule(implementation=_esp_idf_runtime_impl,attrs={"sdk":attr.label(default=":sdk"),"tool":attr.label(cfg="exec",providers=[EspIdfPythonActionInfo])})
'''

# Origin: tests/repositories/repository_cache_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_RUNNER = '''import json, pathlib, sys
assert sys.argv[-2] == "esp_idf_build_configure"
spec=json.loads(pathlib.Path(sys.argv[-1]).read_text())
value={"chip":spec["chip"], "project_name":spec["project_name"], "project_version":spec["project_version"], "defaults":[pathlib.Path(p).read_text() for p in spec["defaults"]]}
model=pathlib.Path(spec["model"])
model.parent.mkdir(parents=True,exist_ok=True)
model.write_text(json.dumps(value,sort_keys=True))
directory=pathlib.Path(spec["directory"])
directory.mkdir(parents=True,exist_ok=True)
(directory/"sdkconfig").write_text("CONFIG_FIXTURE=y\\n")
'''


class EspIdfRepositoryCacheTest(unittest.TestCase):
    def test_first_build_restart_and_default_changes(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-first-build-", dir=os.environ.get("TEST_TMPDIR")) as temporary:
            root = Path(temporary)
            (root / "MODULE.bazel").write_text('module(name="first_build")\nbazel_dep(name="rules_esp_idf",version="0.0.0")\nbazel_dep(name="rules_python",version="2.5.0")\nlocal_path_override(module_name="rules_esp_idf",path=' + json.dumps(str(esp_idf_module_root())) + ')\nregister_toolchains("//:runtime_toolchain")\n')
            (root / "fixture.bzl").write_text(ESP_IDF_FIXTURE)
            (root / "driver.py").write_text(ESP_IDF_RUNNER)
            (root / "requirements.txt").write_text("")
            (root / "Kconfig").write_text("# declared SDK\n")
            (root / "defaults").write_text("# first\n")
            (root / "partitions.csv").write_text("factory,app,factory,0x10000,0x100000\n")
            (root / "BUILD.bazel").write_text("""load("@rules_esp_idf//esp_idf:defs.bzl","esp_idf_config","esp_idf_image", "esp_idf_project")

load(":fixture.bzl","esp_idf_fixture_sdk","esp_idf_fixture_runtime")

load("@rules_esp_idf//esp_idf/toolchains:python_tool.bzl","esp_idf_python_action_tool")

esp_idf_fixture_sdk(name="sdk",root="Kconfig",tool="driver.py")

esp_idf_python_action_tool(name="python",main="driver.py",lock="requirements.txt",host="fixture",release="fixture",python_version="3.12")

esp_idf_fixture_runtime(name="runtime",tool=":python")

toolchain(name="runtime_toolchain",toolchain=":runtime",toolchain_type="@rules_esp_idf//esp_idf/toolchains:execution_type")

esp_idf_project(project_version="1", name="configuration_project", project_name="fixture")

esp_idf_config(name="configuration", sdk=":sdk", build_system="v2", defaults=["defaults"], project=":configuration_project")
""")
            command=[esp_idf_bazel(),"--batch","--output_base=" + str(root / "output")]
            def esp_idf_build(stage):
                log=root/(stage+".json")
                result=subprocess.run(command+["build","//:configuration","--@rules_esp_idf//:chip=fixture","--noshow_progress","--repository_cache="+str(root/"repository-cache"),"--repo_contents_cache=","--disk_cache="+str(root/"action-cache"),"--execution_log_json_file="+str(log)],cwd=root,capture_output=True,text=True,timeout=240)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                model=next((root/"bazel-out").glob("*/bin/_esp_idf_internal/configuration/model.json"))
                return model.read_bytes(), [record for record in esp_idf_execution_records(log) if record.get("mnemonic")=="EspIdfConfigure"]
            original,first=esp_idf_build("first")
            self.assertTrue(first)
            self.assertEqual(json.loads(original)["project_version"], "1")
            unchanged,repeated=esp_idf_build("unchanged")
            self.assertEqual(unchanged,original)
            self.assertTrue(not repeated or all(item.get("runner") in ("disk cache hit","remote cache hit") or item.get("remoteCacheHit") for item in repeated))
            (root/"defaults").write_text("# changed\n")
            changed,records=esp_idf_build("changed")
            self.assertNotEqual(changed,original)
            self.assertTrue(records)
            (root/"defaults").write_text("# first\n")
            restored,_=esp_idf_build("return")
            self.assertEqual(restored,original)
            build = root / "BUILD.bazel"
            original_build = build.read_text()
            build.write_text(original_build.replace('project_version="1"', 'project_version="2"'))
            versioned, records = esp_idf_build("project_version")
            self.assertEqual(json.loads(versioned)["project_version"], "2")
            self.assertTrue(records)
            build.write_text(original_build)
            # Resolve an independent configuration in two chip contexts, and
            # share the first context between distinct image owners. Probe Files
            # request configure outputs without executing link/conversion.
            with (root / "fixture.bzl").open("a") as declarations:
                declarations.write('\ndef _esp_idf_probe_impl(ctx):\n    return [DefaultInfo(files=ctx.attr.image[EspIdfConfigInfo].files)]\nesp_idf_configuration_probe=rule(implementation=_esp_idf_probe_impl,attrs={"image":attr.label(providers=[EspIdfConfigInfo])})\n')
            build = root / "BUILD.bazel"
            build.write_text(build.read_text().replace(
                '"esp_idf_fixture_runtime")', '"esp_idf_fixture_runtime", "esp_idf_configuration_probe")') + """
esp_idf_project(project_version="1", name="derived_project", project_name="fixture")

esp_idf_config(name="derived", build_system="v2", project=":derived_project", sdk=":sdk", defaults=["defaults"])

esp_idf_image(
    name = "first",
    chip = "first",
    config = ":derived",
)

esp_idf_configuration_probe(name="first_probe",image=":first")

esp_idf_image(
    name = "same",
    chip = "first",
    config = ":derived",
)

esp_idf_configuration_probe(name="same_probe",image=":same")

esp_idf_image(
    name = "other",
    chip = "second",
    config = ":derived",
)

esp_idf_configuration_probe(name="other_probe",image=":other")

filegroup(name="configurations",srcs=[":first_probe",":same_probe",":other_probe"])
""")
            log = root / "variants.json"
            result = subprocess.run(command + ["build", "//:configurations", "--execution_log_json_file=" + str(log)],
                cwd=root, capture_output=True, text=True, timeout=240)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            records = esp_idf_execution_records(log)
            self.assertEqual(sum(record.get("mnemonic") == "EspIdfConfigure" for record in records), 2)
            models = [json.loads(path.read_text()) for path in (root / "bazel-out").glob("*/bin/_esp_idf_internal/derived/model.json")]
            self.assertEqual(sorted(model["chip"] for model in models), ["first", "second"])
            self.assertTrue(all(model["defaults"] == ["# first\n"] for model in models))
            self.assertTrue(all(model["project_version"] == "1" for model in models))
            self.assertFalse(list((root/"output/external").glob("*+esp_idf+esp_idf_sources")))


if __name__ == "__main__":
    unittest.main()
