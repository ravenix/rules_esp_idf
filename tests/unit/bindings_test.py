"""Unit checks of SDK binding boundaries, without executing Bazel actions."""

from tests.support.paths import esp_idf_module_root

import ast
import json
import posixpath
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_ROOT = esp_idf_module_root()


def esp_idf_function(file, name, namespace):
    tree = ast.parse((ESP_IDF_ROOT / file).read_text())
    node = next(
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    exec(compile(ast.Module(body=[node], type_ignores=[]), file, "exec"), namespace)
    return namespace[name]


def esp_idf_fail(message):
    raise ValueError(message)


def esp_idf_input_helpers():
    source = ESP_IDF_ROOT / "esp_idf/private/rules/component_inputs.bzl"
    namespace = dict(fail=esp_idf_fail, paths=SimpleNamespace(normalize=posixpath.normpath, join=posixpath.join))
    content = "\n".join(line for line in source.read_text().splitlines() if not line.startswith("load("))
    exec(compile(content, str(source), "exec"), namespace)
    return namespace


def esp_idf_input_file(logical, root="", repository="", generated=False, tree=False):
    return SimpleNamespace(
        path=(root + "/" if root else "") + logical,
        short_path=("../" + repository + "/" if repository else "") + logical,
        owner=SimpleNamespace(workspace_name=repository),
        extension=logical.rsplit(".", 1)[-1],
        is_source=not generated,
        is_directory=tree,
    )


class EspIdfComponentFacadeTest(unittest.TestCase):
    def test_catalog_exports_stable_identity_labels_and_a_contextual_dependency_group(self):
        context = SimpleNamespace(
            attr=SimpleNamespace(
                records=json.dumps({str(index): dict(anchor="@sources//:idf_component.yml", identity="espressif/mdns", version=version) for index, version in enumerate(("1.0.0", "2.0.0"))}),
                identities=["espressif/mdns", "espressif/freertos", "vendor/network", "local_component"],
                roots={"//app:idf_component.yml": "main"},
                release="release", runtime_key="runtime", bindings="{}", environment={}, provided={},
            ),
            file=Mock(), repo_metadata=Mock(),
        )
        generate = esp_idf_function(
            "esp_idf/private/repositories/component_catalog.bzl",
            "_esp_idf_catalog_repository_impl",
            dict(json=SimpleNamespace(decode=json.loads, encode=json.dumps), Label=str, fail=esp_idf_fail),
        )
        generate(context)
        outputs = {call.args[0]:call.args[1] for call in context.file.call_args_list}
        body = outputs["BUILD.bazel"]
        tree = ast.parse(body)
        calls = [node.value for node in tree.body if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)]
        declarations = {next(keyword.value.value for keyword in call.keywords if keyword.arg == "name"): call for call in calls if any(keyword.arg == "name" for keyword in call.keywords)}
        self.assertEqual(set(declarations), {"catalog", "_all_components", "components"})
        component_calls = [node.value for node in ast.parse(outputs["components/BUILD.bazel"]).body if isinstance(node, ast.Expr) and getattr(node.value.func, "id", "") == "esp_idf_import_component"]
        identities = {next(kw.value.value for kw in call.keywords if kw.arg == "name") for call in component_calls}
        self.assertEqual(identities, {"espressif/mdns", "espressif/freertos", "vendor/network", "local_component"})
        self.assertTrue(all(next(kw.value.value for kw in call.keywords if kw.arg == "catalog") == "//:catalog" for call in component_calls))
        self.assertEqual(declarations["components"].func.id, "esp_idf_dependency_group")
        self.assertEqual(ast.literal_eval(next(keyword.value for keyword in declarations["components"].keywords if keyword.arg == "deps")), [":_all_components"])
        self.assertNotIn('name="manifest"', body)
        self.assertTrue(all(call.func.id == "load" for call in calls[:3]))


class EspIdfComponentInputsTest(unittest.TestCase):
    def resolve(self, files, includes, attribute="includes"):
        return esp_idf_input_helpers()["esp_idf_component_includes"](
            SimpleNamespace(workspace_root="", package="app"),
            files,
            includes,
            attribute,
        )

    def test_external_plugins_and_nested_headers_need_only_logical_include(self):
        root = "examples/plugins/components/plugins"
        files = [
            esp_idf_input_file(root + "/plugins.c", "external/sdk+1", "sdk+1"),
            esp_idf_input_file(
                root + "/include/nested/api.h", "external/sdk+1", "sdk+1"
            ),
            esp_idf_input_file(root + "/include/other.h", "external/sdk+1", "sdk+1"),
        ]
        self.assertEqual(
            self.resolve(files, ["include"]), ["external/sdk+1/" + root + "/include"]
        )
        self.assertEqual(
            self.resolve(files[::-1], ["include"]), self.resolve(files, ["include"])
        )
        files[0].owner.workspace_name = "another-alias-resolves-to-same-source"
        # Only matching declared directories participate; unrelated source labels do not.
        self.assertEqual(len(self.resolve(files, ["include"])), 1)

    def test_source_and_generated_paths_share_logical_identity_and_preserve_order(self):
        source = esp_idf_input_file("app/include/api.h")
        generated = esp_idf_input_file(
            "app/include/generated.h", "bazel-out/config/bin", generated=True
        )
        self.assertEqual(
            self.resolve([generated, source], ["first", "include", "first", "last"]),
            [
                "app/first",
                "app/include",
                "bazel-out/config/bin/app/include",
                "app/last",
            ],
        )
        external = esp_idf_input_file(
            "component/include/api.h",
            "bazel-out/config/bin/external/sdk+1",
            "sdk+1",
            generated=True,
        )
        self.assertEqual(
            self.resolve([external], ["include"]),
            ["bazel-out/config/bin/external/sdk+1/component/include"],
        )

    def test_ambiguous_directories_require_longer_logical_path(self):
        files = [esp_idf_input_file(name + "/include/api.h") for name in ("a", "b")]
        with self.assertRaisesRegex(
            ValueError, "ambiguous includes.*a/include.*b/include"
        ):
            self.resolve(files, ["include"])
        with self.assertRaisesRegex(ValueError, "ambiguous local_includes"):
            self.resolve(files, ["include"], "local_includes")
        self.assertEqual(
            self.resolve(files, ["b/include", "a/include"]), ["b/include", "a/include"]
        )
        files = [
            esp_idf_input_file("a/include/api.h", "external/" + repo, repo)
            for repo in ("one", "two")
        ]
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.resolve(files, ["include"])

    def test_dot_parent_normalization_and_unmatched_paths_stay_package_relative(self):
        files = [esp_idf_input_file("external-looking/my_include/api.h")]
        self.assertEqual(
            self.resolve(files, [".", "../shared", "a/../include", "include//./"]),
            ["app", "shared", "app/include"],
        )
        self.assertEqual(self.resolve([], ["empty"]), ["app/empty"])
        tree = esp_idf_input_file("tree/include", tree=True)
        self.assertEqual(self.resolve([tree], ["include"]), ["app/include"])
        for invalid in (
            "/absolute",
            "C:/absolute",
            "a\\b",
            "$(execpath :header)",
            "../../escape",
            "bad\0path",
        ):
            with self.subTest(path=invalid), self.assertRaises(ValueError):
                self.resolve(files, [invalid])

    def test_supported_translation_units_are_shared_and_explicit(self):
        classify = esp_idf_input_helpers()["esp_idf_is_translation_unit"]
        for extension in ("c", "cc", "cpp", "cxx", "s", "S"):
            self.assertTrue(classify(esp_idf_input_file("unit." + extension)))
        for extension in ("h", "hpp", "inc", "blob", "unknown", "C"):
            self.assertFalse(classify(esp_idf_input_file("unit." + extension)))


