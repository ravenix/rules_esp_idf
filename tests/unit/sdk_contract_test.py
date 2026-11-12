"""SDK composition, lazy registration and operator isolation without Bazel spawns."""

import ast
import contextlib
import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

from tests.support.paths import esp_idf_module_root
from tests.unit.bindings_test import esp_idf_fail, esp_idf_function


class EspIdfLabel(str):
    @property
    def package(self):
        return self.split("//", 1)[1].split(":", 1)[0]

    @property
    def name(self):
        return self.rsplit(":", 1)[1]

    def same_package_label(self, name):
        return EspIdfLabel(self.rsplit(":", 1)[0] + ":" + name)


class EspIdfSdkContractTest(unittest.TestCase):
    def test_binary_preparation_keeps_the_worker_runtime_binding(self):
        binary, binding = Mock(), Mock()
        declare = esp_idf_function(
            "esp_idf/toolchains/python_tool.bzl", "esp_idf_python_action_tool",
            self.namespace(py_binary=binary, _esp_idf_python_action_binding=binding),
        )
        preparation = ["@platforms//os:linux", "@platforms//cpu:x86_64"]
        declare(name="worker", main="checked.py", lock="lock.txt", host="linux-arm64",
                release="sdk", python_version="3.12", preparation_constraints=preparation)
        self.assertEqual(binary.call_args.kwargs["exec_compatible_with"], preparation)
        self.assertEqual(binding.call_args.kwargs["host"], "linux-arm64")
        self.assertNotIn("preparation_constraints", binding.call_args.kwargs)
        self.assertEqual(binary.call_args.kwargs["python_version"], "3.12")
        declare(name="local", main="checked.py", lock="lock.txt", host="linux-amd64",
                release="sdk", python_version="3.12")
        self.assertEqual(binary.call_args.kwargs["exec_compatible_with"], [])

    def test_worker_source_wheels_reject_host_native_results(self):
        check = runpy.run_path(str(esp_idf_module_root() / "esp_idf/private/repositories/python_install.py"))["esp_idf_check_pure_wheel"]
        for filename, purelib, tag, payload, accepted in [
            ("example-1-py3-none-any.whl", "true", "py3-none-any", "example.py", True),
            ("example-1-cp312-cp312-linux_x86_64.whl", "false", "cp312-cp312-linux_x86_64", "example.so", False),
            ("example-1-py3-none-any.whl", "false", "py3-none-any", "example.py", False),
            ("example-1-py3-none-any.whl", "true", "cp312-cp312-linux_x86_64", "example.py", False),
            ("example-1-py3-none-any.whl", "true", "py3-none-any", "example/native.dll", False),
        ]:
            with self.subTest(filename=filename, purelib=purelib, tag=tag, payload=payload):
                stream = io.BytesIO()
                with zipfile.ZipFile(stream, "w") as archive:
                    archive.writestr("example-1.dist-info/WHEEL", f"Wheel-Version: 1.0\nRoot-Is-Purelib: {purelib}\nTag: {tag}\n")
                    archive.writestr("example/_vendor/helper-1.dist-info/WHEEL", "vendored metadata\n")
                    archive.writestr(payload, "fixture")
                with zipfile.ZipFile(stream) as archive:
                    if accepted:
                        check(filename, archive)
                    else:
                        with self.assertRaisesRegex(ValueError, "pure Python wheel"):
                            check(filename, archive)

    def namespace(self, **values):
        return dict(
            json=SimpleNamespace(decode=json.loads, encode=json.dumps, encode_indent=lambda value: json.dumps(value, indent=2)),
            Label=EspIdfLabel,
            type=lambda value: {dict: "dict", list: "list", str: "string", int: "int", bool: "bool"}.get(type(value), "other"),
            ESP_IDF_SDK_METADATA_FILE="_metadata/sdk.json",
            fail=esp_idf_fail,
            **values,
        )

    def python_namespace(self, **values):
        namespace = self.namespace(struct=SimpleNamespace, **values)
        policy = esp_idf_module_root() / "esp_idf/private/repositories/release_catalog.bzl"
        exec(compile(policy.read_text(), str(policy), "exec"), namespace)
        namespace["esp_idf_python_version"] = esp_idf_function(
            "esp_idf/private/repositories/python_inputs.bzl",
            "esp_idf_python_version", namespace,
        )
        return namespace

    def configuration(self, *tags):
        return esp_idf_function(
            "esp_idf/private/repositories/sdk_python.bzl",
            "esp_idf_sdk_python_policy", self.python_namespace(),
        )(tags)

    def module(self, root, sdks=()):
        return SimpleNamespace(is_root=root, tags=SimpleNamespace(sdk=sdks))

    def test_catalog_versions_derive_static_host_bindings_without_catalog_labels(self):
        defaults = self.configuration()
        self.assertEqual(set(defaults.interpreters), {"3.10", "3.12"})
        self.assertEqual(defaults.series, {
            "5.0": "3.10", "5.1": "3.10", "5.2": "3.10",
            "5.3": "3.12", "5.4": "3.12", "5.5": "3.12", "6.0": "3.12", "6.1": "3.12",
        })
        automatic = SimpleNamespace(python_version="3.12", python_interpreter=None)
        custom = SimpleNamespace(python_version="3.99", python_interpreter="@@custom//:python")
        selected = self.configuration(automatic, custom, automatic)
        self.assertEqual(selected.__dict__, defaults.__dict__)
        self.assertEqual(selected.interpreters["3.10"], "@python_3_10_host//:python")
        self.assertEqual(selected.interpreters["3.12"], "@python_3_12_host//:python")
        namespace = self.python_namespace()
        namespace["ESP_IDF_CONSTRAINTS"] = {}
        policy = esp_idf_function("esp_idf/private/repositories/sdk_python.bzl", "esp_idf_sdk_python_policy", namespace)
        self.assertEqual(policy([]).interpreters, {"3.12": "@python_3_12_host//:python"})
        self.assertTrue(all(not hasattr(entry, "python_interpreter") for entry in self.python_namespace()["ESP_IDF_CONSTRAINTS"].values()))

    def test_policy_rejects_incomplete_and_invalid_sdk_bindings(self):
        for version, interpreter, error in [("", "python", "requires python_version"),
                                             ("3.latest", None, "major.minor"),
                                             ("3.13", None, "statically provisioned")]:
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, error):
                self.configuration(SimpleNamespace(python_version=version, python_interpreter=interpreter))

    def selection(self, release, **values):
        outputs = {}
        configuration = self.configuration()
        attrs = dict(release="release", source=None, python_version="", interpreter=None,
                     series=configuration.series,
                     interpreters=configuration.interpreters)
        attrs.update(values)
        ctx = SimpleNamespace(attr=SimpleNamespace(**attrs), read=Mock(return_value=json.dumps(release)),
                              file=lambda name, content, **kw: outputs.update({name: content}), repo_metadata=lambda **kw: kw)
        select = esp_idf_function("esp_idf/private/repositories/sdk_python.bzl", "_esp_idf_selection_impl", self.namespace())
        select(ctx)
        ctx.read.assert_called_once_with("release")
        return outputs["selection.json"]

    def test_lazy_selection_uses_actual_series_and_explicit_version(self):
        for series in ("5.0", "5.1", "5.2"):
            self.assertEqual(json.loads(self.selection(dict(series=series))),
                             dict(python="@python_3_10_host//:python", python_version="3.10"))
        for series in ("5.3", "5.4", "5.5", "6.0", "6.1"):
            self.assertEqual(json.loads(self.selection(dict(series=series))),
                             dict(python="@python_3_12_host//:python", python_version="3.12"))
        with self.assertRaisesRegex(ValueError, "No Python version configured for SDK series 6.2"):
            self.selection(dict(series="6.2"))
        explicit = self.selection(dict(series="6.2"), python_version="3.10")
        self.assertEqual(json.loads(explicit)["python_version"], "3.10")
        selected = self.selection(dict(series="5.0"), python_version="3.12")
        self.assertEqual(json.loads(selected), dict(python="@python_3_12_host//:python", python_version="3.12"))
        with self.assertRaisesRegex(ValueError, "no host interpreter"):
            self.selection(dict(series="6.1"), python_version="3.13")

    def test_selection_keeps_only_selected_binding_in_stable_bytes(self):
        before = self.selection(dict(series="5.0"))
        bindings = self.configuration().interpreters
        bindings.update({"3.12": EspIdfLabel("@@other//:python"), "3.14": EspIdfLabel("@@unused//:python")})
        after = self.selection(dict(series="5.0"), interpreters=bindings,
                               series={"5.0": "3.10", "6.1": "3.14"})
        self.assertEqual(before, after)
        self.assertEqual(before, json.dumps(dict(python="@python_3_10_host//:python", python_version="3.10")) + "\n")
        bindings["3.10"] = EspIdfLabel("@@selected//:python")
        rebound = self.selection(dict(series="5.0"), interpreters=bindings)
        self.assertNotEqual(before, rebound)
        self.assertEqual(json.loads(rebound), dict(python="@@selected//:python", python_version="3.10"))
        direct = self.selection(dict(series="5.0"), python_version="3.10", interpreter=EspIdfLabel("@@sdk//:python"), interpreters=bindings)
        self.assertEqual(json.loads(direct), dict(python="@@sdk//:python", python_version="3.10"))
        changed = self.selection(dict(series="5.0"), python_version="3.13", interpreter=EspIdfLabel("@@explicit//:python"))
        self.assertNotEqual(before, changed)
        self.assertEqual(json.loads(changed), dict(python="@@explicit//:python", python_version="3.13"))

    def test_sdk_declaration_preserves_lazy_repository_names_and_complete_overrides(self):
        selection, pipeline = Mock(), Mock(return_value="runtime")
        namespace = self.python_namespace(_esp_idf_selection=selection, esp_idf_declare_python=pipeline)
        declare = esp_idf_function("esp_idf/private/repositories/sdk_python.bzl", "esp_idf_declare_sdk_python", namespace)
        configuration = self.configuration()
        self.assertEqual(declare("sdk_runtime", "release", "index", configuration), "runtime")
        pipeline.assert_called_once_with("sdk_runtime", "release", index_url="index", selection="@sdk_runtime_selection//:selection.json")
        self.assertEqual(selection.call_args.kwargs["name"], "sdk_runtime_selection")
        self.assertEqual(selection.call_args.kwargs["release"], "release")
        declare("sdk_runtime", "release", "index", configuration, python_version="3.13", interpreter="@@custom//:python")
        self.assertEqual(selection.call_args.kwargs["python_version"], "3.13")
        self.assertEqual(selection.call_args.kwargs["interpreter"], "@@custom//:python")
        for arguments, error in [
            (dict(interpreter="python"), "requires python_version"),
            (dict(python_version="3.latest", interpreter="python"), "major.minor"),
            (dict(python_version="3.13"), "no host interpreter"),
        ]:
            selection.reset_mock()
            pipeline.reset_mock()
            with self.subTest(arguments=arguments), self.assertRaisesRegex(ValueError, error):
                declare("sdk_runtime", "release", "index", configuration, **arguments)
            selection.assert_not_called()
            pipeline.assert_not_called()

    def test_sdk_extension_wires_catalog_and_sdk_binding_without_runtime_reads(self):
        selections = Mock()
        pipeline = Mock(side_effect=lambda name, release, **kw: SimpleNamespace(
            runtime="@" + name + "//:runtime.json", metadata="@" + name + "_binding//:python.json"))
        python = self.python_namespace(_esp_idf_selection=selections, esp_idf_declare_python=pipeline)
        declare = esp_idf_function("esp_idf/private/repositories/sdk_python.bzl", "esp_idf_declare_sdk_python", python)
        first = SimpleNamespace(name="catalog", version="6.1", source=None, constraints=None,
                                package_index="index", execution_hosts=["local"], python_version="", python_interpreter=None)
        second = SimpleNamespace(name="local", version="", source="@@source//:Kconfig", constraints="constraints",
                                 package_index="", execution_hosts=[], python_version="3.13", python_interpreter="@@local//:python")
        context = SimpleNamespace(modules=[
            self.module(False, sdks=[first]),
            self.module(True, sdks=[second]),
        ])
        sources, facade, bridge = Mock(), Mock(), Mock()
        namespace = self.namespace(
            esp_idf_sdk_python_policy=lambda tags: self.configuration(*tags),
            esp_idf_release_selection=lambda version, source, constraints: SimpleNamespace(error=None, local=bool(source), version=version),
            esp_idf_release_download=lambda version: SimpleNamespace(url="archive", integrity="hash", constraints_url="constraints-url"),
            esp_idf_live_constraints_repository=Mock(), _esp_idf_constraints=Mock(),
            _esp_idf_local_sdk=sources, esp_idf_sdk=sources, esp_idf_sdk_facade=facade,
            esp_idf_declare_sdk_python=declare, esp_idf_sdk_declarations=bridge,
            esp_idf_extension_metadata=Mock(return_value="metadata"),
        )
        extension = esp_idf_function("esp_idf/private/repositories/releases.bzl", "esp_idf_sdk_sources_impl", namespace)
        self.assertEqual(extension(context), "metadata")
        self.assertEqual([call.kwargs["name"] for call in selections.call_args_list],
                         ["catalog_runtime_selection", "local_runtime_selection"])
        first_selection, second_selection = [call.kwargs for call in selections.call_args_list]
        self.assertEqual(set(first_selection["interpreters"]), {"3.10", "3.12"})
        self.assertEqual(first_selection["python_version"], "")
        self.assertIsNone(first_selection["source"])
        self.assertEqual(second_selection["source"], second.source)
        self.assertEqual(second_selection["python_version"], "3.13")
        self.assertEqual(second_selection["interpreter"], "@@local//:python")
        self.assertEqual(pipeline.call_args_list[0].args[:2],
                         ("catalog_runtime", "@catalog//:_metadata/sdk.json"))
        self.assertEqual(pipeline.call_args_list[0].kwargs["index_url"], "index")
        self.assertEqual(facade.call_args_list[1].kwargs["python_metadata"], "@local_runtime_binding//:python.json")
        bridge.assert_called_once_with(name="esp_idf_sdks", sdks={"@catalog//:sdk": '["local"]', "@local//:sdk": '[]'})

    def test_sdk_extension_and_documentation_share_the_public_schema(self):
        root = esp_idf_module_root()
        schemas = []
        for relative in ("esp_idf/extensions.bzl", "docs/extensions.bzl"):
            extension = next(node.value for node in ast.parse((root / relative).read_text()).body
                             if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "esp_idf" for target in node.targets))
            schemas.append(next(item.value for item in extension.keywords if item.arg == "tag_classes"))
        self.assertEqual(ast.dump(schemas[0]), ast.dump(schemas[1]))

    def bridge_decoder(self):
        return esp_idf_function("esp_idf/private/repositories/sdk_declaration_schema.bzl", "esp_idf_sdk_declarations_decode", self.namespace())

    def test_bridge_is_canonical_and_rejects_ambiguous_or_extended_protocols(self):
        decode = self.bridge_decoder()
        entries = [dict(sdk="@@z//:sdk", hosts=["local", "linux-arm64"]), dict(sdk="@@a//:sdk", hosts=[])]
        before = decode(json.dumps(dict(schema=1, sdks=entries)))
        entries.reverse()
        entries[1]["hosts"].reverse()
        self.assertEqual(before, decode(json.dumps(dict(schema=1, sdks=entries))))
        self.assertEqual(before["sdks"][1]["hosts"], ["linux-arm64", "local"])
        cases = [
            (dict(schema=2, sdks=[]), "Unsupported"),
            (dict(schema=True, sdks=[]), "Unsupported"),
            (dict(schema=1, sdks=[], pins=[]), "Unsupported"),
            (dict(schema=1, sdks={}), "sdks list"),
        ]
        for item, error in [
            (dict(sdk="@@sdk//:alias", hosts=[]), "direct"),
            (dict(sdk="@@sdk//nested:sdk", hosts=[]), "direct"),
            (dict(sdk="//:sdk", hosts=[]), "direct"),
            (dict(sdk="@@sdk//:sdk", hosts="local"), "nonempty strings"),
            (dict(sdk="@@sdk//:sdk", hosts=[""]), "nonempty strings"),
            (dict(sdk="@@sdk//:sdk", hosts=[1]), "nonempty strings"),
            (dict(sdk="@@sdk//:sdk", hosts=["local", "local"]), "Duplicate"),
            (dict(sdk="@@sdk//:sdk", hosts=[], runtime="lock"), "exactly"),
        ]:
            cases.append((dict(schema=1, sdks=[item]), error))
        cases.append((dict(schema=1, sdks=[entries[0], entries[0]]), "Duplicate SDK declaration"))
        for value, error in cases:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, error):
                decode(json.dumps(value))

    def test_execution_registration_reads_only_static_registry(self):
        outputs = {}
        read = Mock(return_value=json.dumps({"linux-arm64": "@@execution//:worker"}))
        emit = esp_idf_function("esp_idf/private/repositories/execution_registration.bzl",
                               "_esp_idf_runtime_registration_impl", self.namespace(
                                   esp_idf_host_platform=lambda host: SimpleNamespace(constraints=["@@platforms//cpu:aarch64"])))
        ctx = SimpleNamespace(attr=SimpleNamespace(registry="registry"), read=read,
                              file=lambda name, content, **kw: outputs.update({name: content}), repo_metadata=lambda **kw: kw)
        emit(ctx)
        read.assert_called_once_with("registry")
        target = next(node.value for node in ast.parse(outputs["BUILD.bazel"]).body
                      if isinstance(node, ast.Expr) and getattr(node.value.func, "id", "") == "toolchain")
        values = {item.arg: ast.literal_eval(item.value) for item in target.keywords}
        self.assertEqual(values["toolchain"], "@@execution//:worker")
        self.assertEqual(values["exec_compatible_with"], ["@@platforms//cpu:aarch64"])

    def test_bootstrap_requires_a_complete_unambiguous_binding(self):
        namespace = self.namespace()
        namespace["esp_idf_python_version"] = esp_idf_function("esp_idf/private/repositories/python_inputs.bzl", "esp_idf_python_version", namespace)
        select = esp_idf_function("esp_idf/private/repositories/python_tools.bzl", "esp_idf_python_tools_interpreter", namespace)
        def module(root, python, version):
            return SimpleNamespace(is_root=root, tags=SimpleNamespace(configure=[SimpleNamespace(interpreter=python, python_version=version)]))
        dependency = module(False, "@@dependency//:python", "3.11")
        root = module(True, "@@root//:python", "3.13")
        self.assertEqual(select([dependency, root]), ("@@root//:python", "3.13"))
        self.assertEqual(select([dependency]), ("@@dependency//:python", "3.11"))
        for modules, error in [([], "unambiguous"), ([module(True, "python", "")], "together"),
                               ([dependency, module(False, "@@other//:python", "3.13")], "unambiguous")]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                select(modules)

    def test_extension_metadata_distinguishes_root_development_and_optional_imports(self):
        normal, development, transitive = [SimpleNamespace(name=name) for name in ["catalog", "development", "transitive"]]
        context = SimpleNamespace(modules=[
            SimpleNamespace(is_root=False, tags=SimpleNamespace(sources=[transitive])),
            SimpleNamespace(is_root=True, tags=SimpleNamespace(sources=[normal, development])),
        ], is_dev_dependency=lambda tag: tag is development, extension_metadata=lambda **kw: kw)
        metadata = esp_idf_function("esp_idf/private/repositories/extension_metadata.bzl", "esp_idf_extension_metadata", {})
        self.assertEqual(metadata(context, reproducible=False, tags="sources"), dict(
            reproducible=False, root_module_direct_deps=["catalog"], root_module_direct_dev_deps=["development"]))
        self.assertEqual(metadata(context, reproducible=True, optional_imports=True), dict(reproducible=True))

    def test_sdk_facade_declares_modular_tools_and_semantic_targets_without_runtime_reads(self):
        release = dict(schema=1, origin="catalog", source="@@sources//:Kconfig")
        outputs = {}
        inventory = ["Kconfig", "components/bootloader/subproject/CMakeLists.txt",
                     "components/bootloader/subproject/main/ld/fixture/memory.ld.in",
                     "components/bootloader_support/src/bootloader.c", "examples/app/main.c"]
        read = Mock(side_effect=lambda label: json.dumps(release if label == "release" else inventory))
        def component_path(*parts):
            if parts == ("components",):
                return SimpleNamespace(readdir=lambda: [SimpleNamespace(basename=name) for name in ["freertos", "unavailable"]])
            return SimpleNamespace(is_dir=True, get_child=lambda filename: SimpleNamespace(exists=parts[-1] == "freertos"))
        root = SimpleNamespace(get_child=component_path)
        context = SimpleNamespace(
            name="sdk_repo", attr=SimpleNamespace(release="release", constraints="@@constraints//:constraints.txt",
                runtime=EspIdfLabel("@@runtime//:runtime.json"), python_metadata="@@binding//:python.json"),
            path=lambda label: SimpleNamespace(dirname=root), read=read,
            file=lambda name, content, **kw: outputs.update({name:content}), repo_metadata=lambda **kw: kw)
        emit = esp_idf_function("esp_idf/private/repositories/sdk.bzl", "_esp_idf_sdk_repository_impl", self.namespace())
        emit(context)
        declarations = {}
        for node in ast.parse(outputs["BUILD.bazel"]).body:
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                values = {kw.arg:ast.literal_eval(kw.value) for kw in node.value.keywords}
                if "name" in values:
                    declarations[values["name"]] = (node.value.func.id, values)
        self.assertEqual(declarations["sdk"][0], "esp_idf_sdk_sources")
        self.assertEqual(set(declarations["sdk"][1]), {"name", "root", "files", "release"})
        self.assertEqual(set(declarations), {"sdk", "bootloader", "constraints", "_all_components", "components"})
        self.assertEqual(declarations["bootloader"], ("esp_idf_import_project", dict(
            name="bootloader", cmake_lists="@@sources//:components/bootloader/subproject/CMakeLists.txt",
            srcs=["@@sources//:" + path for path in inventory if path.startswith("components/bootloader/subproject/")])))
        component_calls = [node.value for node in ast.parse(outputs["components/BUILD.bazel"]).body
                           if isinstance(node, ast.Expr) and getattr(node.value.func, "id", "") == "esp_idf_import_component"]
        self.assertEqual(len(component_calls), 1)
        self.assertEqual({kw.arg:ast.literal_eval(kw.value) for kw in component_calls[0].keywords}, dict(
            name="freertos", component_name="freertos", sdk_identity="@@sdk_repo//:sdk"))
        self.assertEqual([call.args[0] for call in read.call_args_list], ["release", "@@sources//:source_inventory.json"])
        self.assertNotIn("sdk.json", outputs)
        self.assertNotIn("release.json", outputs)
        self.assertEqual(json.loads(outputs["_metadata/sdk.json"])["identity"], "@@sdk_repo//:sdk")
        tools = ast.parse(outputs["tools/BUILD.bazel"])
        flash = next(node.value for node in tools.body if isinstance(node, ast.Expr) and getattr(node.value.func, "id", "") == "esp_idf_flash_command")
        self.assertEqual({kw.arg:ast.literal_eval(kw.value) for kw in flash.keywords}, dict(
            name="flash", sdk="//:sdk", runtime="@@runtime//:flash_runtime", tags=["manual"]))
        self.assertFalse(any("runtime" in str(call.args[0]) for call in read.call_args_list))

    def metadata_reader(self):
        namespace = self.namespace(struct=SimpleNamespace)
        for name in ["esp_idf_sdk_metadata_label", "esp_idf_read_sdk"]:
            namespace[name] = esp_idf_function("esp_idf/private/repositories/sdk_metadata.bzl", name, namespace)
        return namespace["esp_idf_read_sdk"]

    def test_sdk_anchor_resolves_canonical_metadata_without_runtime_or_provider_reads(self):
        metadata = dict(schema=1, kind="esp_idf_sdk", identity="@@canonical+sdk//:sdk",
                        version="v6.1", series="6.1", source="@@sources//:Kconfig",
                        manifest="@@sources//:tools/tools.json", requirements="@@sources//:requirements.txt",
                        constraints="@@constraints//:file", runtime="@@runtime//:runtime.json",
                        python_metadata="@@binding//:python.json")
        read = Mock(return_value=json.dumps(metadata))
        # Label already resolves the consumer's use_repo alias to its canonical
        # repository. The adapter must never attempt to evaluate :sdk as a file.
        selected = self.metadata_reader()(SimpleNamespace(read=read), EspIdfLabel(metadata["identity"]))
        read.assert_called_once_with("@@canonical+sdk//:_metadata/sdk.json")
        self.assertEqual(selected.label, "@@canonical+sdk//:_metadata/sdk.json")
        self.assertEqual(selected.metadata, metadata)

    def test_sdk_metadata_rejects_nonanchors_wrong_schema_identity_and_incomplete_descriptors(self):
        read = Mock()
        reader = self.metadata_reader()
        ctx = SimpleNamespace(read=read)
        for label in ["@@sdk//:alias", "@@sdk//:sdk.json", "@@sdk//nested:sdk"]:
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "direct SDK repository anchor"):
                reader(ctx, EspIdfLabel(label))
        read.assert_not_called()
        for metadata, error in [
            (dict(schema=2, kind="esp_idf_sdk"), "Unsupported"),
            (dict(schema=1, kind="other"), "Unsupported"),
            (dict(schema=1, kind="esp_idf_sdk", identity="@@other//:sdk"), "identity differs"),
            (dict(schema=1, kind="esp_idf_sdk", identity="@@sdk//:sdk"), "missing version"),
        ]:
            read.return_value = json.dumps(metadata)
            with self.subTest(metadata=metadata), self.assertRaisesRegex(ValueError, error):
                reader(ctx, EspIdfLabel("@@sdk//:sdk"))

    def test_declaration_bridge_does_not_read_sdk_or_runtime_repositories(self):
        outputs = {}
        namespace = self.namespace()
        namespace["esp_idf_sdk_declarations_decode"] = self.bridge_decoder()
        namespace["_esp_idf_sdk_label"] = esp_idf_function(
            "esp_idf/private/repositories/sdk_declarations.bzl",
            "_esp_idf_sdk_label",
            namespace,
        )
        emit = esp_idf_function(
            "esp_idf/private/repositories/sdk_declarations.bzl",
            "_esp_idf_declarations_impl",
            namespace,
        )
        ctx = SimpleNamespace(
            attr=SimpleNamespace(sdks={EspIdfLabel("@@sdk//:sdk"): '["local"]'}),
            file=lambda name, content, **kw: outputs.update({name: content}),
            repo_metadata=lambda **kw: kw,
        )
        self.assertTrue(emit(ctx)["reproducible"])
        self.assertEqual(
            json.loads(outputs["sdks.json"]),
            dict(schema=1, sdks=[dict(sdk="@@sdk//:sdk", hosts=["local"])]),
        )

    def test_binding_requires_one_complete_explicit_selection(self):
        outputs = {}
        attrs = dict(
            python=EspIdfLabel("@@python//:python"), python_version="3.12",
            base=None, selection=None, execution_host="", release="sdk-release",
            _tools="tooling", runtime="internal", index_url="", lock="lock",
            resolution="resolution", environment="environment",
        )
        base = dict(schema=1, python="@@python//:python", python_version="3.12",
                    release="other-sdk", execution_only=False)
        ctx = SimpleNamespace(
            attr=SimpleNamespace(**attrs),
            read=lambda label: json.dumps(dict(schema=1, host="linux-amd64") if label == "tooling" else base),
            file=lambda name, content, **kw: outputs.update({name: content}),
            repo_metadata=lambda **kw: kw,
        )
        bind = esp_idf_function(
            "esp_idf/private/repositories/python_binding.bzl", "_esp_idf_binding_impl",
            self.namespace(esp_idf_check_host=lambda *args: None),
        )
        bind(ctx)
        self.assertEqual(json.loads(outputs["python.json"])["python_version"], "3.12")
        for changed, error in [
            (dict(python_version=""), "together"),
            (dict(selection="selection"), "exactly one"),
            (dict(execution_host="linux-arm64"), "matching base"),
            (dict(python=None, python_version="", base="base", execution_host="linux-arm64"), "matching SDK"),
        ]:
            ctx.attr = SimpleNamespace(**dict(attrs, **changed))
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, error):
                bind(ctx)

    def test_host_adapter_preserves_distinct_bazel_uv_and_wheel_names(self):
        path = esp_idf_module_root() / "esp_idf/private/repositories/host_platforms.bzl"
        namespace = self.namespace(struct=SimpleNamespace)
        exec(compile(ast.parse(path.read_text()), str(path), "exec"), namespace)
        describe = namespace["esp_idf_host_platform"]
        windows = describe("win-arm64")
        self.assertEqual(windows.python_platform, "aarch64-pc-windows-msvc")
        self.assertEqual(windows.wheel_platform, "win_arm64")
        self.assertEqual(windows.script_kind, "win-arm64")
        linux = describe("linux-arm64")
        self.assertEqual(linux.python_platform, "aarch64-manylinux_2_28")
        self.assertEqual(linux.wheel_platform, "manylinux_2_28_aarch64")
        self.assertIn("//esp_idf/constraints:glibc_2_28", linux.constraints)
        self.assertIn("manylinux2014_aarch64", linux.wheel_platforms)
        self.assertIn("manylinux1_x86_64", describe("linux-amd64").wheel_platforms)
        self.assertEqual(describe("macos-arm64").wheel_platform, "macosx_11_0_arm64")
        self.assertIn("//esp_idf/constraints:linux-armhf", describe("linux-armhf").constraints)
        self.assertIsNone(describe("linux-armel").python_platform)

    def test_cross_macos_accepts_universal_and_older_compatible_wheels(self):
        def run(ctx, metadata, arguments, paths):
            output = io.StringIO()
            with patch.object(sys, "argv", ["platform-query", arguments[2]]), contextlib.redirect_stdout(output):
                exec(arguments[1], {})
            return SimpleNamespace(stdout=output.getvalue())

        host = SimpleNamespace(os="osx", cpu="aarch64", name="macos-arm64", wheel_platforms=[])
        arguments = esp_idf_function(
            "esp_idf/private/repositories/python_process.bzl", "esp_idf_python_platform_args",
            self.namespace(
                esp_idf_host_platform=lambda name: host,
                esp_idf_python_tools=lambda ctx, names: dict(packaging="declared-packaging"),
                esp_idf_python_run=run,
            ),
        )
        metadata = dict(execution_only=True, host="macos-arm64", python_version="3.12")
        selected = arguments(None, metadata)
        self.assertIn("--platform=macosx_11_0_arm64", selected)
        self.assertIn("--platform=macosx_10_9_universal2", selected)
        host.cpu = "x86_64"
        self.assertIn("--platform=macosx_10_9_x86_64", arguments(None, metadata))
        metadata["execution_only"] = False
        self.assertEqual(arguments(None, metadata), [])

    def test_execution_registration_only_emits_declared_labels(self):
        outputs = {}
        entry = dict(
            key="sdk-a", release="@@sdk//:release.json", host="linux-amd64",
            runtime="@@worker//:runtime.json", metadata="@@binding//:python.json",
            import_runtime="@@local//:runtime.json",
            import_metadata="@@local_binding//:python.json",
        )
        ctx = SimpleNamespace(
            name="registry",
            attr=SimpleNamespace(
                runtimes={EspIdfLabel("@@worker//:runtime.json"): json.dumps(entry)},
                toolsets={EspIdfLabel("@@tools//:toolset.json"): "sdk-a|esp32c6"},
            ),
            file=lambda name, content, **kw: outputs.update({name: content}),
            repo_metadata=lambda **kw: kw,
        )
        emit = esp_idf_function(
            "esp_idf/private/repositories/execution_repositories.bzl",
            "_esp_idf_impl", self.namespace(),
        )
        emit(ctx)  # No read/path/execute methods: runtime acquisition would fail.
        tree = ast.parse(outputs["BUILD.bazel"])
        calls = [node.value for node in tree.body if isinstance(node, ast.Expr)]
        self.assertFalse(any("operator" in getattr(call.func, "id", "") for call in calls))
        self.assertIn("@@worker//:action_tools", outputs["BUILD.bazel"])
        self.assertIn("@@local_binding//:python.json", outputs["BUILD.bazel"])
        self.assertNotIn("requirements_lock.txt", outputs["BUILD.bazel"])

    def test_internal_extension_composes_workers_without_reading_runtime_locks(self):
        class EspIdfPath:
            def __init__(self, path):
                self.path = path

            @property
            def dirname(self):
                return EspIdfPath(self.path.rsplit("/", 1)[0])

            @property
            def basename(self):
                return self.path.rsplit("/", 1)[-1]

            @property
            def exists(self):
                return True

            def get_child(self, *parts):
                return EspIdfPath(self.path + "/" + "/".join(parts))

            def readdir(self):
                return [self.get_child("toolchain-esp32c6.cmake")]

            def __str__(self):
                return self.path

        declarations = dict(schema=1, sdks=[dict(sdk="@@sdk//:sdk", hosts=["local", "linux-arm64"])])
        sdk = dict(schema=1, identity="@@sdk//:sdk", source="sdk/Kconfig",
                   runtime="@@local//:runtime.json", python_metadata="@@base//:python.json")
        manifest = dict(tools=[dict(name="riscv32-esp-elf", supported_targets=["esp32c6"])])
        read = Mock(side_effect=lambda path: {
            "@esp_idf_sdks//:sdks.json": json.dumps(declarations),
            "@esp_python_tools//:resolver.json": json.dumps(dict(host="linux-amd64")),
            "@@sdk//:sdk": json.dumps(sdk),
            "sdk/tools/cmake/toolchain-esp32c6.cmake": "set(_CMAKE_TOOLCHAIN_PREFIX riscv32-esp-elf-)",
            "sdk/tools/tools.json": json.dumps(manifest),
        }[str(path)])
        worker, registry, bind = Mock(return_value=SimpleNamespace(runtime="@worker//:runtime.json", metadata="@worker_binding//:python.json")), Mock(), Mock()
        emit = esp_idf_function(
            "esp_idf/private/repositories/execution_extension.bzl",
            "_esp_idf_execution_extension_impl",
            self.namespace(
                esp_idf_sdk_declarations_decode=self.bridge_decoder(),
                esp_idf_current_host=lambda ctx, name: SimpleNamespace(name=name),
                esp_idf_declare_python=worker,
                esp_idf_read_sdk=lambda ctx, label: SimpleNamespace(label=EspIdfLabel("@@sdk//:_metadata/sdk.json"), metadata=sdk),
                esp_idf_select_toolset=lambda *args: {},
                esp_idf_bind_toolset=bind,
                esp_idf_execution_registry=registry,
                esp_idf_runtime_registration=Mock(),
                esp_idf_declare_shared=Mock(),
            ),
        )
        ctx = SimpleNamespace(read=read, path=EspIdfPath, extension_metadata=lambda **kw: kw)
        emit(ctx)
        worker.assert_called_once()
        self.assertEqual(worker.call_args.kwargs["base"], "@@base//:python.json")
        self.assertEqual(worker.call_args.kwargs["execution_host"], "linux-arm64")
        self.assertEqual(bind.call_count, 2)
        self.assertEqual(len(registry.call_args.kwargs["runtimes"]), 2)
        self.assertNotIn("operators", registry.call_args.kwargs)
        self.assertFalse(any("requirements_lock" in str(call) for call in read.call_args_list))
        declarations["sdks"][0]["hosts"] = ["local", "linux-amd64"]
        with self.assertRaisesRegex(ValueError, "Duplicate SDK execution host"):
            emit(ctx)
        declarations["sdks"][0]["hosts"] = []
        read.reset_mock()
        emit(ctx)
        self.assertEqual([str(call.args[0]) for call in read.call_args_list], ["@esp_idf_sdks//:sdks.json"])
        self.assertFalse(registry.call_args.kwargs["runtimes"])

    def test_live_constraints_have_observed_provenance_without_a_fixed_hash(self):
        outputs = {}
        download = Mock(return_value=SimpleNamespace(sha256="observed"))
        ctx = SimpleNamespace(
            attr=SimpleNamespace(url="https://example.invalid/constraints.txt"),
            download=download,
            read=lambda label: "click>=8\n",
            file=lambda name, content, **kw: outputs.update({name: content}),
            repo_metadata=lambda **kw: kw,
        )
        fetch = esp_idf_function(
            "esp_idf/private/repositories/constraints.bzl",
            "_esp_idf_live_constraints_impl", self.namespace(),
        )
        self.assertFalse(fetch(ctx)["reproducible"])
        self.assertNotIn("sha256", download.call_args.kwargs)
        self.assertNotIn("integrity", download.call_args.kwargs)
        self.assertEqual(json.loads(outputs["provenance.json"])["sha256"], "observed")
        ctx.read = lambda label: "\n"
        with self.assertRaisesRegex(ValueError, "empty"):
            fetch(ctx)

    def test_command_flags_are_cleared_at_package_and_runtime_boundaries(self):
        clear = esp_idf_function("esp_idf/private/commands/settings.bzl", "esp_idf_cleared_command_selection", dict(
            Label=str, ESP_IDF_COMMAND_PACKAGE="package", ESP_IDF_COMMAND_PORT="port"))
        self.assertEqual(clear(), dict(package="//:_unconfigured", port=""))

    def test_runtime_tool_rejects_mixed_sdk_or_execution_host(self):
        python_info, response_info = object(), object()
        tool = SimpleNamespace(host="linux-arm64", release="sdk-release")
        ctx = SimpleNamespace(attr=SimpleNamespace(
            tool={python_info: tool}, host="linux-arm64", release="sdk-release",
        ))
        bind = esp_idf_function(
            "esp_idf/toolchains/execution.bzl", "_esp_idf_runtime_impl",
            dict(EspIdfPythonActionInfo=python_info,
                 EspIdfResponseLaunchInfo=response_info,
                 EspIdfRuntimeToolsInfo=lambda **kw: kw,
                 fail=esp_idf_fail),
        )
        self.assertEqual(bind(ctx), [dict(tool=tool, host="linux-arm64")])
        for field in ["host", "release"]:
            original = getattr(tool, field)
            setattr(tool, field, "other")
            with self.assertRaisesRegex(ValueError, "selected SDK/host differ"):
                bind(ctx)
            setattr(tool, field, original)

    def test_shared_version_projection_handles_hashes_markers_and_conflicts(self):
        parsed = SimpleNamespace(
            options=[], requirements=[
                ("Package.Name", 'Package.Name[extra]==1.2 --hash=sha256:a'),
                ("other", 'other==2; sys_platform == "linux"'),
            ],
        )
        project = esp_idf_function(
            "esp_idf/private/repositories/python_requirements.bzl",
            "esp_idf_python_versions",
            dict(
                esp_idf_parse_requirements=lambda content: parsed,
                pip_utils=SimpleNamespace(normalize_name=lambda name: name.lower().replace(".", "_")),
                fail=esp_idf_fail,
            ),
        )
        self.assertEqual(project("snapshot"), {"package_name": "1.2", "other": "2"})
        parsed.requirements = [("other", "other==1"), ("other", "other==2")]
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            project("snapshot")
        parsed.requirements = [("other", "other>=1")]
        with self.assertRaisesRegex(ValueError, "exact pins"):
            project("snapshot")

    def test_bootstrap_keeps_public_metadata_dependencies_without_an_allowlist(self):
        wheel = Mock()
        declare = esp_idf_function(
            "esp_idf/private/repositories/python_packages.bzl", "esp_idf_python_package",
            dict(whl_library=wheel),
        )
        requirement = "package==1 --hash=sha256:reviewed"
        declare("esp_python_tool_package", requirement, "host-python",
                index_url="https://mirror.example/simple", environment={"PIP_CONFIG_FILE": "/dev/null"})
        arguments = wheel.call_args.kwargs
        self.assertEqual(arguments["requirement"], requirement)
        self.assertEqual(arguments["python_interpreter_target"], "host-python")
        self.assertEqual(arguments["dep_template"], "@esp_python_tool_{name}//:{target}")
        self.assertNotIn("config_load", arguments)
        self.assertNotIn("packages", arguments)
        self.assertTrue(arguments["isolated"])
        self.assertTrue(arguments["download_only"])
        self.assertIn("--require-hashes", arguments["extra_pip_args"])
        self.assertIn("--only-binary=:all:", arguments["extra_pip_args"])
        self.assertIn("--index-url=https://mirror.example/simple", arguments["extra_pip_args"])

    def test_public_consumers_do_not_register_or_select_runtimes(self):
        root = esp_idf_module_root()
        for module in (root / "examples").rglob("MODULE.bazel"):
            content = module.read_text()
            for forbidden in ["execution.bind", "esp_idf:execution.bzl", "esp_idf_toolchains", "_runtime"]:
                self.assertNotIn(forbidden, content, str(module))
        public = (root / "esp_idf/providers.bzl").read_text()
        self.assertNotIn("EspIdfFlashRuntimeInfo", public)
        root_build = ast.parse((root / "BUILD.bazel").read_text())
        for node in ast.walk(root_build):
            if isinstance(node, ast.keyword) and node.arg == "name":
                self.assertNotEqual(getattr(node.value, "value", None), "flash_runtime")


if __name__ == "__main__":
    unittest.main()
