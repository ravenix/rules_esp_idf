"""Execute production action templates with a synthetic SDK and measured caching."""

import json
import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel, esp_idf_module_root
from tests.support.execution_cache import esp_idf_cached_spawn, esp_idf_execution_records

# Origin: tests/repositories/action_templates_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_CONFIG_VALUES = {"ENABLE": False, "ALLOW": False, "BLOCK": False}

# Origin: tests/repositories/action_templates_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_RULES = '''load("@rules_esp_idf//esp_idf:providers.bzl", "EspIdfSdkSourceInfo", "EspIdfToolsetInfo")
def _esp_idf_impl(ctx):
    runtime = ctx.toolchains["@rules_python//python:toolchain_type"].py3_runtime
    tools = EspIdfToolsetInfo(compiler=ctx.file.compiler,cmake=ctx.file.compiler,ninja=ctx.file.compiler,files=depset(ctx.files.tools+[runtime.interpreter],transitive=[runtime.files]),environment={"ESP_IDF_TEST_PYTHON":runtime.interpreter.path},host="linux-amd64",contract={})
    return [EspIdfSdkSourceInfo(root=ctx.file.root,files=depset(ctx.files.files),identity="fixture",release="fixture"), tools]
esp_idf_fixture_sdk=rule(implementation=_esp_idf_impl,attrs={"root":attr.label(allow_single_file=True),"compiler":attr.label(allow_single_file=True),"tools":attr.label_list(allow_files=True),"files":attr.label_list(allow_files=True)},toolchains=["@rules_python//python:toolchain_type"])
'''

# Origin: tests/repositories/action_templates_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_BUILD = """load("@rules_esp_idf//esp_idf:defs.bzl","esp_idf_component","esp_idf_dependency_group", "esp_idf_kconfig","esp_idf_config","esp_idf_image", "esp_idf_project")

load("@rules_esp_idf//esp_idf/toolchains:python_tool.bzl","esp_idf_python_action_tool")

load("@rules_esp_idf//esp_idf/private/rules:compilation_tools.bzl","esp_idf_compilation_tool")

load("@rules_esp_idf//esp_idf/toolchains:execution.bzl","esp_idf_runtime_tools","esp_idf_execution_tools")

load(":fixture.bzl","esp_idf_fixture_sdk")

esp_idf_fixture_sdk(name="sdk",root="Kconfig",compiler="target-gcc",tools=["target-gcc","target-g++","target-ar","tool_driver.py"],files=["Kconfig","fixture_model.json"])

esp_idf_python_action_tool(name="python_impl",python_version="3.12",host="linux-amd64",release="fixture",main="driver.py",lock="requirements.txt",deps=["@rules_esp_idf//esp_idf/private/runtime:tools_sources"])

esp_idf_compilation_tool(name="python",tool=":python_impl")

esp_idf_runtime_tools(name="runtime",tool=":python",host="linux-amd64",release="fixture")

esp_idf_execution_tools(name="execution",host="linux-amd64",runtimes={":runtime":"fixture"}, toolsets={":sdk":"fixture|fixture"}, imports={"fixture":"fixture"})

toolchain(name="toolchain",toolchain=":execution",toolchain_type="@rules_esp_idf//esp_idf/toolchains:execution_type")

esp_idf_component(name="poison",srcs=["poison.c"])

esp_idf_dependency_group(name="optional",kconfig_conditions=[esp_idf_kconfig.any_of([esp_idf_kconfig.equals("ENABLE",True),esp_idf_kconfig.all_of([esp_idf_kconfig.equals("ALLOW",True),esp_idf_kconfig.not_(esp_idf_kconfig.equals("BLOCK",True))])])],deps=[":poison"])

esp_idf_component(name="independent",srcs=["independent/standalone.c"])

esp_idf_component(name="app",srcs=glob(["src/**/*.c"],allow_empty=True),hdrs=glob(["include/**","textual/**"]),includes=["include"],deps=[":optional"],copts=["-DLOCAL=1"])

esp_idf_project(project_version="1", name="configuration_project", project_name="fixture", deps=[":app", ":independent"])

esp_idf_config(name="configuration", sdk=":sdk", build_system="v2", project=":configuration_project")

esp_idf_image(
    name = "image",
    config = ":configuration",
    chip = "fixture",
)
"""

# Origin: tests/repositories/action_templates_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_LEGACY_DRIVER = '''import json, pathlib, sys
from esp_idf.private.runtime import build, compilation
operation=sys.argv[2].removeprefix("esp_idf_build_")
spec=json.loads(pathlib.Path(sys.argv[3]).read_text())
if operation=="configure":
    output=pathlib.Path(spec["directory"]);output.mkdir(parents=True,exist_ok=True)
    model=json.loads(pathlib.Path("fixture_model.json").read_text())
    model["execution_roots"]={"$IDF":"", "$GEN":str(output)}
    build.esp_idf_write_json(spec["model"],model)
    (output/"config").mkdir(exist_ok=True)
    (output/"config/sdkconfig.h").write_text("#define FIXTURE " + str(model.get("configuration_value", 1)) + "\\n")
    build.esp_idf_write_json(output/"textual_inputs.json",
        {"$GEN/unused":[[],[],False]} if model.get("unrelated_metadata") else {})