class EspIdfEmbeddedBindingTest(unittest.TestCase):
    def function(self, name, **namespace):
        return esp_idf_function(
            "esp_idf/private/rules/embedded.bzl",
            name,
            dict(struct=SimpleNamespace, fail=esp_idf_fail, **namespace),
        )

    def test_configuration_projection_excludes_resource_nodes_and_edges(self):
        project = self.function("esp_idf_configuration_declarations")
        nodes = {
            "app": dict(
                type="component",
                deps=["sdk:public", "asset"],
                local_deps=["sdk:local", "asset"],
                srcs=["app.c"],
            ),
            "asset": dict(type="embedded", deps=[], embedded=dict(source="asset.bin")),
        }
        baseline = project(nodes, ["app", "asset"])
        self.assertEqual(baseline.roots, ["app"])
        self.assertEqual(
            baseline.nodes,
            {
                "app": dict(
                    type="component", deps=["sdk:public"], local_deps=["sdk:local"]
                )
            },
        )
        nodes["app"].update(
            hdrs=["api.h"],
            textual_inputs=["internal.blob"],
            includes=["include"],
            local_includes=["private"],
        )
        self.assertEqual(project(nodes, ["app"]).nodes, baseline.nodes)
        nodes["other"] = dict(
            type="embedded", deps=[], embedded=dict(source="other.bin")
        )
        nodes["app"]["deps"].append("other")
        self.assertEqual(project(nodes, ["app", "other"]).nodes, baseline.nodes)
        self.assertEqual(project(nodes, ["missing", "asset"]).roots, ["missing"])
        first_local = {"app": dict(type="component", deps=[])}
        before = project(first_local, ["app"]).nodes
        first_local["asset"] = nodes["asset"]
        first_local["app"]["local_deps"] = ["asset"]
        self.assertEqual(project(first_local, ["app"]).nodes, before)

    def test_declarations_are_sdk_independent_and_accept_generated_regular_files(self):
        class EspIdfLabel(str):
            name = "ca"

        declare = self.function(
            "_esp_idf_embed_impl",
            depset=list,
            EspIdfDeclarationInfo=SimpleNamespace,
            DefaultInfo=SimpleNamespace,
        )
        source = SimpleNamespace(
            path="bazel-out/generated/ca.pem", basename="ca.pem", is_directory=False
        )
        ctx = SimpleNamespace(
            label=EspIdfLabel("//:ca"),
            file=SimpleNamespace(src=source),
            attr=SimpleNamespace(
                src=SimpleNamespace(label="//:generated"), logical_name=""
            ),
        )
        graph, default = declare(ctx)
        self.assertEqual(
            graph.nodes["//:ca"]["embedded"],
            dict(source=source.path, logical_name="ca.pem", text=True),
        )
        self.assertEqual(default.files, [source])
        ctx.attr.mode = "binary"
        self.assertFalse(declare(ctx)[0].nodes["//:ca"]["embedded"]["text"])
        source.is_directory = True
        with self.assertRaisesRegex(ValueError, "regular File"):
            declare(ctx)
        source.is_directory = False
        for invalid in ["../escape", "/absolute", "C:/absolute", "a\\b"]:
            ctx.attr.logical_name = invalid
            with self.assertRaisesRegex(ValueError, "relative logical"):
                declare(ctx)

    def test_image_generation_uses_payload_only_and_preserves_unrelated_identity(self):
        def files(direct=(), transitive=()):
            values = list(direct) + [
                file for group in transitive for file in group.to_list()
            ]
            return SimpleNamespace(to_list=lambda: values)

        emit = self.function(
            "esp_idf_embedded_actions", depset=files, esp_idf_build_action=Mock()
        )
        record = emit.__globals__["esp_idf_build_action"]
        ctx = SimpleNamespace(
            label=SimpleNamespace(name="image"),
            actions=SimpleNamespace(
                declare_file=lambda path: SimpleNamespace(path=path)
            ),
        )
        first = SimpleNamespace(path="data/a.bin")
        second = SimpleNamespace(path="data/b.bin")
        nodes = {
            "//:first": dict(
                type="embedded",
                name="first",
                deps=[],
                embedded=dict(source=first.path, logical_name="a.bin", text=False),
            )
        }
        baseline = emit(ctx, "worker-configuration", nodes, [files([first])])
        action = record.call_args
        self.assertEqual(action.args[1:3], ("worker-configuration", "embed"))
        self.assertEqual(action.args[4], [first])
        self.assertEqual(action.args[6], "EspIdfEmbedData")
        self.assertNotIn("srcs", nodes["//:first"])
        nodes["//:second"] = dict(
            type="embedded",
            name="second",
            deps=[],
            embedded=dict(source=second.path, logical_name="b.bin", text=True),
        )
        expanded = emit(ctx, "worker-configuration", nodes, [files([second, first])])
        self.assertEqual(
            expanded.nodes["//:first"]["srcs"], baseline.nodes["//:first"]["srcs"]
        )
        self.assertEqual(len(expanded.files.to_list()), 2)


class EspIdfBuildActionBindingTest(unittest.TestCase):
    def context(self):
        def declare(path):
            return SimpleNamespace(path=path)

        runtime = SimpleNamespace(
            executable="python-binary",
            arguments=["lock", "3.12"],
            lock=SimpleNamespace(path="lock"),
            files="runtime-files",
        )
        tools = SimpleNamespace(
            compiler=SimpleNamespace(path="gcc"),
            cmake=SimpleNamespace(path="cmake"),
            ninja=SimpleNamespace(path="ninja"),
            environment={},
            files="tool-files",
        )
        ctx = SimpleNamespace(
            label=SimpleNamespace(name="image"),
            toolchains={
                "execution": SimpleNamespace(
                    runtimes={"sdk": runtime}, host="worker", path_separator=":"
                )
            },
            actions=SimpleNamespace(
                declare_file=Mock(side_effect=declare), write=Mock(), run=Mock()
            ),
        )
        configuration = SimpleNamespace(
            sdk=SimpleNamespace(
                runtime_key="sdk",
                tools={"worker": tools},
                root=SimpleNamespace(dirname="sdk"),
            )
        )
        function = esp_idf_function(
            "esp_idf/private/rules/actions.bzl",
            "esp_idf_build_action",
            dict(
                fail=esp_idf_fail,
                ESP_IDF_EXECUTION_TYPE="execution",
                ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS={"block-network": ""},
                json=SimpleNamespace(encode=json.dumps),
                depset=lambda direct, transitive: (direct, transitive),
            ),
        )
        return ctx, configuration, function

    def test_requests_use_unique_internal_paths_for_regular_and_tree_outputs(self):
        ctx, configuration, action = self.context()
        for name in (
            "image/embedded/a.S",
            "image/embedded/b.S",
            "image/generated_sources",
        ):
            primary = SimpleNamespace(
                path=name,
                basename=name.rsplit("/", 1)[1],
                is_directory=name.endswith("generated_sources"),
            )
            action(
                ctx,
                configuration,
                "embed",
                {},
                [],
                [primary, "secondary"],
                "EspIdfStage",
            )
            request = ctx.actions.write.call_args.args[0]
            self.assertEqual(request.path, "_esp_idf_internal/image/requests/embed/" + name + ".json")
            self.assertEqual(
                ctx.actions.run.call_args.kwargs["arguments"][-1], request.path
            )
            self.assertEqual(
                ctx.actions.run.call_args.kwargs["outputs"], [primary, "secondary"]
            )
            self.assertEqual(
                ctx.actions.run.call_args.kwargs["execution_requirements"],
                {"block-network": ""},
            )
        self.assertEqual(
            len({call.args[0].path for call in ctx.actions.write.call_args_list}), 3
        )

    def test_missing_primary_output_fails_before_registering_actions(self):
        ctx, configuration, action = self.context()
        with self.assertRaisesRegex(ValueError, "primary output"):
            action(ctx, configuration, "embed", {}, [], [], "EspIdfStage")
        ctx.actions.write.assert_not_called()
        ctx.actions.run.assert_not_called()


