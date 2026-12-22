"""Execution-time graph selection, compile/link ownership and relocation contracts."""

import contextlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from esp_idf.private.runtime import build, compilation, launch


@contextlib.contextmanager
def _esp_idf_directory(directory):
    previous = Path.cwd()
    os.chdir(directory)
    try:
        yield
    finally:
        os.chdir(previous)


class EspIdfBuildExecutionTest(unittest.TestCase):
    def test_image_recipe_preserves_worker_exports_without_a_model_input(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {}, clear=False):
            recipe = Path(temporary) / "image.json"
            recipe.write_text(json.dumps(dict(schema=1, arguments=["--chip", "fixture", "elf2image"])))
            captured = []
            def convert(spec):
                captured.append((spec, os.environ["ESP_IDF_FIXTURE_ENV"]))
            with patch.object(build.tools, "_esp_idf_image", convert):
                build.esp_idf_artifact_action(dict(operation="image", recipe=str(recipe), elf="image.elf", output="image.bin",
                    tool_environment={"ESP_IDF_FIXTURE_ENV": "worker-export"}))
            self.assertEqual(captured, [(dict(elf="image.elf", output="image.bin", arguments=["--chip", "fixture", "elf2image"]), "worker-export")])

    def test_imported_configuration_publishes_actual_outputs_without_resolving_another_scope(self):
        from argparse import Namespace
        from esp_idf.private.common.serialization import esp_idf_digest
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, output = root / "native", root / "published"
            values = dict(FLAG=True)
            payloads = {"sdkconfig": "CONFIG_FLAG=y\n", "config/sdkconfig.h": "#define CONFIG_FLAG 1\n",
                        "config/sdkconfig.cmake": "set(CONFIG_FLAG y)\n", "config/sdkconfig.json": json.dumps(values)}
            for relative, content in payloads.items():
                p = source / relative
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content)
            output.mkdir()
            session = build.EspIdfConfigureSession(dict(sdk="sdk", cmake="cmake", project_directory="project",
                project=dict(root="imported"), defaults=["boot.defaults"], kconfigs=[], project_kconfigs=[]))
            session.output, session.components = output, {}
            from esp_idf.private.importer.common import EspIdfDiagnostics
            session.diagnostics = EspIdfDiagnostics()
            profile = dict(project_name="native-cmake-name", project_version="2", config_sha256=esp_idf_digest(values), environment={"IDF_PATH": "$IDF"})
            args = Namespace(textual_inputs={}, configured_directories={"build": source})
            model = dict(profiles={"build": profile})
            with patch.dict(os.environ), patch.object(build.tools, "_esp_idf_config") as configure:
                session.materialize(args, model)
                configure.assert_not_called()
                for relative, content in payloads.items():
                    self.assertEqual((output / relative).read_text(), content)
                self.assertEqual(session.roots["$PROJECT_NAME"], "native-cmake-name")
                (source / "config/sdkconfig.json").write_text("{}")
                with self.assertRaisesRegex(ValueError, "differs from its model"):
                    session.materialize(args, model)


    def test_condition_excludes_its_entire_dependency_branch(self):
        nodes = {
            "root": dict(type="component", deps=["sdk:required", "optional"]),
            "optional": dict(
                type="dependency_group",
                kconfig_conditions=[dict(schema=1, program=[["equals", 'ENABLE', True]])],
                deps=["missing", "sdk:poison"],
            ),
        }
        active, sdk = build.esp_idf_active_nodes(nodes, ["root"], {"ENABLE": False})
        self.assertEqual(active, ["root"])
        self.assertEqual(sdk, ["required"])
        with self.assertRaisesRegex(ValueError, "Unknown Kconfig"):
            build.esp_idf_active_nodes(nodes, ["root"], {})

    def test_dependency_groups_export_public_interfaces_and_consumers_choose_local_visibility(self):
        from unittest.mock import Mock

        session = build.EspIdfPlanningSession({})
        session.nodes = {
            "member": dict(type="component", name="member", deps=[], includes=["api"], defines=["API=1"]),
            "group": dict(type="dependency_group", deps=["member", "sdk:gpio"], manifests=["manifest"]),
            "nested": dict(type="dependency_group", deps=["group"]),
            "owner": dict(type="component", name="owner", deps=[], local_deps=["nested"], srcs=["owner.c"]),
            "consumer": dict(type="component", name="consumer", deps=["owner"], srcs=["consumer.c"]),
        }
        session.profile = {"sdk_components": {name: {"public_context": {}} for name in ["gpio", "private"]}}
        session.sdk_by_node = {key: build.esp_idf_native_requirements(node, {"manifest": {"public": [], "private": ["espressif/private"]}}, session.profile["sdk_components"], {"espressif/private": "private"}) for key, node in session.nodes.items()}
        session.interfaces, session.archives = {}, {}
        session.ordinary, session.linkopts = [], []
        session.plan = Mock()
        with patch.object(session, "native_source", return_value="object.o") as compile_source:
            for key in session.nodes:
                session.native_node(key)
        self.assertEqual(compile_source.call_count, 2)
        self.assertEqual(compile_source.call_args_list[0].args[2].includes, ["api"])
        self.assertEqual(compile_source.call_args_list[0].args[2].requirements, ["gpio", "private"])
        self.assertEqual(compile_source.call_args_list[1].args[2].includes, [])
        self.assertEqual(session.interfaces["nested"]["sdk"], ["gpio"])
        self.assertEqual(session.interfaces["consumer"]["sdk"], [])
        self.assertEqual(session.plan.archive.call_count, 3)

    def test_sdk_aggregate_selects_only_available_builtin_candidates(self):
        node = dict(type="import", sdk="sdk", all_components=True, candidates=["gpio", "unsupported", "freertos"])
        self.assertEqual(build.esp_idf_native_requirements(node, {}, {"gpio": {}, "freertos": {}, "external": {}}),
                         dict(public=["gpio", "freertos"], local=[]))
        nodes = {"all": node, "group": dict(type="dependency_group", deps=["all"])}
        self.assertEqual(build.esp_idf_active_nodes(nodes, ["group"], {}), (["all", "group"], []))

    def test_cycles_and_missing_declarations_fail(self):
        with self.assertRaisesRegex(ValueError, "Cyclic BUILD"):
            build.esp_idf_active_nodes(
                {"a": dict(type="component", deps=["a"])}, ["a"], {}
            )
        with self.assertRaisesRegex(ValueError, "Missing declared"):
            build.esp_idf_active_nodes({}, ["a"], {})

    def test_preliminary_selection_defers_source_owned_symbols_but_final_selection_is_strict(
        self,
    ):
        nodes = dict(
            root=dict(type="component", deps=["optional"]),
            optional=dict(
                type="dependency_group", kconfig_conditions=[dict(schema=1, program=[["equals", 'MANAGED_FEATURE', True]])], deps=["feature"]
            ),
            feature=dict(type="component", deps=[]),
        )
        self.assertEqual(
            build.esp_idf_active_nodes(nodes, ["root"], {}, defer_unknown=True)[0],
            ["root"],
        )
        self.assertEqual(
            build.esp_idf_active_nodes(nodes, ["root"], {"MANAGED_FEATURE": True})[0],
            ["feature", "optional", "root"],
        )
        with self.assertRaisesRegex(ValueError, "Unknown Kconfig"):
            build.esp_idf_active_nodes(nodes, ["root"], {})

    def test_dependency_diamonds_are_visited_once(self):
        nodes = {
            name: dict(type="component", deps=deps)
            for name, deps in {
                "root": ["left", "right"],
                "left": ["leaf"],
                "right": ["leaf"],
                "leaf": ["sdk:common"],
            }.items()
        }
        active, sdk = build.esp_idf_active_nodes(nodes, ["root"], {})
        self.assertEqual(active, ["leaf", "left", "right", "root"])
        self.assertEqual(sdk, ["common"])

    def test_local_dependencies_and_headers_compile_locally_without_export(self):
        session = build.EspIdfPlanningSession({})
        session.nodes = {
            "local": dict(
                type="component",
                defines=["DETAIL=1"],
                includes=["detail"],
                local_defines=["DEPENDENCY_ONLY=1"],
                deps=[],
            ),
            "middle": dict(
                type="component",
                deps=[],
                srcs=["middle.c"],
                local_deps=["local"],
                local_includes=["internal"],
                textual_inputs=["internal/detail.h"],
            ),
            "consumer": dict(type="component", deps=["middle"], srcs=["consumer.c"]),
        }
        session.sdk_by_node = {key: dict(public=[], local=[]) for key in session.nodes}
        session.profile = {"sdk_components": {}}
        session.interfaces = {}
        session.ordinary, session.linkopts, session.archives = [], [], {}
        from unittest.mock import Mock

        session.plan = Mock()
        with patch.object(
            session, "native_source", return_value="object.o"
        ) as compile_source:
            for key in session.nodes:
                session.nodes[key]["name"] = key
                session.native_node(key)
            owner = compile_source.call_args_list[0].args[2]
            consumer = compile_source.call_args_list[1].args[2]
        self.assertEqual(owner.includes, ["internal", "detail"])
        self.assertEqual(owner.defines, ["DETAIL=1"])
        self.assertEqual(owner.headers, ["internal/detail.h"])
        self.assertEqual(consumer.includes, [])
        self.assertEqual(consumer.defines, [])
        self.assertEqual(consumer.headers, [])
        self.assertEqual(session.interfaces["middle"]["defines"], [])
        self.assertEqual(session.interfaces["consumer"]["includes"], [])
        active, _ = build.esp_idf_active_nodes(session.nodes, ["consumer"], {})
        self.assertEqual(active, ["local", "middle", "consumer"])

    def test_public_header_keeps_internal_macro_and_indirect_inputs_without_exporting_them(
        self,
    ):
        from unittest.mock import Mock

        session = build.EspIdfPlanningSession({})
        session.nodes = {
            "api": dict(
                type="component",
                hdrs=["api/include/api.h"],
                includes=["api/include"],
                srcs=["api/impl.c"],
                textual_inputs=["api/private/body.blob", "api/data/value.inc"],
            ),
            "forward": dict(type="dependency_group", deps=["api"]),
            "consumer": dict(type="component", deps=["forward"], srcs=["app/main.c"]),
            "local": dict(type="component", local_deps=["api"], srcs=["local.c"]),
            "outside": dict(type="component", deps=["local"], srcs=["outside.c"]),
        }
        session.sdk_by_node = {key: dict(public=[], local=[]) for key in session.nodes}
        session.profile = {"sdk_components": {}}
        session.interfaces = {}
        session.ordinary, session.linkopts, session.archives = [], [], {}
        session.plan = Mock()
        with patch.object(
            session, "native_source", return_value="object.o"
        ) as compile_source:
            for key, node in session.nodes.items():
                node["name"] = key
                session.native_node(key)
        contexts = {
            call.args[0]: call.args[2] for call in compile_source.call_args_list
        }
        self.assertEqual(
            session.interfaces["consumer"]["headers"], ["api/include/api.h"]
        )
        self.assertIn("api/private/body.blob", contexts["consumer"].headers)
        self.assertIn("api/private/body.blob", contexts["local"].headers)
        self.assertEqual(contexts["outside"].headers, [])
        self.assertEqual(len(compile_source.call_args_list), 4)

        with tempfile.TemporaryDirectory() as temporary, _esp_idf_directory(temporary):
            contents = {
                "api/include/api.h": "#include BODY\n",
                "api/private/body.blob": '#include "../data/value.inc"\n',
                "api/data/value.inc": "#define VALUE 1\n",
                "api/impl.c": "int impl;\n",
                "app/main.c": '#include "api.h"\n',
            }
            for name, content in contents.items():
                path = Path(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            Path("config").mkdir()
            Path("generated").mkdir()
            plan = compilation.EspIdfCompilePlan(
                dict(
                    output="plan",
                    directory="config",
                    generated="generated",
                    files=list(contents),
                    nodes={"app": dict(srcs=["app/main.c", "api/impl.c"])},
                    compiler="compiler-gcc",
                    tool_environment={},
                ),
                {"components": {}},
                {},
            )
            context = contexts["consumer"]
            inputs = plan.inputs("app/main.c", context.includes, [], context.headers)
            for required in (
                "api/include/api.h",
                "api/private/body.blob",
                "api/data/value.inc",
            ):
                self.assertIn(required, inputs)

    def test_unknown_native_translation_unit_is_rejected_instead_of_compiled_as_c(self):
        session = build.EspIdfPlanningSession({})
        with self.assertRaisesRegex(ValueError, "Unsupported native translation unit"):
            session.native_source("owner", "internal/detail.h", None)

    def test_embedded_diamonds_and_exclusive_symbols_follow_active_graph(self):
        nodes = {
            "app": dict(
                type="component", deps=["left"], local_deps=["right", "optional"]
            ),
            "left": dict(type="component", deps=["asset"]),
            "right": dict(type="component", deps=["asset"]),
            "asset": dict(
                type="embedded", deps=[], embedded=dict(logical_name="a-b.bin")
            ),
            "optional": dict(
                type="dependency_group", kconfig_conditions=[dict(schema=1, program=[["equals", 'OTHER', True]])], deps=["other"]
            ),
            "other": dict(
                type="embedded", deps=[], embedded=dict(logical_name="a_b.bin")
            ),
        }
        active, _ = build.esp_idf_active_nodes(nodes, ["app"], {"OTHER": False})
        self.assertEqual(active.count("asset"), 1)
        build.esp_idf_validate_embedded(nodes, active)
        active, _ = build.esp_idf_active_nodes(nodes, ["app"], {"OTHER": True})
        with self.assertRaisesRegex(
            ValueError, "Embedded symbol collision.*asset.*other"
        ):
            build.esp_idf_validate_embedded(nodes, active)
        nodes["other"]["embedded"]["logical_name"] = "_binary_a_b_bin_start"
        with self.assertRaisesRegex(ValueError, "Embedded symbol collision"):
            build.esp_idf_validate_embedded(nodes, active)

    def test_native_optimization_follows_sdk_context_for_each_language(self):
        for optimization in ["-Og", "-Os", "-O2", "-O0"]:
            for source, language in [
                ("app.c", "C"),
                ("app.cpp", "CXX"),
                ("asset.S", "ASM"),
            ]:
                with self.subTest(optimization=optimization, language=language):
                    session = build.EspIdfPlanningSession({})
                    session.roots = {}
                    options = ["-ffunction-sections", optimization, "-fdata-sections"]
                    session.profile = {
                        "application_settings": {
                            language: dict(options=options, includes=[], defines=[])
                        }
                    }
                    context = build.EspIdfNativeContext(
                        dict(type="component"),
                        [],
                        [],
                        [],
                        [],
                        [],
                        [],
                        [],
                        [],
                    )
                    with patch.object(
                        session, "compile", return_value="object.o"
                    ) as compile_source:
                        session.native_source("app", source, context)
                    self.assertEqual(compile_source.call_args.args[1], options)

    def test_local_manifest_retains_requirements_without_exporting_them(self):
        manifests = {
            "public": dict(public=["espressif/exposed"], private=["vendor/detail"]),
            "local": dict(
                public=["espressif/local_public"], private=["vendor/local_detail"]
            ),
        }
        node = dict(
            type="component",
            deps=["sdk:public"],
            local_deps=["sdk:local"],
            manifests=["public"],
            local_manifests=["local"],
        )
        resolved = {identity: identity.replace("/", "__") for manifest in manifests.values() for names in manifest.values() for identity in names}
        result = build.esp_idf_native_requirements(node, manifests, {name: {} for name in resolved.values()}, resolved)
        self.assertEqual(result["public"], ["public", "espressif__exposed"])
        self.assertEqual(
            result["local"],
            ["local", "vendor__detail", "espressif__local_public", "vendor__local_detail"],
        )
        self.assertEqual(manifests["local"]["public"], ["espressif/local_public"])
        with self.assertRaisesRegex(ValueError, "Manifest was not configured"):
            build.esp_idf_native_requirements(
                dict(local_manifests=["missing"]), manifests
            )

    def test_embedded_node_compiles_sdk_assembly_into_a_normal_archive(self):
        from unittest.mock import Mock

        session = build.EspIdfPlanningSession({})
        session.nodes = {
            "asset": dict(
                type="embedded", name="asset", deps=[], srcs=["generated/asset.S"]
            )
        }
        session.sdk_by_node = {"asset": dict(public=[], local=[])}
        session.profile = {
            "application_settings": {
                "ASM": dict(options=["-march=rv32imac", "-Og"], includes=[], defines=[])
            }
        }
        session.roots, session.interfaces, session.archives = {}, {}, {}
        session.plan = Mock()
        session.plan.archive.return_value = "resource.a"
        with patch.object(
            session, "compile", return_value="resource.o"
        ) as compile_source:
            session.native_node("asset")
        self.assertEqual(
            compile_source.call_args.args[0:2],
            ("generated/asset.S", ["-march=rv32imac", "-Og"]),
        )
        self.assertEqual(session.plan.archive.call_args.args[1], ["resource.o"])
        self.assertEqual(list(session.archives.values()), ["resource.a"])
        self.assertEqual(session.interfaces["asset"]["sdk"], [])

    def test_expand_uses_longest_token_and_rejects_unknown_paths(self):
        self.assertEqual(
            build.esp_idf_expand(
                "$PROJECT_NAME/$PROJECT/a",
                {"$PROJECT": "app", "$PROJECT_NAME": "image"},
            ),
            "image/app/a",
        )
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            build.esp_idf_expand("$OUTSIDE/source.c", {})

    def test_textual_units_macro_scopes_forced_headers_and_assembly_data(self):
        with tempfile.TemporaryDirectory() as temporary, _esp_idf_directory(temporary):
            contents = {
                "src/a.c": '#/**/include "../outside/value.c"\n#if 0\n#include "../../missing.h"\n#endif\n',
                "src/b.c": "int b;\n",
                "src/macro.c": '#define FILE "b.c"\n#include FILE\n',
                "forced/force.h": '#include "../outside/value.c"\n',
                "outside/value.c": "#define VALUE 1\n",
                "asm/start.S": '.incbin "payload.bin"\n',
                "asm/payload.bin": "payload",
                "flags.rsp": "-include outside/value.c\n",
            }
            for filename, content in contents.items():
                path = Path(filename)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            Path("config").mkdir()
            Path("generated").mkdir()
            sources = [file for file in contents if file.endswith((".c", ".S"))]
            spec = dict(
                output="plan",
                directory="config",
                generated="generated",
                objects="objects",
                archives="archives",
                files=list(contents),
                nodes={"app": dict(srcs=sources)},
                compiler="compiler-gcc",
                tool_environment={},
            )
            plan = compilation.EspIdfCompilePlan(
                spec, {"components": {}}, {"$IDF": "sdk", "$GEN": "config"}
            )
            literal = plan.inputs("src/a.c", ["."], [], [])
            unrelated = plan.inputs("src/b.c", [], [], [])
            macro = plan.inputs("src/macro.c", [], [], [])
            forced = plan.inputs("src/b.c", ["forced"], ["-include", "force.h"], [])
            assembly = plan.inputs("asm/start.S", ["asm"], [], [])
            response = plan.inputs("src/b.c", [], ["@flags.rsp"], [])
            self.assertIn("outside/value.c", literal)
            self.assertNotIn("src/a.c", unrelated)
            self.assertIn("src/b.c", macro)
            self.assertIn("outside/value.c", forced)
            self.assertIn("asm/payload.bin", assembly)
            self.assertIn("outside/value.c", response)
            self.assertIn("forced/force.h", plan.inputs("src/b.c", [], [], ["forced"]))
            self.assertNotIn("generated", plan.inputs("src/b.c", [], [], ["generated"]))
            plan.inputs("src/b.c", [], ["-include", "stdint.h"], [])
            with self.assertRaisesRegex(ValueError, "Absolute forced"):
                plan.inputs("src/b.c", [], ["-include", "/usr/include/stdio.h"], [])
            with self.assertRaisesRegex(ValueError, "declared producer"):
                plan.unit("missing.c", [], [], [], "missing")

    def test_compilation_and_linking_select_only_the_declared_closure(self):
        with tempfile.TemporaryDirectory() as temporary, _esp_idf_directory(temporary):
            root = Path(".")
            for source in (
                "sdk/selected/source.c",
                "sdk/poison/source.c",
                "app.cpp",
                "neutral.c",
                "private.c",
            ):
                Path(source).parent.mkdir(parents=True, exist_ok=True)
                Path(source).write_text("int variable;\n")
            Path("config").mkdir()
            Path("generated").mkdir()
            context = {
                language: dict(includes=[], defines=[], options=[])
                for language in ("C", "CXX")
            }
            profile = dict(
                common_components=[],
                default_closure=[],
                config_values={},
                manifests={},
                sdk_components={
                    name: dict(
                        root="$IDF/" + name,
                        public=[],
                        private=[],
                        public_context=context,
                    )
                    for name in ("selected", "poison")
                },
                components={
                    "esp-idf/" + name + "/lib" + name + ".a": name
                    for name in ("selected", "poison")
                },
                application_settings={
                    language: dict(
                        options=["-std=gnu17" if language == "C" else "-std=gnu++17"],
                        includes=[],
                        defines=[],
                    )
                    for language in ("C", "CXX")
                },
                link=[
                    "esp-idf/selected/libselected.a",
                    "-Wl,--POISON",
                    "esp-idf/poison/libpoison.a",
                ],
                link_owners=[None, "poison", None],
                linker={},
                fragments=[],
                ldgen_libraries=[],
            )
            model = dict(
                profiles={"build": profile},
                execution_roots={"$IDF": "sdk", "$GEN": "config"},
                profile_contexts={"build": "context"},
                machine=dict(
                    contexts={"context": "machine"},
                    toolchains={
                        "machine": dict(
                            target_flags=["-mabi=ilp32"], c_flags=["-std=gnu17"]
                        )
                    },
                ),
                settings={"settings": dict(options=[], defines=[], includes=[])},
                components={
                    name: dict(
                        object_archives=[],
                        groups=[
                            dict(
                                settings="settings", srcs=["$IDF/" + name + "/source.c"]
                            )
                        ],
                        members=["$IDF/" + name + "/source.c"],
                    )
                    for name in ("selected", "poison")
                },
            )
            model_path = root / "model.json"
            build.esp_idf_write_json(model_path, model)
            spec = dict(
                model=str(model_path),
                output="plan",
                objects="objects",
                archives="archives",
                index="index.json",
                directory="config",
                generated="generated",
                files=[
                    "sdk/selected/source.c",
                    "sdk/poison/source.c",
                    "app.cpp",
                    "neutral.c",
                    "private.c",
                ],
                compiler="tools/target-gcc",
                tool_environment={},
                nodes={
                    "application": dict(
                        type="component",
                        name="app",
                        deps=["ordinary", "sdk:selected"],
                        local_deps=["private"],
                        linker_fragments=["plugins.lf"],
                        srcs=["app.cpp"],
                        cxx_standard=20,
                    ),
                    "private": dict(
                        type="component",
                        name="private",
                        srcs=["private.c"],
                        deps=[],
                        defines=["PRIVATE_INTERFACE=1"],
                        alwayslink=True,
                    ),
                    "ordinary": dict(
                        type="cc",
                        name="ordinary",
                        srcs=["neutral.c"],
                        deps=[],
                        quote_includes=["neutral_include"],
                        system_includes=["generated"],
                        defines=["PUBLIC=1"],
                        local_defines=["PRIVATE=1"],
                    ),
                },
                roots=["application"],
            )
            commands = []

            def esp_idf_run(arguments, **kwargs):
                commands.append(arguments)
                if "-o" in arguments:
                    target = Path(arguments[arguments.index("-o") + 1])
                else:
                    target = Path(arguments[2])
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"artifact")
                from types import SimpleNamespace

                return SimpleNamespace(returncode=0)

            with (
                patch.object(build, "esp_idf_run", esp_idf_run),
                patch.object(launch.subprocess, "run", esp_idf_run),
            ):
                build.esp_idf_plan_action(spec)
                for recipe in Path("plan/compile").rglob("*.json"):
                    unit = recipe.relative_to("plan").parts[1]
                    data = json.loads(recipe.read_text())
                    compilation.esp_idf_unit_action(
                        dict(
                            data,
                            output="objects/objects/"
                            + unit
                            + "/"
                            + Path(data["source"]).stem
                            + ".o",
                        )
                    )
                for recipe in Path("plan/archive").rglob("*.json"):
                    relative = Path(
                        *recipe.relative_to("plan/archive").parts[1:]
                    ).with_suffix("")
                    compilation.esp_idf_archive_action(
                        dict(
                            json.loads(recipe.read_text()),
                            output=str(Path("archives") / relative),
                        )
                    )
                compile_commands = [args for args in commands if "-c" in args]
                self.assertEqual(len(compile_commands), 4)
                application = next(
                    args for args in compile_commands if "app.cpp" in args
                )
                ordinary = next(
                    args for args in compile_commands if "neutral.c" in args
                )
                self.assertIn("-iquoteneutral_include", application)
                self.assertIn("-isystemgenerated", application)
                self.assertIn("-DPUBLIC=1", application)
                self.assertIn("-DPRIVATE_INTERFACE=1", application)
                self.assertNotIn("-DPRIVATE_INTERFACE=1", ordinary)
                self.assertNotIn("-DPRIVATE=1", application)
                self.assertIn("-DPRIVATE=1", ordinary)
                self.assertTrue(
                    any(
                        Path(arg).name == "source.o"
                        for args in commands
                        if "rcsD" in args
                        for arg in args
                    )
                )
                self.assertTrue(
                    any("-std=gnu++20" in args for args in compile_commands)
                )
                self.assertFalse(
                    any("poison" in value for args in commands for value in args)
                )
                index = json.loads((root / "index.json").read_text())
                self.assertEqual(index["fragments"], ["plugins.lf"])
                self.assertTrue(any(item["alwayslink"] for item in index["ordinary"]))
                self.assertTrue(
                    all(
                        not Path(value).is_absolute()
                        for value in index["archives"].values()
                    )
                )
                relocated = root / "relocated"
                (root / "archives").rename(relocated)
                build.esp_idf_link_action(
                    dict(
                        spec,
                        archives=str(relocated),
                        elf=str(root / "app.elf"),
                        map=str(root / "app.map"),
                    )
                )
                link = commands[-1]
                self.assertNotIn("-Wl,--POISON", link)
                self.assertIn("-Wl,--start-group", link)
                self.assertIn("-Wl,--push-state,--whole-archive", link)
                self.assertIn("-Wl,--pop-state", link)
                self.assertTrue(any(str(relocated) in value for value in link))


if __name__ == "__main__":
    unittest.main()