elif operation=="generator":
    from esp_idf.private.runtime.producers import esp_idf_generator_action
    esp_idf_generator_action(spec,sys.argv[4])
elif operation in ("link_plan", "link_outputs"):
    from esp_idf.private.runtime.linking import esp_idf_link_plan_action, esp_idf_link_outputs_action
    {"link_plan":esp_idf_link_plan_action,"link_outputs":esp_idf_link_outputs_action}[operation](spec)
elif operation=="link":
    archives=pathlib.Path(spec["archives"])
    pathlib.Path(spec["elf"]).write_bytes(b"ELF"+b"".join(path.read_bytes() for path in sorted(archives.rglob("*.a")))+b"".join(pathlib.Path(path).read_bytes() for path in spec["index_data"].get("fragments", [])))
    pathlib.Path(spec["map"]).write_text("synthetic link map")
elif operation=="artifact":
    assert spec["operation"] == "image"
    pathlib.Path(spec["output"]).write_bytes(b"BIN"+pathlib.Path(spec["elf"]).read_bytes())
elif operation in ("unit","archive"):
    assert len(sys.argv) == 5
    spec["output"]=sys.argv[4]
    {"unit":compilation.esp_idf_unit_action,"archive":compilation.esp_idf_archive_action}[operation](spec)
elif operation=="source_index":
    from esp_idf.private.runtime.source_index import esp_idf_source_index_action
    esp_idf_source_index_action(spec)

else:
    {"generator_plan":build.esp_idf_generator_plan_action,"plan":build.esp_idf_plan_action}[operation](spec)
'''


# Keep the original JSON-only entry as an executed compatibility fixture.
# Origin: tests/repositories/action_templates_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_DRIVER = ESP_IDF_LEGACY_DRIVER.replace(
    '    spec["output"]=sys.argv[4]\n    {"unit":compilation.esp_idf_unit_action,"archive":compilation.esp_idf_archive_action}[operation](spec)',
    '    from esp_idf.private.runtime.entry import esp_idf_main\n    sys.argv.pop(1)\n    esp_idf_main()')

# Origin: tests/repositories/action_templates_test.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_TOOL_DRIVER = r'''import pathlib, re, shlex, sys, os
operation, *arguments = sys.argv[1:]
def esp_idf_expand(arguments):
    result = []
    for argument in arguments:
        if argument.startswith("@"):
            result.extend(esp_idf_expand(shlex.split(pathlib.Path(argument[1:]).read_text())))
        else:
            result.append(argument)
    return result
arguments = esp_idf_expand(arguments)
if operation == "ar":
    mode, output, *members = arguments
    assert mode == "rcsD"
    pathlib.Path(output).write_bytes(b"".join(pathlib.Path(member).read_bytes() for member in members))