class EspIdfLocalInterfaceBindingTest(unittest.TestCase):
    def test_only_typed_manifests_enter_configuration_inputs(self):
        bind = esp_idf_function(
            "esp_idf/private/rules/config.bzl", "_esp_idf_manifest_inputs", {}
        )
        manifest = SimpleNamespace(path="component/idf_component.yml")
        resource = SimpleNamespace(path="assets/idf_component.yml")
        declarations = SimpleNamespace(
            manifests={"declared": dict(path=manifest.path)},
            files=SimpleNamespace(to_list=lambda: [resource, manifest]),
        )
        self.assertEqual(bind(declarations), [manifest])

    def test_local_include_attributes_do_not_become_public_headers_or_roots(self):
        collect = Mock(return_value="declaration")
        declare = esp_idf_function(
            "esp_idf/private/rules/components.bzl",
            "_esp_idf_component_impl",
            dict(_esp_idf_declaration=collect, **esp_idf_input_helpers()),
        )
        public = esp_idf_input_file("pkg/api/public.c")
        local = esp_idf_input_file("pkg/generated/detail.h")
        source = esp_idf_input_file("pkg/main.c")
        ctx = SimpleNamespace(
            label=SimpleNamespace(workspace_root="", package="pkg", name="app"),
            files=SimpleNamespace(
                srcs=[source, local],
                hdrs=[public],
                linker_fragments=[],
                kconfig_inputs=[],
                kconfigs=[],
                project_kconfigs=[],
            ),
            file=SimpleNamespace(),
            attr=SimpleNamespace(
                component_name="",
                includes=["api"],
                local_includes=["generated"],
                defines=[],
                local_defines=[],
                copts=[],
                cxx_standard=0,
                alwayslink=False,
            ),
        )
        self.assertEqual(declare(ctx), "declaration")
        node = collect.call_args.args[1]
        self.assertEqual(node["includes"], ["pkg/api"])
        self.assertEqual(node["hdrs"], [public.path])
        self.assertEqual(node["local_includes"], ["pkg/generated"])
        self.assertEqual(node["textual_inputs"], [local.path])
        self.assertEqual(node["srcs"], [source.path])

    def test_catalog_manifest_scope_follows_its_dependency_edge(self):
        def files(direct=(), transitive=()):
            return SimpleNamespace(to_list=lambda: list(direct) + [file for group in transitive for file in group.to_list()])
        class EspIdfProvider(str):
            def __call__(self, **kwargs):
                return SimpleNamespace(**kwargs)
        provider = EspIdfProvider("declaration")
        class EspIdfTarget(dict):
            def __init__(self, label):
                self.label = label
                super().__init__({provider: SimpleNamespace(roots=[label], nodes={label: dict(type="import", manifests=[label])}, manifests={label: dict(path=label+".yml")}, imports={}, files=files())})
        declare = esp_idf_function(
            "esp_idf/private/rules/declarations.bzl", "esp_idf_declaration",
            dict(EspIdfImportInfo="import", EspIdfDeclarationInfo=provider, DefaultInfo=SimpleNamespace, depset=files, fail=esp_idf_fail,
                esp_idf_merge_declarations=esp_idf_function("esp_idf/private/rules/declarations.bzl", "esp_idf_merge_declarations", dict(fail=esp_idf_fail))),
        )
        ctx = SimpleNamespace(label="app", attr=SimpleNamespace(deps=[EspIdfTarget("public")], local_deps=[EspIdfTarget("local")]), files=SimpleNamespace(srcs=[], hdrs=[]))
        result = declare(ctx, dict(type="component", name="owner"))[0]
        self.assertEqual(result.nodes["app"]["deps"], ["public"])
        self.assertEqual(result.nodes["app"]["local_deps"], ["local"])
        self.assertEqual(set(result.manifests), {"public", "local"})


class EspIdfCmakeResourcesTest(unittest.TestCase):
    def resource(self, path, repository="", generated=False):
        class EspIdfFile(SimpleNamespace):
            __hash__ = object.__hash__
            def __eq__(self, other):
                return self is other
        return EspIdfFile(short_path=("../"+repository+"/" if repository else "")+path,
            path=("external/"+repository+"/" if repository else "bazel-out/bin/" if generated else "")+path,
            owner=SimpleNamespace(workspace_name=repository), is_directory=False)

    def bind(self, files, project=None):
        class EspIdfTarget(dict):
            label="//app:resources"
        target=EspIdfTarget(default=SimpleNamespace(files=SimpleNamespace(to_list=lambda: files)))
        function=esp_idf_function("esp_idf/private/rules/component_inputs.bzl", "esp_idf_cmake_resources",
            dict(DefaultInfo="default", struct=SimpleNamespace, fail=esp_idf_fail))
        return function(SimpleNamespace(workspace_name="", package="app"), [target], project)

    def test_paths_preserve_subdirectories_repositories_and_generated_outputs(self):
        local=self.resource("app/layout/table.csv")
        external=self.resource("sdk/layout/table.csv", "vendor")
        generated=self.resource("app/slots/partitions.csv", generated=True)
        result=self.bind([local, external, generated, local])
        self.assertEqual([result[file].path for file in (local, external, generated)], ["layout/table.csv", "sdk/layout/table.csv", "slots/partitions.csv"])
        self.assertEqual(len(result), 3)
        self.assertTrue(result[external].label)

    def test_project_anchor_and_duplicate_files_preserve_identity(self):
        external=self.resource("examples/project/layout/table.csv", "vendor")
        project=SimpleNamespace(root=SimpleNamespace(dirname="external/vendor/examples/project"))
        base=self.bind([external], project=project)
        self.assertEqual(base[external].path, "layout/table.csv")
        self.assertEqual(self.bind([external, external], project=project), base)

    def test_conflicting_paths_and_tree_inputs_fail(self):
        first=self.resource("app/layout/table.csv")
        second=self.resource("layout/table.csv", "foreign")
        with self.assertRaisesRegex(ValueError, "Conflicting CMake resource path"):
            self.bind([first, second])
        first.is_directory=True
        with self.assertRaisesRegex(ValueError, "regular Files"):
            self.bind([first])


def esp_idf_host_platform(name):
    namespace = dict(Label=str, struct=SimpleNamespace, fail=esp_idf_fail)
    tree = ast.parse(
        (ESP_IDF_ROOT / "esp_idf/private/repositories/host_platforms.bzl").read_text()
    )
    nodes = [
        node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.Assign))
    ]
    exec(
        compile(
            ast.Module(body=nodes, type_ignores=[]),
            "esp_idf/private/repositories/host_platforms.bzl",
            "exec",
        ),
        namespace,
    )
    return namespace["esp_idf_host_platform"](name)


class EspIdfSourceRegistrationTest(unittest.TestCase):
    def test_source_sharing_is_independent_of_sdk_and_anchor_basename(self):
        declare = Mock()
        shared = {}
        register = esp_idf_function(
            "esp_idf/private/repositories/component_sources.bzl",
            "esp_idf_component_source",
            dict(
                esp_idf_source_repository=declare,
                struct=SimpleNamespace,
                fail=esp_idf_fail,
            ),
        )
        first = register("@@consumer//pkg:component/idf_component.yml", shared)
        second = register("@@consumer//pkg:component/CMakeLists.txt", shared)
        self.assertEqual(first.label.rsplit(":", 1)[0], second.label.rsplit(":", 1)[0])
        self.assertTrue(first.label.endswith(":idf_component.yml"))
        self.assertTrue(second.label.endswith(":CMakeLists.txt"))
        self.assertEqual(declare.call_count, 1)
        origins = {}
        record = esp_idf_function(
            "esp_idf/private/repositories/component_sources.bzl",
            "esp_idf_record_source_origin",
            {},
        )
        record(origins, first, "$COMPONENT_a")
        record(origins, first, "$COMPONENT_b")
        self.assertEqual(
            [value["token"] for value in origins[first.origin]],
            ["$COMPONENT_a", "$COMPONENT_b"],
        )


class EspIdfFlashBindingTest(unittest.TestCase):
    def context(self, suffix="", **runtime_values):
        self.provider = object()
        self.written, self.symlink = Mock(), Mock()
        runtime = SimpleNamespace(
            executable=SimpleNamespace(basename="flash_driver" + suffix),
            runfiles=object(),
            release="release-a",
            python_metadata="python-a",
            lock_runfile="runtime/requirements_lock.txt",
            python_version="3.12",
            environment={"SDK_ENV": "selected"},
            inherited_environment=["TERM", "RULES_ESP_IDF_FLASH_BINDING", "RULES_ESP_IDF_FLASH_PORT"],
            bootstrap=None,
        )
        runtime.__dict__.update(runtime_values)
        self.runtime = runtime
        package = SimpleNamespace(
            flasher_args=SimpleNamespace(
                short_path="../consumer/package/flasher_args.json"
            ),
            files=["app.bin"],
            release="release-a",
            python_metadata="python-a",
            sdk_identity="instance",
        )
        self.merged = Mock(return_value="merged-runfiles")
        self.runfiles = Mock(return_value=SimpleNamespace(merge=self.merged))
        return SimpleNamespace(
            attr=SimpleNamespace(
                encrypted=False, package={self.provider: package}, sdk={self.provider: SimpleNamespace(identity="instance", release="release-a")}, runtime={self.provider:runtime}, port={self.provider: SimpleNamespace(value="fixture")}
            ),
            workspace_name="workspace",
            label=SimpleNamespace(name="flash"),
            actions=SimpleNamespace(
                declare_file=lambda name: SimpleNamespace(short_path=name),
                write=self.written,
                symlink=self.symlink,
            ),
            runfiles=self.runfiles,
        )

    def invoke(self, ctx):
        namespace = dict(
            EspIdfPackageInfo=self.provider,
            EspIdfSdkSourceInfo=self.provider,
            EspIdfFlashRuntimeInfo=self.provider,
            EspIdfCommandPortInfo=self.provider,
            DefaultInfo=lambda **kwargs: kwargs,
            RunEnvironmentInfo=lambda **kwargs: kwargs,
            depset=list,
            fail=esp_idf_fail,
            json=SimpleNamespace(encode=json.dumps),
        )
        namespace["struct"] = SimpleNamespace
        for name in ["esp_idf_command_runfile", "esp_idf_command_executable", "esp_idf_command_environment"]:
            namespace[name] = esp_idf_function("esp_idf/private/commands/common.bzl", name, namespace)
        return esp_idf_function(
            "esp_idf/private/commands/flash.bzl", "_esp_idf_flash_command_impl", namespace
        )(ctx)

    def test_flash_inherits_runtime_and_keeps_package_files_separate(self):
        ctx = self.context()
        result, environment = self.invoke(ctx)
        binding = json.loads(self.written.call_args.args[1])
        self.assertEqual(
            binding,
            dict(
                schema=1,
                manifest="consumer/package/flasher_args.json",
                lock_runfile="runtime/requirements_lock.txt",
                python_version="3.12",
            ),
        )
        self.assertEqual(self.symlink.call_args.kwargs["output"].short_path, "flash")
        self.assertIs(
            self.symlink.call_args.kwargs["target_file"],
            self.runtime.executable,
        )
        self.assertTrue(self.symlink.call_args.kwargs["is_executable"])
        self.assertEqual(result["executable"].short_path, "flash")
        self.assertEqual(result["runfiles"], "merged-runfiles")
        self.assertEqual(
            self.runfiles.call_args.kwargs["transitive_files"], ["app.bin"]
        )
        self.assertEqual(
            self.runfiles.call_args.kwargs["files"][0].short_path, "flash.json"
        )
        self.assertEqual(
            environment["environment"],
            {
                "SDK_ENV": "selected",
                "RULES_ESP_IDF_FLASH_BINDING": "workspace/flash.json",
                "RULES_ESP_IDF_FLASH_PORT": "fixture",
            },
        )
        self.assertEqual(environment["inherited_environment"], ["TERM"])
        self.merged.assert_called_once_with(
            self.runtime.runfiles
        )

    def test_windows_keeps_the_sdk_launcher_extension(self):
        companion = object()
        result = self.invoke(self.context(suffix=".exe", bootstrap=companion))[0]
        self.assertEqual(result["executable"].short_path, "flash.exe")
        self.assertEqual(self.symlink.call_count, 2)
        self.assertIs(self.symlink.call_args.kwargs["target_file"], companion)
        self.assertEqual(self.symlink.call_args.kwargs["output"].short_path, "flash")
        self.assertEqual(
            [file.short_path for file in result["files"]],
            ["flash.exe", "flash", "flash.json"],
        )

    def test_package_without_metadata_or_runtime_is_rejected_before_actions(self):
        for field in ("flasher_args",):
            ctx = self.context()
            setattr(ctx.attr.package[self.provider], field, None)
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "prepared package"),
            ):
                self.invoke(ctx)
            self.written.assert_not_called()
            self.symlink.assert_not_called()

    def test_release_and_snapshot_mismatches_are_rejected_before_actions(self):
        for field in ("release", "python_metadata"):
            ctx = self.context(**{field: "other"})
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "another SDK release"),
            ):
                self.invoke(ctx)
            self.written.assert_not_called()

    def test_different_sdk_with_equal_release_is_rejected_before_actions(self):
        ctx = self.context()
        ctx.attr.sdk[self.provider].identity = "another-instance"
        with self.assertRaisesRegex(ValueError, "different SDKs"):
            self.invoke(ctx)
        self.written.assert_not_called()
        self.symlink.assert_not_called()

    def test_operator_transition_is_independent_of_image_and_worker(self):
        namespace = dict(
            Label=str,
            _ESP_IDF_ACTIVE_CONTEXT="context",
            _ESP_IDF_PYTHON_VERSION="python",
            _ESP_IDF_BUILD_PYTHON_ZIP="zip",
            _ESP_IDF_NATIVE_ZIP=["native_zip"],
            ESP_IDF_MACHINE_FLAGS="machine",
            ESP_IDF_C_FLAGS="c",
            ESP_IDF_LIBC="libc",
        )
        namespace["esp_idf_cleared_command_selection"] = lambda: {"command_package": "unset", "command_port": ""}
        namespace["esp_idf_cleared_request"] = lambda: {
            "application": "unset",
            "request": False,
            "testonly": False,
        }
        transition = esp_idf_function(
            "esp_idf/private/rules/flash_runtime.bzl",
            "_esp_idf_operator_transition_impl",
            namespace,
        )
        expected = {
            "//command_line_option:platforms": [
                "//esp_idf/toolchains:operator"
            ],
            "context": "//:_unconfigured",
            "python": "3.12",
            "machine": [],
            "c": [],
            "libc": "",
            "zip": False,
            "native_zip": "false",
            "application": "unset",
            "request": False,
            "testonly": False,
            "command_package": "unset",
            "command_port": "",
        }
        for settings in (
            {},
            {
                "//command_line_option:platforms": ["foreign-worker"],
                "context": "ota",
                "machine": ["-march=esp"],
            },
        ):
            self.assertEqual(
                transition(
                    settings, SimpleNamespace(host="linux-amd64", python_version="3.12")
                ),
                expected,
            )