else:
    source = next(value for value in arguments if not value.startswith("-") and value.endswith((".c", ".cpp", ".cc", ".cxx")))
    includes = [pathlib.Path(value[2:]) for value in arguments if value.startswith("-I")]
    definitions = {}
    for argument in arguments:
        if argument.startswith("-D"):
            key, _, value = argument[2:].partition("=")
            definitions[key] = value or "1"
    seen = set()
    def esp_idf_preprocess(filename):
        path = pathlib.Path(os.path.normpath(filename))
        if path.as_posix() in seen:
            return ""
        seen.add(path.as_posix())
        body = re.sub(r"#if\s+0\b.*?#endif", "", path.read_text(), flags=re.S)
        body = re.sub(r"/\*.*?\*/|//[^\n]*", "", body, flags=re.S)
        if "#error" in body:
            sys.exit(str(path) + ": synthetic compile failure")
        def esp_idf_include(match):
            target = next((directory / match[1] for directory in [path.parent, *includes] if (directory / match[1]).is_file()), None)
            if target is None:
                sys.exit("missing include " + match[1])
            return esp_idf_preprocess(target)
        body = re.sub(r'^\s*#include\s*"([^"\n]+)"', esp_idf_include, body, flags=re.M)
        for key, value in re.findall(r"^\s*#define\s+(\w+)\s+([^\n]+)", body, re.M):
            definitions[key] = value
        return re.sub(r"^\s*#[^\n]*", "", body, flags=re.M)
    forced = "".join(esp_idf_preprocess(arguments[i + 1]) for i, value in enumerate(arguments[:-1]) if value == "-include")
    body = forced + esp_idf_preprocess(source)
    used = set(re.findall(r"\b\w+\b", body)) & definitions.keys()
    body = re.sub(r"\b\w+\b", lambda match: definitions.get(match[0], match[0]), body).strip() + "\n"
    positions = [i for i, value in enumerate(arguments) if value == "-o"]
    output = arguments[positions[-1] + 1]
    local = next((value for value in arguments if value.startswith("-DLOCAL=")), "")
    pathlib.Path(output).write_text(body + local + "\n")