class EspIdfOperatorRuntimeTest(unittest.TestCase):
    def test_windows_companion_and_complete_runfiles_and_environment_are_forwarded(
        self,
    ):
        default, environment = object(), object()
        executable = SimpleNamespace(
            path="bin/runtime/driver.exe", basename="driver.exe"
        )
        bootstrap = SimpleNamespace(path="bin/runtime/driver")
        binary = SimpleNamespace(
            files_to_run=SimpleNamespace(executable=executable),
            files=SimpleNamespace(
                to_list=lambda: [
                    executable,
                    SimpleNamespace(path="elsewhere/driver"),
                    bootstrap,
                ]
            ),
            default_runfiles="default-runfiles",
            data_runfiles="data-runfiles",
        )
        runfiles = Mock()
        runfiles.merge.return_value = runfiles
        ctx = SimpleNamespace(
            attr=SimpleNamespace(
                binary={
                    default: binary,
                    environment: SimpleNamespace(
                        environment={"SDK_ENV": "value"}, inherited_environment=["TERM"]
                    ),
                },
                release="release",
                python_metadata="snapshot",
                host="win64",
                python_version="3.12",
                lock_runfile="runtime/lock.txt",
            ),
            runfiles=Mock(return_value=runfiles),
        )
        impl = esp_idf_function(
            "esp_idf/private/rules/flash_runtime.bzl",
            "_esp_idf_impl",
            dict(
                DefaultInfo=default,
                RunEnvironmentInfo=environment,
                EspIdfFlashRuntimeInfo=lambda **kwargs: kwargs,
                fail=esp_idf_fail,
            ),
        )
        runtime = impl(ctx)[0]
        self.assertIs(runtime["bootstrap"], bootstrap)
        self.assertIs(runtime["executable"], executable)
        self.assertEqual(runtime["environment"], {"SDK_ENV": "value"})
        self.assertEqual(runtime["inherited_environment"], ["TERM"])
        self.assertEqual(runfiles.merge.call_args_list[0].args, ("default-runfiles",))
        self.assertEqual(runfiles.merge.call_args_list[1].args, ("data-runfiles",))

    def test_non_executable_driver_is_rejected(self):
        default = object()
        ctx = SimpleNamespace(
            attr=SimpleNamespace(
                binary={
                    default: SimpleNamespace(
                        files_to_run=SimpleNamespace(executable=None)
                    )
                }
            )
        )
        impl = esp_idf_function(
            "esp_idf/private/rules/flash_runtime.bzl",
            "_esp_idf_impl",
            dict(DefaultInfo=default, fail=esp_idf_fail),
        )
        with self.assertRaisesRegex(ValueError, "must be executable"):
            impl(ctx)


class EspIdfFlashEntryTest(unittest.TestCase):
    def test_native_tree_children_resolve_in_directory_and_manifest_runfiles(self):
        import tempfile
        from unittest.mock import patch
        from python.runfiles import runfiles
        from esp_idf.private.runtime.flash_command import esp_idf_flash_command

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            tree = root / "runfiles"
            native = tree / "consumer/package/native"
            native.mkdir(parents=True)
            binary = native / "native-output.bin"
            binary.write_bytes(b"native")
            manifest = tree / "consumer/package/flasher_args.json"
            manifest.write_text(json.dumps(dict(flash_files={"0x9000": "native/native-output.bin"},
                write_flash_args=[], extra_esptool_args=dict(chip="esp32c5", before="default_reset", after="hard_reset", stub=True))))
            mapping = root / "MANIFEST"
            mapping.write_text("consumer/package/flasher_args.json " + str(manifest) + "\nconsumer/package/native " + str(native) + "\n")
            for resolver in (runfiles.CreateDirectoryBased(str(tree)), runfiles.CreateManifestBased(str(mapping))):
                writer = Mock()
                with patch.dict("sys.modules", esptool=SimpleNamespace(main=writer)), patch("esp_idf.private.runtime.runtime.metadata.version", return_value="5.0.0"):
                    esp_idf_flash_command("consumer/package/flasher_args.json", "fixture", resolver)
                    self.assertEqual(writer.call_args.args[0][-2:], ["0x9000", str(binary)])
                    binary.unlink()
                    writer.reset_mock()
                    with self.assertRaisesRegex(FileNotFoundError, "Missing image runfile"):
                        esp_idf_flash_command("consumer/package/flasher_args.json", "fixture", resolver)
                    writer.assert_not_called()
                    binary.write_bytes(b"native")

    def test_directory_and_manifest_runfiles_validate_snapshot_before_device_access(
        self,
    ):
        import tempfile
        from unittest.mock import patch
        from esp_idf.private.runtime.flash_command import esp_idf_run_flash_command

        with patch.dict(
            "os.environ", {"RULES_ESP_IDF_FLASH_BINDING": "consumer/flash.json", "RULES_ESP_IDF_FLASH_PORT": "fixture"}
        ):
            self.check_entry(esp_idf_run_flash_command, tempfile)

    def check_entry(self, esp_idf_run_flash_command, tempfile):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binding = root / "binding.json"
            binding.write_text(
                json.dumps(
                    dict(
                        schema=1,
                        manifest="consumer/package/flasher_args.json",
                        lock_runfile="runtime/lock.txt",
                        python_version="3.12",
                    )
                )
            )
            for mode in ("directory", "manifest"):
                if mode == "directory":
                    tree = root / "flash.runfiles"
                    entry = tree / "consumer/flash.json"
                    entry.parent.mkdir(parents=True)
                    entry.write_text(binding.read_text())
                    resolver = SimpleNamespace(Rlocation=lambda key: str(tree / key))
                else:
                    manifest = root / "flash.runfiles_manifest"
                    manifest.write_text("consumer/flash.json " + str(binding) + "\n")
                    mapping = dict(
                        line.split(" ", 1) for line in manifest.read_text().splitlines()
                    )
                    resolver = SimpleNamespace(Rlocation=mapping.get)
                with (
                    self.subTest(mode=mode),
                    patch(
                        "esp_idf.private.runtime.runtime.esp_idf_check_runtime"
                    ) as check,
                    patch("esp_idf.private.runtime.flash_command.esp_idf_flash_command") as flash,
                ):
                    events = Mock()
                    events.attach_mock(check, "check")
                    events.attach_mock(flash, "flash")
                    esp_idf_run_flash_command([], resolver)
                    self.assertEqual(
                        [call[0] for call in events.mock_calls], ["check", "flash"]
                    )
                    check.assert_called_once_with("runtime/lock.txt", "3.12")
                    flash.assert_called_once_with(
                        "consumer/package/flasher_args.json",
                        "fixture",
                        resolver=resolver,
                        encrypted=False,
                    )
                with (
                    patch(
                        "esp_idf.private.runtime.runtime.esp_idf_check_runtime",
                        side_effect=ValueError("snapshot mismatch"),
                    ),
                    patch("esp_idf.private.runtime.flash_command.esp_idf_flash_command") as flash,
                ):
                    with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
                        esp_idf_run_flash_command([], resolver)
                    flash.assert_not_called()

    def test_missing_selector_cannot_fall_back_to_an_unbound_runtime(self):
        from unittest.mock import patch
        from esp_idf.private.runtime.flash_command import esp_idf_run_flash_command

        resolver = SimpleNamespace(Rlocation=Mock())
        with (
            patch.dict("os.environ", {"RULES_ESP_IDF_FLASH_PORT": "fixture"}, clear=True),
            patch("esp_idf.private.runtime.flash_command.esp_idf_flash_command") as flash,
            self.assertRaisesRegex(ValueError, "Missing flash package binding"),
        ):
            esp_idf_run_flash_command([], resolver)
        resolver.Rlocation.assert_not_called()
        flash.assert_not_called()

    def test_missing_or_invalid_binding_cannot_access_a_device(self):
        import tempfile
        from unittest.mock import patch
        from esp_idf.private.runtime.flash_command import esp_idf_run_flash_command

        with tempfile.TemporaryDirectory() as temporary:
            binding = Path(temporary) / "binding.json"
            for value in (
                None,
                {},
                dict(schema=2),
                dict(schema=1, manifest="", lock_runfile="lock", python_version="3.12"),
            ):
                resolver = SimpleNamespace(
                    Rlocation=lambda key: str(binding) if value is not None else None
                )
                if value is not None:
                    binding.write_text(json.dumps(value))
                with (
                    self.subTest(value=value),
                    patch.dict(
                        "os.environ",
                        {"RULES_ESP_IDF_FLASH_BINDING": "consumer/flash.json", "RULES_ESP_IDF_FLASH_PORT": "fixture"},
                    ),
                    patch("esp_idf.private.runtime.flash_command.esp_idf_flash_command") as flash,
                    self.assertRaises(ValueError),
                ):
                    esp_idf_run_flash_command([], resolver)
                flash.assert_not_called()


class EspIdfFlashArgumentsTest(unittest.TestCase):
    def test_arguments_or_missing_port_fail_before_runtime_or_runfiles_access(self):
        from esp_idf.private.runtime.flash_command import esp_idf_run_flash_command
        from unittest.mock import patch
        for arguments, environment in [(["--port", "other"], {"RULES_ESP_IDF_FLASH_PORT": "bound"}), ([], {})]:
            resolver=SimpleNamespace(Rlocation=Mock())
            with patch.dict("os.environ", environment, clear=True), patch("esp_idf.private.runtime.runtime.esp_idf_check_runtime") as check:
                with self.assertRaises(ValueError):
                    esp_idf_run_flash_command(arguments, resolver)
                check.assert_not_called()
                resolver.Rlocation.assert_not_called()


class EspIdfRepoPath:
    def __init__(self, value):
        self.value = Path(value).resolve()

    def __str__(self):
        return str(self.value)

    @property
    def realpath(self):
        return self

    @property
    def basename(self):
        return self.value.name

    @property
    def dirname(self):
        return EspIdfRepoPath(self.value.parent)

    def get_child(self, value):
        return EspIdfRepoPath(self.value / value)


class EspIdfInterpreterInputsTest(unittest.TestCase):
    def test_host_alias_tracks_the_complete_selected_distribution_on_both_layouts(self):
        import tempfile
        root_for = esp_idf_function("esp_idf/private/repositories/python_inputs.bzl", "esp_idf_python_interpreter_root", {})
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for relative in ["unix/bin/python3", "windows/python.exe"]:
                executable = root / relative
                executable.parent.mkdir(parents=True, exist_ok=True)
                executable.write_text("fixture interpreter")
                alias = root / "python"
                alias.symlink_to(executable)
                try:
                    self.assertEqual(str(root_for(EspIdfRepoPath(alias))), str(root / relative.split("/")[0]))
                finally:
                    alias.unlink()


class EspIdfRequirementsIncludeTest(unittest.TestCase):
    def copy(self, inputs):
        output = {}
        ctx = SimpleNamespace(
            read=lambda path: inputs[str(path)],
            file=lambda name, content, **kwargs: output.update({name: content}),
        )
        esp_idf_function(
            "esp_idf/private/repositories/python_resolution.bzl", "_esp_idf_copy_requirements", {"fail": esp_idf_fail}
        )(ctx, EspIdfRepoPath("/sdk/tools/core.txt"), EspIdfRepoPath("/sdk"))
        return output

    def test_nested_requirement_and_constraint_inputs(self):
        output = self.copy(
            {
                "/sdk/tools/core.txt": "esptool\n-r extra.txt\n",
                "/sdk/tools/extra.txt": "packaging\n--constraint=../limits.txt\n",
                "/sdk/limits.txt": "packaging<27\n",
            }
        )
        self.assertEqual(
            output,
            {
                "requirements.in": "esptool\n-r requirement_1.in\npackaging\nJinja2>=3.0,<4\n",
                "requirement_1.in": "packaging\n-c requirement_2.in\n",
                "requirement_2.in": "packaging<27\n",
            },
        )

    def test_runtime_declares_validation_and_template_dependencies_for_older_sdks(self):
        self.assertEqual(
            self.copy({"/sdk/tools/core.txt": "esptool\n"}),
            {"requirements.in": "esptool\npackaging\nJinja2>=3.0,<4\n"},
        )

    def test_include_cannot_escape_or_download_unpinned_inputs(self):
        for path in [
            "../../escape.txt",
            "https://example.invalid/extra.txt",
            "/global.txt",
        ]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.copy({"/sdk/tools/core.txt": "-r " + path})