'''


class EspIdfActionTemplatesTest(unittest.TestCase):
    def test_per_source_inputs_membership_and_disk_replay(self):
        self._exercise_templates(macro_scope=False)

    def test_complete_macro_scope_and_configuration_bindings(self):
        self._exercise_templates(macro_scope=True)

    def _exercise_templates(self, macro_scope):
        directory = tempfile.TemporaryDirectory(prefix="esp-idf-action-templates-", dir=os.environ.get("TEST_TMPDIR"))
        self.addCleanup(directory.cleanup)
        temporary = directory.name
        root=Path(temporary)
        rules = root / "rules"
        shutil.copytree(esp_idf_module_root(), rules, symlinks=False,
                        ignore=shutil.ignore_patterns("bazel-*", ".git", "__pycache__"))
        (root/"MODULE.bazel").write_text('module(name="templates")\nbazel_dep(name="rules_python",version="2.5.0")\nbazel_dep(name="rules_esp_idf",version="0.0.0")\nlocal_path_override(module_name="rules_esp_idf",path='+json.dumps(str(rules))+')\nregister_toolchains("//:toolchain")\n')
        (root/"fixture.bzl").write_text(ESP_IDF_RULES)
        build_text = ESP_IDF_BUILD
        if macro_scope:
            build_text = build_text.replace('copts=["-DLOCAL=1"])', 'copts=["-DLOCAL=1"],linker_fragments=["linker/active.data"])')
        (root/"BUILD.bazel").write_text(build_text)
        (root/"driver.py").write_text(ESP_IDF_DRIVER)
        (root/"tool_driver.py").write_text(ESP_IDF_TOOL_DRIVER)
        for file,body in {"linker/active.data":"active linker fragment\n","Kconfig":"# synthetic SDK\n","requirements.txt":"","partitions.csv":"factory,app,factory,0x10000,0x100000\n","poison.c":"#error inactive branch\n",
                          "src/a.c":'#include "shared.h"\nint a=1;\n',"src/b.c":'#include "shared.h"\nint b=1;\n',"independent/standalone.c":"int independent=1;\n","include/shared.h":'#include "../textual/value.c"\n',"textual/value.c":"#define VALUE 1\n"}.items():
            path=root/file;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(body)
        if macro_scope:
            with (root/"include/shared.h").open("a") as stream:
                stream.write("\n#if 0\n#include OPTIONAL_OVERRIDE\n#endif\n")
        for name in ("target-gcc", "target-g++", "target-ar"):
            operation = "ar" if name.endswith("-ar") else "cc"
            path = root / name
            path.write_text('#!/bin/sh\nexec "$ESP_IDF_TEST_PYTHON" tool_driver.py ' + operation + ' "$@"\n')
            path.chmod(0o755)
        profile=dict(common_components=[],default_closure=[],config_values=dict(ESP_IDF_CONFIG_VALUES),manifests={},sdk_components={},components={},image=dict(arguments=[]),
                     application_settings={lang:dict(options=[],includes=[],defines=[]) for lang in ("C","CXX")})
        if macro_scope:
            profile["application_settings"] = {lang:dict(options=["-include", "$GEN/config/sdkconfig.h"], includes=[], defines=[]) for lang in ("C", "CXX")}
        model=dict(profiles={"build":profile},components={},profile_contexts={"build":"context"},machine=dict(contexts={"context":"machine"},toolchains={"machine":dict(target_flags=[],c_flags=[])}))
        (root/"fixture_model.json").write_text(json.dumps(model))
        command=[esp_idf_bazel(),"--output_base="+str(root/"output")]
        self.addCleanup(subprocess.run, command+["shutdown"], cwd=root, capture_output=True, timeout=90)
        def esp_idf_build(stage, success=True):
            log=root/(stage+".json")
            result=subprocess.run(command+["build","//:image","--output_groups=esp_idf_archives","--jobs=4","--subcommands","--disk_cache="+str(root/"cache"),"--execution_log_json_file="+str(log)],cwd=root,text=True,capture_output=True,timeout=240)
            if not success:
                self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
                return result.stderr
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            records=esp_idf_execution_records(log, fields={"mnemonic","runner","remoteCacheHit","commandArgs","inputs"})
            local=[record for record in records if not esp_idf_cached_spawn(record)]
            archive=next((root/"bazel-out").glob("*/bin/image/archives/build/*/libapp.a"))
            return local,archive.read_bytes(),result.stderr,records
        first,original,stderr,_=esp_idf_build("first")
        self.assertTrue(any(item["path"].endswith("/before.rsp") for record in first for item in record.get("inputs", [])))
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in first),3)
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfArchive" for r in first),2)
        self.assertRegex(stderr, r"ESP-IDF compile (?:@@)?//:src/a\.c")
        for record in first:
            if record.get("mnemonic") != "EspIdfCompile":
                continue
            inputs={item["path"] for item in record["inputs"]}
            recipe = next(argument for argument in record["commandArgs"] if "/compile_plan/compile/" in argument)
            identity = recipe.split("/compile_plan/compile/", 1)[1].split("/", 1)[0]
            responses = {path for path in inputs if "/compile_plan/arguments/" in path}
            self.assertEqual(len(responses), 2)
            self.assertEqual({path.rsplit("/", 1)[1] for path in responses}, {"before.rsp", "after.rsp"})
            self.assertTrue(all("/arguments/compile/" + identity + "/" in path for path in responses))
            self.assertNotIn("fixture_model.json",inputs)
            self.assertFalse(any(path.endswith("/model.json") for path in inputs))
            self.assertFalse(any(path.endswith("/textual_inputs.json") for path in inputs))
            if any(path.endswith("/src/a.c.json") for path in record["commandArgs"]):
                self.assertIn("src/a.c",inputs)
                if macro_scope:
                    self.assertIn("include/shared.h", inputs)
                    self.assertIn("textual/value.c", inputs)
                    self.assertTrue(any(path.endswith("/sdkconfig.h") for path in inputs))
                else:
                    self.assertIn("include/shared.h",inputs)
                    self.assertIn("textual/value.c",inputs)
                # A macro include retains the complete owning component scope,
                # even in an inactive branch; ordinary includes stay narrow.
                self.assertEqual("src/b.c" in inputs, macro_scope)
                self.assertNotIn("independent/standalone.c",inputs)
        # ELF selection reaches linking but not conversion. Requesting the full
        # image afterwards must reuse that link and compile/archive work.
        for stage, groups in [("elf_only", ["--output_groups=esp_idf_elf"]), ("complete_image", [])]:
            log = root / (stage + ".json")
            result = subprocess.run(command + ["build", "//:image", *groups, "--jobs=4",
                "--disk_cache=" + str(root / "cache"), "--execution_log_json_file=" + str(log)],
                cwd=root, text=True, capture_output=True, timeout=240)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            records = esp_idf_execution_records(log)
            executed = [record for record in records if not esp_idf_cached_spawn(record)]
            self.assertFalse([record for record in executed if record.get("mnemonic") in ("EspIdfCompile", "EspIdfArchive")])
            self.assertEqual(sum(record.get("mnemonic") == "EspIdfLink" for record in executed), int(stage == "elf_only"))
            self.assertEqual(sum(record.get("mnemonic") == "EspIdfImage" for record in executed), int(stage == "complete_image"))
        image = next((root / "bazel-out").glob("*/bin/image/image.bin"))
        self.assertTrue(image.read_bytes().startswith(b"BINELF"))
        if macro_scope:
            baseline_image = image.read_bytes()
            source = root / "src/a.c"
            source_body = source.read_text()
            source.write_text(source_body + "\n/* trailing comment */\n")
            comment_log = root / "comment_image.json"
            result = subprocess.run(command + ["build", "//:image", "--jobs=4",
                "--disk_cache=" + str(root / "cache"), "--execution_log_json_file=" + str(comment_log)],
                cwd=root, text=True, capture_output=True, timeout=240)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            comment_actions = [record["mnemonic"] for record in esp_idf_execution_records(comment_log, fields={"mnemonic", "runner", "remoteCacheHit"}) if not esp_idf_cached_spawn(record)]
            self.assertFalse(set(comment_actions) & {"EspIdfConfigure", "EspIdfGeneratorPlan", "EspIdfCompilePlan", "EspIdfArchive", "EspIdfLink", "EspIdfImage"})
            self.assertEqual(comment_actions.count("EspIdfCompile"), 2)
            self.assertEqual(image.read_bytes(), baseline_image)
            source.write_text(source_body)
            fragment = root / "linker/active.data"
            fragment_body = fragment.read_text()
            fragment.write_text(fragment_body + "changed link semantics\n")
            fragment_log = root / "fragment_image.json"
            result = subprocess.run(command + ["build", "//:image", "--jobs=4",
                "--disk_cache=" + str(root / "cache"), "--execution_log_json_file=" + str(fragment_log)],
                cwd=root, text=True, capture_output=True, timeout=240)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            fragment_records = [record for record in esp_idf_execution_records(fragment_log, fields={"mnemonic", "runner", "remoteCacheHit", "inputs"}) if not esp_idf_cached_spawn(record)]
            self.assertFalse([record for record in fragment_records if record.get("mnemonic") in {"EspIdfConfigure", "EspIdfGeneratorPlan", "EspIdfCompilePlan", "EspIdfCompile", "EspIdfArchive"}])
            linked = [record for record in fragment_records if record.get("mnemonic") == "EspIdfLink"]
            self.assertEqual(len(linked), 1)
            self.assertIn("linker/active.data", {item["path"] for item in linked[0]["inputs"]})
            self.assertNotEqual(image.read_bytes(), baseline_image)
            fragment.write_text(fragment_body)
        repeated,_,_,_=esp_idf_build("unchanged")
        self.assertFalse([r for r in repeated if r.get("mnemonic") in ("EspIdfCompile","EspIdfArchive")])
        if macro_scope:
            model["configuration_value"] = 2
            (root/"fixture_model.json").write_text(json.dumps(model))
            unused, unused_bytes, _, _ = esp_idf_build("unused_configuration_value")
            self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in unused), 3)
            self.assertFalse([r for r in unused if r.get("mnemonic") == "EspIdfArchive"])
            self.assertEqual(unused_bytes, original)
        # Declared inactive sources still reach planning; none enters a member recipe.
        (root / "poison.c").write_text("#error changed inactive branch\n")
        inactive, inactive_bytes, _, _ = esp_idf_build("inactive_source")
        self.assertEqual(inactive_bytes, original)
        self.assertFalse([r for r in inactive if r.get("mnemonic") in ("EspIdfCompile", "EspIdfArchive")])
        self.assertFalse([r for r in inactive if r.get("mnemonic") in ("EspIdfGeneratorPlan", "EspIdfCompilePlan")])
        # A condition edit reruns configuration without widening compiler inputs.
        condition_edit = build_text.replace('esp_idf_kconfig.equals("ENABLE",True)', 'esp_idf_kconfig.not_(esp_idf_kconfig.equals("ENABLE",False))')
        (root / "BUILD.bazel").write_text(condition_edit)
        condition_actions, condition_bytes, _, _ = esp_idf_build("condition_edit")
        self.assertEqual(condition_bytes, original)
        self.assertTrue([r for r in condition_actions if r.get("mnemonic") == "EspIdfConfigure"])
        self.assertFalse([r for r in condition_actions if r.get("mnemonic") in ("EspIdfCompile", "EspIdfArchive")])
        (root / "BUILD.bazel").write_text(build_text)
        # The same graph must actually select the branch when resolved values change.
        profile["config_values"]["ENABLE"] = True
        (root / "fixture_model.json").write_text(json.dumps(model))
        self.assertIn("poison.c: synthetic compile failure", esp_idf_build("condition_enabled", success=False))
        profile["config_values"]["ENABLE"] = False
        (root / "fixture_model.json").write_text(json.dumps(model))
        _, condition_restored, _, _ = esp_idf_build("condition_disabled")
        self.assertEqual(condition_restored, original)
        # Grouping and renaming a group preserve all member recipes and output bytes.
        grouped = build_text.replace('deps = [":app",":independent"]', 'deps = [":bundle"]') + '\nesp_idf_dependency_group(name="bundle",deps=[":app",":independent"])\n'
        (root / "BUILD.bazel").write_text(grouped)
        grouped_actions, grouped_bytes, _, _ = esp_idf_build("grouped")
        self.assertEqual(grouped_bytes, original)
        self.assertFalse([r for r in grouped_actions if r.get("mnemonic") in ("EspIdfCompile", "EspIdfArchive")])
        (root / "BUILD.bazel").write_text(grouped.replace('bundle', 'renamed_bundle'))
        renamed_actions, renamed_bytes, _, _ = esp_idf_build("group_renamed")
        self.assertEqual(renamed_bytes, original)
        self.assertFalse([r for r in renamed_actions if r.get("mnemonic") in ("EspIdfCompile", "EspIdfArchive")])
        (root / "BUILD.bazel").write_text(build_text)
        esp_idf_build("ungrouped")
        source=root/"src/a.c";body=source.read_text();source.write_text(body.replace("a=1","a=2"))
        edited,changed,_,_=esp_idf_build("source")
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in edited),2 if macro_scope else 1)
        self.assertFalse([r for r in edited if r.get("mnemonic")=="EspIdfConfigure"])
        self.assertFalse([r for r in edited if r.get("mnemonic") in ("EspIdfGeneratorPlan", "EspIdfCompilePlan")])
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfSourceIndex" for r in edited),1)
        self.assertNotEqual(changed,original)
        source.write_text(body)
        restored,returned,_,_=esp_idf_build("return")
        self.assertEqual(returned,original)
        self.assertFalse([r for r in restored if r.get("mnemonic")=="EspIdfCompile"])
        (root/"textual/value.c").write_text("#define VALUE 2\n")
        textual,_,_,_=esp_idf_build("textual")
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in textual),2)
        self.assertFalse([r for r in textual if r.get("mnemonic") in ("EspIdfGeneratorPlan", "EspIdfCompilePlan")])
        # A component's private options change its own recipes, while the
        # independent component and configuration remain reusable.
        (root/"BUILD.bazel").write_text(build_text.replace("-DLOCAL=1", "-DLOCAL=2"))
        options,_,_,_=esp_idf_build("options")
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in options),2)
        self.assertFalse([r for r in options if r.get("mnemonic")=="EspIdfConfigure"])
        self.assertFalse([r for r in options if r.get("mnemonic")=="EspIdfGeneratorPlan"])
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfArchive" for r in options),1)
        added=root/"src/new.c";added.write_text("int new_member=1;\n")
        addition,new_archive,_,_=esp_idf_build("addition")
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in addition),3 if macro_scope else 1)
        self.assertIn(b"new_member",new_archive)
        added.unlink()
        _,removed,_,_=esp_idf_build("removal")
        self.assertNotIn(b"new_member",removed)
        model["unrelated_metadata"]="not a compiler input"
        (root/"fixture_model.json").write_text(json.dumps(model))
        metadata,baseline,_,_=esp_idf_build("metadata")
        self.assertFalse([r for r in metadata if r.get("mnemonic")=="EspIdfCompile"])
        result=subprocess.run(command+["clean"],cwd=root,capture_output=True,text=True,timeout=90)
        self.assertEqual(result.returncode,0,result.stderr)
        replay,final,_,records=esp_idf_build("replay")
        self.assertEqual(final,baseline)
        self.assertFalse([r for r in replay if r.get("mnemonic") in ("EspIdfCompile","EspIdfArchive")])
        cache_hits=[r for r in records if esp_idf_cached_spawn(r)]
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in cache_hits),3)
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfArchive" for r in cache_hits),2)
        source.write_text("#error broken translation unit\n")
        failure=esp_idf_build("compiler_error", success=False)
        self.assertIn("src/a.c: synthetic compile failure",failure)
        self.assertRegex(failure, r"ESP-IDF compile (?:@@)?//:src/a\.c")
        source.write_text(body)
        recovered,recovered_archive,_,_=esp_idf_build("compiler_recovery")
        self.assertEqual(recovered_archive,baseline)
        self.assertFalse([r for r in recovered if r.get("mnemonic")=="EspIdfCompile"])
        # Header-only native components retain an empty archive and valid empty
        # object tree; expansion must not invent a compiler or a poison branch.
        for file in (root/"src").glob("*.c"):
            file.unlink()
        empty,empty_archive,_,_=esp_idf_build("header_only")
        self.assertEqual(empty_archive,b"")
        self.assertFalse([r for r in empty if r.get("mnemonic")=="EspIdfCompile"])
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfArchive" for r in empty),1)
        (root/"driver.py").write_text(ESP_IDF_LEGACY_DRIVER.replace(
            'build.esp_idf_plan_action}[operation](spec)',
            'build.esp_idf_plan_action}[operation](spec)\n    if operation == "plan":\n        import shutil\n        shutil.rmtree(pathlib.Path(spec["output"]) / "arguments")'))
        (root/"BUILD.bazel").write_text((root/"BUILD.bazel").read_text().replace('tool=":python",host=', 'tool=":python_impl",host='))
        legacy, legacy_archive, _, _ = esp_idf_build("legacy_json_entry")
        self.assertEqual(legacy_archive, empty_archive)
        self.assertEqual(sum(r.get("mnemonic")=="EspIdfCompile" for r in legacy), 1)

if __name__=="__main__":
    unittest.main()