class EspIdfBootstrapIndexTest(unittest.TestCase):
    def test_root_index_overrides_dependency_default_and_conflicts_fail(self):
        package, descriptor = Mock(), Mock()
        function = esp_idf_function(
            "esp_idf/private/repositories/python_tools.bzl",
            "esp_idf_python_tools_impl",
            {
                "esp_idf_extension_metadata": lambda ctx, **kw: ctx.extension_metadata(**kw),
                "esp_idf_python_tools_interpreter": lambda modules: ("@configured//:python", "3.13"),
                "json": SimpleNamespace(decode=json.loads),
                "Label": str,
                "fail": esp_idf_fail,
                "esp_idf_current_host": lambda ctx, policy: SimpleNamespace(
                    null_device="/dev/null",
                    name="linux-amd64" if policy == "local" else policy,
                ),
                "esp_idf_python_requirements": lambda content: {
                    "pip": "pip==26.2 --hash=sha256:reviewed"
                },
                "esp_idf_python_package": package,
                "_esp_idf_descriptor": descriptor,
                "esp_idf_python_package_root": lambda name: (
                    "@" + name + "//:site-packages"
                ),
            },
        )

        def esp_idf_module(root, *indexes, host="local"):
            return SimpleNamespace(
                is_root=root,
                tags=SimpleNamespace(
                    configure=[
                        SimpleNamespace(index_url=index, host=host) for index in indexes
                    ]
                ),
            )

        ctx = SimpleNamespace(
            modules=[
                esp_idf_module(False, "https://dependency.example/simple"),
                esp_idf_module(True, "https://root.example/simple/"),
            ],
            getenv=lambda *args: "1",
            read=lambda label: json.dumps({"pip": [{"filename":"pip-26.2-py3-none-any.whl","sha256":"reviewed","url":"https://reviewed.example/pip.whl"}]}),
            extension_metadata=lambda **kwargs: kwargs,
        )
        function(ctx)
        self.assertEqual(
            package.call_args.kwargs["index_url"], "https://root.example/simple"
        )
        self.assertEqual(
            package.call_args.kwargs["environment"]["PIP_CONFIG_FILE"], "/dev/null"
        )
        self.assertEqual(
            descriptor.call_args.kwargs["index_url"], "https://root.example/simple"
        )
        ctx.modules = [esp_idf_module(False, "https://dependency.example/simple")]
        function(ctx)
        self.assertEqual(
            package.call_args.kwargs["index_url"], "https://dependency.example/simple"
        )
        ctx.modules = [
            esp_idf_module(False, "", host="local"),
            esp_idf_module(True, "https://root.example/simple", host=""),
        ]
        function(ctx)
        self.assertEqual(descriptor.call_args.kwargs["host"], "linux-amd64")
        ctx.modules = [esp_idf_module(True, "", host="linux-armhf")]
        function(ctx)
        self.assertEqual(descriptor.call_args.kwargs["host"], "linux-armhf")
        ctx.modules = [
            esp_idf_module(True, "", host="local"),
            esp_idf_module(True, "", host="linux-armhf"),
        ]
        with self.assertRaisesRegex(ValueError, "host policy"):
            function(ctx)
        ctx.modules = [
            esp_idf_module(
                True, "https://one.example/simple", "https://two.example/simple"
            )
        ]
        with self.assertRaisesRegex(ValueError, "Conflicting ESP-IDF bootstrap"):
            function(ctx)


class EspIdfRuntimeDeclarationTest(unittest.TestCase):
    def test_flash_and_generator_processes_include_the_complete_checked_snapshot(self):
        import json

        outputs = {}
        metadata = dict(
            schema=1,
            release="release",
            host="linux-amd64",
            python="interpreter",
            python_version="3.12",
            environment="environment",
            lock="lock",
        )
        ctx = SimpleNamespace(
            name="runtime",
            path=str,
            watch_tree=Mock(),
            attr=SimpleNamespace(
                metadata="metadata",
                roots=["@binary//:site-packages", "@sources//:site-packages"],
                managed_inputs="@inputs//:inputs.json",
            ),
            read=lambda label: (
                json.dumps(metadata)
                if label == "metadata"
                else "esptool==5.6.0\nsdk-kconfig==1\n"
            ),
            file=lambda name, content, **kwargs: outputs.update({name: content}),
            repo_metadata=lambda **kwargs: kwargs,
        )
        esp_idf_function(
            "esp_idf/private/repositories/python_runtime_impl.bzl",
            "_esp_idf_runtime_impl",
            {
                "json": SimpleNamespace(decode=json.loads, encode_indent=json.dumps, encode=json.dumps),
                "esp_idf_python_package_target": lambda root: root.replace(":site-packages", ":pkg"),
                "Label": str,
                "fail": esp_idf_fail,
            },
        )(ctx)
        binary, library, action, forward = Mock(), Mock(), Mock(), Mock()
        dependencies = ["@binary//:pkg", "@sources//:pkg"]
        exec(
            outputs["BUILD.bazel"],
            {
                "load": lambda *args: None,
                "package": lambda **kwargs: None,
                "exports_files": lambda *args: None,
                "py_binary": binary,
                "py_library": library,
                "esp_idf_python_action_tool": action,
                "esp_idf_compilation_tool": forward,
                "esp_idf_local_flash_runtime": Mock(),
                "all_requirements": dependencies,
            },
        )
        tools = next(
            call.kwargs
            for call in binary.call_args_list
            if call.kwargs["name"] == "tools"
        )
        driver = next(
            call.kwargs
            for call in binary.call_args_list
            if call.kwargs["name"] == "flash_driver"
        )
        actions = {call.kwargs["name"]: call.kwargs for call in action.call_args_list}
        self.assertEqual(set(actions), {"_action_tools", "_compiler_tools", "_security_tools"})
        generator = actions["_action_tools"]
        compiler = actions["_compiler_tools"]
        security = actions["_security_tools"]
        self.assertNotIn("main.py", outputs)
        self.assertNotIn("action_main.py", outputs)
        self.assertEqual(generator["main"], "//esp_idf/private/runtime:checked_entry.py")
        self.assertEqual(compiler["main"], "//esp_idf/private/runtime:compiler_entry.py")
        self.assertEqual(generator["arguments"], ["3.12"])
        self.assertEqual(compiler["arguments"], ["3.12"])
        self.assertIn("//esp_idf/private/runtime:compiler_sources", compiler["deps"])
        self.assertNotIn("//esp_idf/private/runtime:tools_sources", compiler["deps"])
        self.assertIn("//esp_idf/private/runtime:security_sources", security["deps"])
        self.assertNotIn("//esp_idf/private/runtime:tools_sources", security["deps"])
        self.assertNotIn("//esp_idf/private/runtime:security_sources", compiler["deps"])
        self.assertNotIn("//esp_idf/private/runtime:security_sources", generator["deps"])
        self.assertEqual(tools["args"], ["--runfile", "runtime/requirements_lock.txt", "3.12"])
        self.assertEqual(tools["config_settings"], {"@rules_python//python/config_settings:bootstrap_impl": "script"})
        forward.assert_called_once_with(name="action_tools", tool=":_action_tools", compiler=":_compiler_tools", security=":_security_tools")
        self.assertEqual(
            json.loads(outputs["runtime.json"])["action_tools"],
            "@@runtime//:action_tools",
        )
        for declaration in [tools, generator, compiler, security, library.call_args.kwargs]:
            for dependency in dependencies:
                self.assertIn(dependency, declaration["deps"])
        self.assertIn("@sources//:pkg", tools["deps"])
        self.assertIn("@sources//:pkg", library.call_args.kwargs["deps"])
        self.assertEqual(driver["deps"], [":flash"])
        self.assertEqual(driver["python_version"], metadata["python_version"])
        self.assertEqual(
            json.loads(outputs["runtime.json"])["flash_driver"],
            "@@runtime//:flash_driver",
        )
        self.assertEqual(
            json.loads(outputs["runtime.json"])["managed_inputs"],
            "@inputs//:inputs.json",
        )


class EspIdfSnapshotProjectionTest(unittest.TestCase):
    def test_binary_backend_and_source_projections_are_independent(self):
        pins = {name: name + "==1 --hash=sha256:reviewed" for name in ["setuptools", "future", "esptool", "packaging"]}
        outputs = {}
        metadata = {"execution_only": False}
        ctx = SimpleNamespace(attr=SimpleNamespace(source="lock",metadata="metadata"),read=lambda label: json.dumps(metadata) if label == "metadata" else "complete lock", file=lambda name, content, **kwargs: outputs.update({name: content}),repo_metadata=lambda **kwargs: kwargs)
        snapshot = esp_idf_function("esp_idf/private/repositories/python_snapshot.bzl", "_esp_idf_snapshot_impl", {"json":SimpleNamespace(decode=json.loads),"esp_idf_python_requirements":lambda content:pins, "ESP_IDF_PYTHON_GROUPS":["binary","backend","esptool","future"], "ESP_IDF_PYTHON_SOURCE_PACKAGES":["esptool","future"], "esp_idf_python_versions":lambda content:{name:"1" for name in pins}})
        snapshot(ctx)
        for group in ["backend", "future", "esptool", "binary"]:
            name = {"backend":"setuptools", "binary":"packaging"}.get(group,group)
            self.assertEqual(outputs[group + ".txt"], pins[name] + "\n")
        metadata["execution_only"] = True
        snapshot(ctx)
        # Worker native wheels and host-built pure source wheels retain separate
        # projections, so a backend change cannot invalidate binary installation.
        for group in ["backend", "future", "esptool", "binary"]:
            name = {"backend":"setuptools", "binary":"packaging"}.get(group,group)
            self.assertEqual(outputs[group + ".txt"], pins[name] + "\n")


class EspIdfNativePlatformBindingTest(unittest.TestCase):
    def test_machine_settings_drive_compiler_features_without_sdk_model(self):
        provider = object()
        features = lambda **kwargs: kwargs
        namespace = dict(
            esp_idf_host_platform=esp_idf_host_platform,
            EspIdfMachineSettingInfo=provider,
            _ESP_IDF_COMPILE=["c", "cxx"],
            ACTION_NAMES=SimpleNamespace(
                c_compile="c",
                cpp_link_executable="link",
                cpp_link_dynamic_library="dynamic",
                cpp_link_nodeps_dynamic_library="nodeps",
            ),
            cc_common=SimpleNamespace(create_cc_toolchain_config_info=features),
            feature=features,
            flag_set=features,
            flag_group=features,
            with_feature_set=features,
            tool_path=features,
        )
        namespace["_esp_idf_abi"] = esp_idf_function(
            "esp_idf/toolchains/cc_toolchain.bzl", "_esp_idf_abi", {}
        )
        setting = lambda value: {provider: SimpleNamespace(value=value)}
        attr = SimpleNamespace(
            host="linux-amd64",
            triple="riscv32-esp-elf",
            version="15.2.0",
            distribution="riscv32-esp-elf",
            sysroot_triple="riscv32-esp-elf",
            cpu="riscv32",
            abi="ilp32",
            libc="picolibc",
            target_flags=[],
            c_flags=[],
            _machine_flags=setting(["-march=rv32imafc", "-mabi=ilp32f"]),
            _c_flags=setting(["-std=gnu23"]),
            _libc=setting("newlib"),
        )
        ctx = SimpleNamespace(
            attr=attr,
            label=SimpleNamespace(
                workspace_name="compiler",
                package="",
                workspace_root="external/compiler",
            ),
        )
        result = esp_idf_function(
            "esp_idf/toolchains/cc_toolchain.bzl", "_esp_idf_config_impl", namespace
        )(ctx)
        self.assertEqual(result["abi_version"], "ilp32f")
        self.assertEqual(result["target_libc"], "newlib")
        options = {f["name"]: f for f in result["features"]}
        self.assertEqual(
            options["target_flags"]["flag_sets"][0]["flag_groups"][0]["flags"],
            attr._machine_flags[provider].value,
        )
        self.assertEqual(
            options["c_language_options"]["flag_sets"][0]["flag_groups"][0]["flags"],
            ["-std=gnu23"],
        )
        self.assertTrue(
            all("sdk" not in path for path in result["cxx_builtin_include_directories"])
        )
        baseline = options["reproducible_build"]["flag_sets"][0]["flag_groups"][0][
            "flags"
        ]
        self.assertIn("-fcanon-prefix-map", baseline)
        for version, supported in (
            ("11.2.0", False),
            ("12.2.0", False),
            ("13.2.0", True),
        ):
            attr.version = version
            result = esp_idf_function(
                "esp_idf/toolchains/cc_toolchain.bzl", "_esp_idf_config_impl", namespace
            )(ctx)
            options = {f["name"]: f for f in result["features"]}
            flags = options["reproducible_build"]["flag_sets"][0]["flag_groups"][0][
                "flags"
            ]
            self.assertEqual(
                flags,
                baseline
                if supported
                else [flag for flag in baseline if flag != "-fcanon-prefix-map"],
            )


class EspIdfSharedDistributionTest(unittest.TestCase):
    def test_family_payloads_merge_without_losing_spec_collision_checks(self):
        family_rule = object()
        namespace = dict(
            esp_idf_distribution_repository=object(),
            esp_idf_compiler_family_repository=family_rule,
            struct=SimpleNamespace,
            fail=esp_idf_fail,
            depset=lambda xs: SimpleNamespace(to_list=lambda: list(set(xs))),
        )
        declare = esp_idf_function(
            "esp_idf/private/repositories/shared_tools.bzl",
            "_esp_idf_declare",
            namespace,
        )
        registry = {}
        declare(registry, "family", family_rule, spec="release", payloads=["local"])
        declare(
            registry, "family", family_rule, spec="release", payloads=["arm", "local"]
        )
        self.assertEqual(registry["family"].attrs["payloads"], ["arm", "local"])
        with self.assertRaisesRegex(ValueError, "identity collision"):
            declare(
                registry, "family", family_rule, spec="different", payloads=["other"]
            )

    def test_mirrors_merge_deterministically_and_materialize_once(self):
        materializer = Mock()
        namespace = dict(
            esp_idf_distribution_repository=materializer,
            esp_idf_compiler_family_repository=object(),
            json=SimpleNamespace(decode=json.loads, encode=json.dumps),
            struct=SimpleNamespace,
            depset=lambda xs: SimpleNamespace(to_list=lambda: list(set(xs))),
            fail=esp_idf_fail,
        )
        declare = esp_idf_function(
            "esp_idf/private/repositories/shared_tools.bzl",
            "_esp_idf_declare",
            namespace,
        )
        finish = esp_idf_function(
            "esp_idf/private/repositories/shared_tools.bzl",
            "esp_idf_declare_shared",
            {},
        )
        results = []
        for urls in [
            ("https://b/tool.tar.xz", "https://a/tool.tar.xz"),
            ("https://a/tool.tar.xz", "https://b/tool.tar.xz"),
        ]:
            registry = {}
            for url in urls:
                declare(
                    registry,
                    "same_archive",
                    materializer,
                    tool=json.dumps(dict(sha256="same", url=[url])),
                    compiler=True,
                )
            materializer.reset_mock()
            finish(registry)
            self.assertEqual(materializer.call_count, 1)
            results.append(materializer.call_args.kwargs)
        self.assertEqual(results[0], results[1])

    def test_short_platform_name_collision_fails_on_full_constraints(self):
        namespace = dict(
            esp_idf_distribution_repository=object(),
            esp_idf_compiler_family_repository=object(),
            struct=SimpleNamespace,
            fail=esp_idf_fail,
        )
        declare = esp_idf_function(
            "esp_idf/private/repositories/shared_tools.bzl",
            "_esp_idf_declare",
            namespace,
        )
        rule, registry = object(), {}
        declare(registry, "colliding_name", rule, constraints=["board_a"])
        with self.assertRaisesRegex(ValueError, "identity collision"):
            declare(registry, "colliding_name", rule, constraints=["board_b"])


if __name__ == "__main__":
    unittest.main()
