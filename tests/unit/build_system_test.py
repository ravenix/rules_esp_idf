"""Build-system selection and explicit SDK dependency projection contracts."""

import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from esp_idf.private.importer import (
    build_system,
    cmake,
    inputs,
    lock_import,
    model,
    ninja,
)


class EspIdfConfigureEnvironmentTest(unittest.TestCase):
    def test_tool_exports_cannot_enable_cmake_source_acquisition(self):
        class EspIdfProbeComplete(Exception):
            pass

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sdk = root / "sdk"
            (sdk / "tools/cmakev2").mkdir(parents=True)
            (sdk / "tools/cmakev2/idf.cmake").touch()
            requirements = root / "requirements.txt"
            requirements.touch()
            partitions = root / "partitions.csv"
            partitions.write_text("factory,app,factory,0x10000,0x100000\n")
            config = dict(
                defaults=[],
                defaults_paths=[],
                kconfig_root_paths=[],
                cmake_inputs={str(partitions): "partitions.csv"},
            )
            args = Namespace(
                repo=sdk,
                sdk=sdk,
                requirements=requirements,
                component=[],
                managed_components=None,
                build_system="v2",
                configurations={"build": config},
                chip="esp32c5",
                work_dir=root / "work",
                compiler=root / "target-gcc",
                cmake=root / "cmake",
                ninja=root / "ninja",
                tool_environment=dict(
                    IDF_COMPONENT_MANAGER="1",
                    IDF_COMPONENT_CHECK_NEW_VERSION="1",
                    IDF_SKIP_CHECK_SUBMODULES="0",
                ),
            )

            def esp_idf_configure(command, **kwargs):
                self.assertIn("-S", command)
                self.assertIn("-DCMAKE_DISABLE_FIND_PACKAGE_Git=TRUE", command)
                self.assertEqual(kwargs["env"]["IDF_COMPONENT_MANAGER"], "0")
                self.assertEqual(kwargs["env"]["IDF_COMPONENT_CHECK_NEW_VERSION"], "0")
                self.assertEqual(kwargs["env"]["IDF_SKIP_CHECK_SUBMODULES"], "1")
                raise EspIdfProbeComplete()

            with (
                patch.object(lock_import.subprocess, "check_output", return_value="12"),
                patch.object(
                    lock_import.subprocess, "run", side_effect=esp_idf_configure
                ),
                self.assertRaises(EspIdfProbeComplete),
            ):
                lock_import.esp_idf_refresh(args)

    def test_import_lock_check_preserves_exact_pins_and_line_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            requirements = Path(temporary) / "requirements.txt"
            requirements.write_text(
                "example[extra]==1.0; python_version < '1' \\n    --hash=sha256:ignored\nother>=2\n"
            )
            session = lock_import.EspIdfImportSession(
                Namespace(requirements=requirements)
            )
            with patch.object(
                lock_import.importlib.metadata, "version", return_value="1.0"
            ) as version:
                session.requirements()
                version.assert_called_once_with("example")
            with patch.object(
                lock_import.importlib.metadata, "version", return_value="1.0.0"
            ):
                with self.assertRaisesRegex(
                    ValueError, "differs from requirements lock: example"
                ):
                    session.requirements()


class EspIdfImportedProjectConfigurationTest(unittest.TestCase):
    def test_imported_metadata_comes_from_native_cmake_without_a_version_override(self):
        actual = dict(project_name='recovery "stage"', project_version="release-" + "x" * 40)
        request = dict(project_name=None, project_version="")
        self.assertEqual(lock_import.esp_idf_project_metadata(request, True, actual), actual)
        self.assertEqual(lock_import.esp_idf_project_metadata(dict(project_version="other"), True, actual), actual)
        for invalid in (None, [], dict(actual, project_name=""), dict(actual, project_version=None)):
            with self.subTest(metadata=invalid), self.assertRaisesRegex(ValueError, "valid native project metadata"):
                lock_import.esp_idf_project_metadata(request, True, invalid)
        explicit = dict(project_name="native", project_version="1")
        self.assertEqual(lock_import.esp_idf_project_metadata(explicit, False), explicit)

    def test_imported_config_preparation_uses_only_its_explicit_defaults_and_definitions(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sdk = root / "sdk"
            sdk.mkdir()
            (sdk / "version.txt").write_text("v6.1")
            session = lock_import.EspIdfImportSession(Namespace(chip="esp32c5"))
            session.roots = {"$IDF": sdk}
            session.build = root / "output"
            session.profile_name = "build"
            session.backend = SimpleNamespace(name="v2")
            session.components = {"extra": root / "extra"}
            session.defaults = {"build": [root / "boot.defaults"]}
            session.config = dict(kconfig_root_paths=["own/Kconfig", "own/project"], kconfig_root_roles=["component", "project"])
            with patch.object(lock_import, "esp_idf_configure") as configure:
                session.prepare_import_configuration()
            request = configure.call_args.args[0]
            self.assertEqual(request["defaults"], [str(root / "boot.defaults")])
            self.assertEqual(request["kconfigs"], ["own/Kconfig"])
            self.assertEqual(request["project_kconfigs"], ["own/project"])
            self.assertEqual(set(request["outputs"]), {"config", "header", "cmake", "json"})
            self.assertEqual(request["outputs"]["config"], str(session.build / "sdkconfig"))


class EspIdfActionInputsTest(unittest.TestCase):
    def test_cmake_scopes_include_textual_and_relative_inputs_without_sdk_fallback(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sdk, build = root / "sdk", root / "build"
            files = {
                "components/a/include/api.h": '#include "../detail/body.c"',
                "components/a/detail/body.c": '#include "leaf.inc"',
                "components/a/detail/leaf.inc": "/* text */",
                "components/a/src/main.c": "#include LOCAL_FILE",
                "components/a/src/selected.c": "/* macro included */",
                "components/a/src/.git": "gitdir: metadata",
                "components/b/private.h": "/* unrelated component */",
            }
            for name, text in files.items():
                path = sdk / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            build.mkdir()
            scopes = inputs.EspIdfInputScopes(
                ninja.EspIdfPaths({"$IDF": sdk, "$GEN": build})
            )
            result = scopes.compile(
                ["$IDF/components/a/include", "$GEN/config"],
                ["$IDF/components/a/src/main.c"],
            )
            self.assertEqual(
                set(result),
                {
                    "$IDF/" + name
                    for name in files
                    if "/a/" in name and not name.endswith("/.git")
                },
            )
            self.assertFalse(any("/b/" in name for name in result))
            with self.assertRaisesRegex(ValueError, "No native producer"):
                scopes.file(build / "unknown.h")
            (build / "config").mkdir()
            (build / "config/sdkconfig.h").touch()
            (build / "config/sdkconfig.json").write_text("{}")
            self.assertEqual(scopes.directory("$GEN/config"), [])
            fresh = inputs.EspIdfInputScopes(
                ninja.EspIdfPaths({"$IDF": sdk, "$GEN": build})
            )
            (build / "config/unmodeled.inc").touch()
            with self.assertRaisesRegex(ValueError, "No native producer"):
                fresh.directory("$GEN/config")
            with self.assertRaisesRegex(ValueError, "Missing CMake"):
                scopes.directory("$IDF/missing")

    def test_generator_contract_retains_cmake_lists_and_ninja_implicit_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sdk, build = root / "sdk", root / "build"
            names = [
                "tools/ldgen/ldgen.py",
                "tools/ldgen/helper.py",
                "a.lf",
                "b.lf",
                "implicit.data",
            ]
            for name in names:
                path = sdk / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            build.mkdir()
            scopes = inputs.EspIdfInputScopes(
                ninja.EspIdfPaths({"$IDF": sdk, "$GEN": build})
            )
            tool = root / "objdump"
            tool.touch()
            edges = [
                dict(
                    inputs=[],
                    implicit=[str(sdk / "implicit.data")],
                    variables={
                        "COMMAND": f'python {sdk}/tools/ldgen/ldgen.py --fragments-list "{sdk}/a.lf;{sdk}/b.lf" --objdump {tool} --output {build}/sections.ld'
                    },
                )
            ]
            recipe = scopes.command(edges, "ldgen.py")
            self.assertEqual(recipe["script"], "$IDF/tools/ldgen/ldgen.py")
            self.assertEqual(set(recipe["inputs"]), {"$IDF/" + name for name in names})
            # Artifact-dependent fragments/libraries are selected at analysis,
            # never baked into the generator's unconditional tool inputs.
            scoped = scopes.command(edges, "ldgen.py", ["$IDF/b.lf"])
            self.assertNotIn("$IDF/b.lf", scoped["inputs"])
            self.assertIn("$IDF/a.lf", scoped["inputs"])

    def test_input_membership_never_changes_compile_settings_or_source_identity(self):
        import copy

        profile = dict(
            components={
                "esp-idf/a/liba.a": dict(
                    groups=[
                        dict(
                            srcs=["$IDF/a.c"],
                            inputs=["$IDF/a.h"],
                            options=[],
                            includes=[],
                            defines=[],
                        )
                    ],
                    members=["$IDF/a.c"],
                    object_archives=[],
                )
            }
        )
        before = model.esp_idf_pack({"app": profile})
        changed = copy.deepcopy(profile)
        changed["components"]["esp-idf/a/liba.a"]["groups"][0]["inputs"].append(
            "$IDF/added.h"
        )
        after = model.esp_idf_pack({"app": changed})
        self.assertEqual(before["settings"], after["settings"])
        self.assertEqual(
            next(iter(before["components"].values()))["groups"][0]["srcs"],
            next(iter(after["components"].values()))["groups"][0]["srcs"],
        )


class EspIdfBuildSystemTest(unittest.TestCase):
    def test_direct_target_links_are_strong_without_promoting_optional_interfaces(self):
        target = dict(
            dependencies=[dict(id="vfs", backtrace=0), dict(id="poison", backtrace=1)],
            backtraceGraph=dict(
                commands=["target_link_libraries", "idf_component_optional_requires"],
                nodes=[dict(command=0), dict(command=0, parent=2), dict(command=1)],
            ),
        )
        links = cmake.esp_idf_target_link_requirements(
            target, {"vfs": "filesystem", "poison": "unselected"}
        )
        self.assertEqual(links, ["filesystem"])
        profile = dict(
            common_components=[],
            sdk_components={
                "stdio": dict(public=[], private=[], link=links),
                "filesystem": dict(public=[], private=[]),
                "unselected": dict(public=[], private=[]),
            },
        )
        self.assertEqual(
            model.esp_idf_sdk_closure(profile, ["stdio"]), ["stdio", "filesystem"]
        )
        self.assertEqual(
            model.esp_idf_sdk_closure(profile, ["stdio"], public_only=True), ["stdio"]
        )

    def test_explicit_selection_is_required_and_never_falls_back(self):
        with tempfile.TemporaryDirectory() as temporary:
            sdk = Path(temporary)
            for value in ("", "auto", "unknown"):
                with self.assertRaisesRegex(ValueError, "Explicit"):
                    build_system.esp_idf_build_system(sdk, value)
            with self.assertRaisesRegex(ValueError, "unavailable"):
                build_system.esp_idf_build_system(sdk, "v1")
            v1 = sdk / "tools/cmake/project.cmake"
            v1.parent.mkdir(parents=True)
            v1.touch()
            self.assertEqual(build_system.esp_idf_build_system(sdk, "v1").name, "v1")
            with self.assertRaisesRegex(ValueError, "v2 is unavailable"):
                build_system.esp_idf_build_system(sdk, "v2")
            v2 = sdk / "tools/cmakev2/idf.cmake"
            v2.parent.mkdir(parents=True)
            v2.touch()
            self.assertEqual(build_system.esp_idf_build_system(sdk, "v1").name, "v1")
            self.assertEqual(build_system.esp_idf_build_system(sdk, "v2").name, "v2")
            with self.assertRaisesRegex(ValueError, "Explicit"):
                build_system.esp_idf_build_system(sdk)

    def test_manifest_configuration_must_converge_without_unresolved_symbols(self):
        for backend in (build_system.EspIdfCmakeV1(), build_system.EspIdfCmakeV2()):
            with tempfile.TemporaryDirectory() as temporary:
                build = Path(temporary)
                (build / "config").mkdir()
                (build / "config/sdkconfig.json").write_text('{"FEATURE": true}')
                context = build / "bazel-manifest-context.json"
                context.write_text(
                    json.dumps(dict(config={}, manifests=1, missing=["FEATURE"]))
                )
                self.assertTrue(backend.reconfigure(build))
                self.assertFalse(context.exists())
                context.write_text(
                    json.dumps(dict(config={"FEATURE": True}, manifests=1, missing=[]))
                )
                self.assertFalse(backend.reconfigure(build))
                context.write_text(
                    json.dumps(
                        dict(config={"FEATURE": True}, manifests=1, missing=["UNKNOWN"])
                    )
                )
                with self.assertRaisesRegex(
                    ValueError, "Unresolved manifest Kconfig conditions: UNKNOWN"
                ):
                    backend.reconfigure(build)
                self.assertFalse(backend.reconfigure(build))

    def test_only_the_empty_executable_generator_can_be_omitted(self):
        build = Path("/build")
        edge = dict(
            outputs=["project_elf_src_esp32c6.c", "/build/project_elf_src_esp32c6.c"],
            variables={
                "COMMAND": "cd /build && /cmake/bin/cmake -E touch /build/project_elf_src_esp32c6.c"
            },
        )
        self.assertTrue(cmake._esp_idf_empty_executable_source(edge, build))
        for command in (
            "echo nonempty > /build/project_elf_src_esp32c6.c && /cmake/bin/cmake -E touch /build/project_elf_src_esp32c6.c",
            "cd /elsewhere && /cmake/bin/cmake -E touch /build/project_elf_src_esp32c6.c",
        ):
            with self.subTest(command=command):
                self.assertFalse(
                    cmake._esp_idf_empty_executable_source(
                        dict(edge, variables={"COMMAND": command}), build
                    )
                )
        self.assertFalse(
            cmake._esp_idf_empty_executable_source(
                dict(edge, outputs=["other.c"]), build
            )
        )

    def test_each_backend_requires_its_own_complete_requirement_metadata(self):
        description = {
            "build_component_info": {
                "a": dict(
                    reqs=["b"],
                    managed_reqs=["b", "c"],
                    priv_reqs=["d"],
                    managed_priv_reqs=[],
                )
            }
        }
        result = build_system.EspIdfCmakeV1().requirements(None, description)
        self.assertEqual(result, {"a": {"public": ["b", "c"], "private": ["d"]}})
        with (
            tempfile.TemporaryDirectory() as temporary,
            self.assertRaises(FileNotFoundError),
        ):
            build_system.EspIdfCmakeV2().requirements(Path(temporary), description)
        del description["build_component_info"]["a"]["priv_reqs"]
        with self.assertRaises(KeyError):
            build_system.EspIdfCmakeV1().requirements(None, description)

    def test_old_description_uses_exported_upstream_properties(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            component = dict(
                COMPONENT_DIR=["/sdk/components/a"],
                COMPONENT_TYPE=["LIBRARY"],
                INCLUDE_DIRS=["include", ""],
                REQUIRES=["b", ""],
                PRIV_REQUIRES=[""],
                MANAGED_REQUIRES=["b", "c"],
                MANAGED_PRIV_REQUIRES=["d"],
                FILE=["/build/esp-idf/a/liba.a"],
            )
            (root / "sdk-component-properties.json").write_text(
                json.dumps(dict(components={"a": component}, common=["b", ""]))
            )
            backend = build_system.EspIdfCmakeV1()
            description = backend.description(root, {"build_components": ["a"]})
            self.assertEqual(description["common_component_reqs"], ["b"])
            self.assertEqual(
                description["build_component_info"]["a"]["file"],
                "/build/esp-idf/a/liba.a",
            )
            self.assertEqual(
                description["build_component_info"]["a"]["include_dirs"], ["include"]
            )
            self.assertEqual(
                backend.requirements(root, description),
                {"a": dict(public=["b", "c"], private=["d"])},
            )
            self.assertIs(backend.description(root, description), description)
            del component["PRIV_REQUIRES"]
            (root / "sdk-component-properties.json").write_text(
                json.dumps(dict(components={"a": component}, common=[]))
            )
            with self.assertRaises(KeyError):
                backend.description(root, {})

    def test_ninja_implicit_outputs_are_paths_without_separator_tokens(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "build.ninja"
            path.write_text(
                "build generated.c | /build/generated.c: CUSTOM_COMMAND\n  COMMAND = cmake -E touch /build/generated.c\n"
            )
            edge = ninja.esp_idf_ninja_edges(path)[0]
            self.assertEqual(edge["outputs"], ["generated.c", "/build/generated.c"])

    def test_direct_memory_preprocessing_preserves_exact_upstream_flags(self):
        command = [
            "cd",
            "/build",
            "&&",
            "/compiler/riscv32-esp-elf-gcc",
            "-C",
            "-P",
            "-x",
            "c",
            "-E",
            "-o",
            "/build/ld/memory.ld",
            "-I",
            "/build/config",
            "-I",
            "/sdk/ld",
            "/sdk/ld/esp32c3/memory.ld.in",
        ]
        values = cmake._esp_idf_linker_preprocessor_arguments(command, Path("/build"))
        self.assertEqual(
            values,
            dict(
                SOURCE="/sdk/ld/esp32c3/memory.ld.in",
                TARGET="/build/ld/memory.ld",
                CONFIG_DIR="/build/config",
                LD_DIR="/sdk/ld",
            ),
        )
        for index, value in ((1, "/elsewhere"), (4, "-DCHANGED=1")):
            changed = list(command)
            changed[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                cmake._esp_idf_linker_preprocessor_arguments(changed, Path("/build"))
        renamed = list(command)
        renamed[10] = "/build/ld/custom.ld"
        self.assertEqual(
            cmake._esp_idf_linker_preprocessor_arguments(renamed, Path("/build"))[
                "TARGET"
            ],
            renamed[10],
        )
        self.assertIsNone(
            cmake._esp_idf_linker_preprocessor_arguments(["unrelated"], Path("/build"))
        )

    def test_link_projection_keeps_only_selected_components_and_owned_inputs(self):
        from esp_idf.private.runtime.build import esp_idf_selected_profile

        keys = {name: "esp-idf/" + name + "/lib" + name + ".a" for name in ("a", "b")}
        profile = dict(
            components={key: name for name, key in keys.items()},
            sdk_components={
                name: {"root": "$IDF/components/" + name} for name in ("a", "b")
            },
            link=[
                keys["a"],
                keys["b"],
                "-Wl,--wrap=only_b",
                "$IDF/components/b/blob.a",
                "-Wl,--shared",
            ],
            link_owners=["a", "b", "b", "a", ["a", "b"]],
            fragments=["$IDF/components/a/linker.lf", "$IDF/components/b/linker.lf"],
            ldgen_libraries=list(keys.values()),
        )
        selected = {"a": True}
        result = esp_idf_selected_profile(profile, selected, {keys["a"]: "archive"})
        self.assertEqual(result["link"], [keys["a"], "-Wl,--shared"])
        self.assertEqual(result["fragments"], ["$IDF/components/a/linker.lf"])
        self.assertEqual(result["ldgen_libraries"], [keys["a"]])
        self.assertEqual(selected, {"a": True})
        self.assertEqual(len(profile["link"]), 5)

    def test_link_option_ownership_preserves_groups_shared_and_global_options(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            records = root / "sdk-link-options"
            records.mkdir()
            sdk = root / "sdk"
            (records / "a.txt").write_text(
                str(sdk / "components/a")
                + "\nSHELL:-u shared\nSHELL:LINKER:--own-a\nSHELL:-u global_symbol\n"
            )
            (records / "b.txt").write_text(
                str(sdk / "components/b")
                + '\nSHELL:-u shared\nLINKER:--global\nSHELL:-u "own b"\n'
            )
            (records / "global.txt").write_text(
                str(sdk / "components/a")
                + "\nSHELL:-L /compiler/not-a-model-root -Wl,--global\n-u\nglobal_symbol\n"
            )
            profile = dict(
                sdk_components={
                    name: {"root": "$IDF/components/" + name} for name in ("a", "b")
                },
                common_closure=[],
                link=[
                    "-u",
                    "shared",
                    "-Wl,--own-a",
                    "-Wl,--global",
                    "-u",
                    "own b",
                    "-u",
                    "global_symbol",
                ],
                link_owners=[""] * 8,
            )
            paths = ninja.EspIdfPaths({"$IDF": sdk, "$PROJECT": root / "project"})
            cmake.esp_idf_link_option_owners(root, profile, paths)
            self.assertEqual(
                profile["link_owners"],
                [["a", "b"], ["a", "b"], "a", "", "b", "b", "", ""],
            )
            profile["link_owners"] = [""] * 8
            profile["common_closure"] = ["a"]
            cmake.esp_idf_link_option_owners(root, profile, paths)
            self.assertEqual(profile["link_owners"], ["", "", "", "", "b", "b", "", ""])

    def test_nested_sdk_components_use_their_actual_owner(self):
        roots = {
            "$IDF/components/bootloader": "bootloader",
            "$IDF/components/bootloader/subproject/main": "main",
        }
        self.assertEqual(
            ninja.esp_idf_sdk_owner(
                "$IDF/components/bootloader/subproject/main/CMakeLists.txt", roots
            ),
            "main",
        )
        self.assertEqual(
            ninja.esp_idf_sdk_owner("$IDF/components/log/log.c", roots), "log"
        )

    def test_linker_recipes_follow_producers_without_script_name_or_role_dispatch(self):
        import shlex

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build, sdk = root / "build", root / "sdk"
            paths = ninja.EspIdfPaths({"$GEN": build, "$IDF": sdk})

            def preprocess(source, output):
                return dict(
                    variables={
                        "COMMAND": shlex.join(
                            [
                                "cmake",
                                "-DCC=gcc",
                                "-DSOURCE=" + source,
                                "-DTARGET=" + str(build / output),
                                "-DCFLAGS=-I" + str(build / "config"),
                                "-P",
                                str(
                                    sdk / "tools/cmake/linker_script_preprocessor.cmake"
                                ),
                            ]
                        )
                    }
                )

            self.assertEqual(
                cmake._esp_idf_linker_recipes(build, paths, []), ({}, {}, [])
            )
            edges = [
                preprocess(str(sdk / "custom.template"), "nested/template"),
                preprocess(str(build / "nested/template"), "arbitrary.ld"),
            ]
            recipes, names, ldgen = cmake._esp_idf_linker_recipes(build, paths, edges)
            self.assertEqual(
                recipes["$GEN/arbitrary.ld"]["source"], "$GEN/nested/template"
            )
            self.assertEqual(names["arbitrary.ld"], "$GEN/arbitrary.ld")
            self.assertFalse(ldgen)
            with self.assertRaisesRegex(ValueError, "Duplicate linker producer"):
                cmake._esp_idf_linker_recipes(build, paths, edges + edges[:1])
            cyclic = [
                preprocess(str(build / "b.ld"), "a.ld"),
                preprocess(str(build / "a.ld"), "b.ld"),
            ]
            with self.assertRaisesRegex(ValueError, "Cyclic or missing"):
                cmake._esp_idf_linker_recipes(build, paths, cyclic)

            def generate(template):
                return dict(
                    variables={
                        "COMMAND": shlex.join(
                            [
                                "python",
                                str(sdk / "tools/ldgen/ldgen.py"),
                                "--input",
                                template,
                                "--output",
                                str(build / "final.ld"),
                            ]
                        )
                    }
                )

            for source, stages in (
                (str(sdk / "static.in"), []),
                (str(build / "nested/template"), edges[:1]),
            ):
                recipes, _, _ = cmake._esp_idf_linker_recipes(
                    build, paths, stages + [generate(source)]
                )
                self.assertEqual(recipes["$GEN/final.ld"]["type"], "ldgen")
            with self.assertRaisesRegex(ValueError, "No native producer"):
                cmake._esp_idf_linker_recipes(
                    build, paths, [generate(str(build / "unknown"))]
                )

    def test_native_catalog_retains_real_main_and_exports_public_and_base_contexts(
        self,
    ):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build, sdk = root / "build", root / "sdk"
            build.mkdir()
            (build / "build.ninja").write_text("")
            archive = "esp-idf/main/libmain.a"
            description = dict(
                build_component_info={
                    "main": dict(
                        dir=str(sdk / "components/main"),
                        type="LIBRARY",
                        file=str(build / archive),
                        include_dirs=[],
                    )
                },
                common_component_reqs=[],
            )
            unused_archive = "esp-idf/unused/libunused.a"
            description["build_component_info"]["unused"] = dict(
                dir=str(root / "custom"),
                type="LIBRARY",
                file=str(build / unused_archive),
                include_dirs=[],
            )
            description["build_component_info"]["discovered_only"] = dict(
                dir=str(sdk / "components/discovered_only"),
                type="LIBRARY",
                file="",
                include_dirs=[],
            )
            (build / "project_description.json").write_text(json.dumps(description))
            reply = build / ".cmake/api/v1/reply"
            reply.mkdir(parents=True)
            (reply / "index-1.json").write_text(
                json.dumps(
                    dict(
                        reply={
                            "codemodel-v2": {
                                "jsonFile": "model.json",
                                "version": {"major": 2},
                            }
                        }
                    )
                )
            )
            groups = [
                dict(
                    language=language,
                    compileCommandFragments=[],
                    defines=[{"define": "BOOTLOADER_BUILD=1"}],
                )
                for language in ("C", "CXX")
            ]
            names = ["bazel_public_main", "bazel_public_unused", "bazel_context_base"]
            for name in names:
                (reply / (name + ".json")).write_text(
                    json.dumps(dict(compileGroups=groups))
                )
            (reply / "model.json").write_text(
                json.dumps(
                    dict(
                        configurations=[
                            dict(
                                targets=[
                                    dict(name=name, jsonFile=name + ".json")
                                    for name in names
                                ]
                            )
                        ]
                    )
                )
            )
            profile = dict(
                components={key: {"groups": []} for key in (archive, unused_archive)},
                link=[archive, unused_archive],
                link_owners=["main", "unused"],
                ldgen_libraries=[],
            )
            backend = SimpleNamespace(
                requirements=lambda *args: {
                    name: dict(public=[], private=[]) for name in ("main", "unused")
                }
            )
            paths = ninja.EspIdfPaths(
                {"$IDF": sdk, "$GEN": build, "$COMPONENT_unused": root / "custom"},
                owners={"$COMPONENT_unused": "unused"},
            )
            cmake.esp_idf_catalog_profile(
                build, profile, paths, backend, synthetic=False
            )
            self.assertIn(archive, profile["components"])
            self.assertEqual(profile["default_roots"], ["main"])
            self.assertEqual(profile["link"], [archive, unused_archive])
            self.assertIn(
                "BOOTLOADER_BUILD=1", profile["application_settings"]["C"]["defines"]
            )
            self.assertIn("CXX", profile["sdk_components"]["main"]["public_context"])
            self.assertIn("unused", profile["sdk_components"])
            self.assertNotIn("discovered_only", profile["sdk_components"])
            cmake.esp_idf_catalog_profile(
                build,
                profile,
                paths,
                backend,
                synthetic=False,
                default_components=["unused"],
            )
            self.assertEqual(profile["default_roots"], ["main", "unused"])
            # CMake retains the first (optional) backtrace when the same pair
            # is linked strongly later. The independent call record wins.
            (reply / "main-target.json").write_text(
                json.dumps(
                    dict(
                        artifacts=[dict(path=archive)],
                        dependencies=[dict(id="unused-id", backtrace=0)],
                        backtraceGraph=dict(
                            commands=[
                                "target_link_libraries",
                                "idf_component_optional_requires",
                            ],
                            nodes=[dict(command=0, parent=1), dict(command=1)],
                        ),
                    )
                )
            )
            (reply / "unused-target.json").write_text(
                json.dumps(dict(artifacts=[dict(path=unused_archive)]))
            )
            data = json.loads((reply / "model.json").read_text())
            data["configurations"][0]["targets"] += [
                dict(id="main-id", name="__idf_main", jsonFile="main-target.json"),
                dict(
                    id="unused-id", name="__idf_unused", jsonFile="unused-target.json"
                ),
            ]
            (reply / "model.json").write_text(json.dumps(data))
            cmake.esp_idf_catalog_profile(
                build, profile, paths, backend, synthetic=False
            )
            self.assertEqual(profile["sdk_components"]["main"]["link"], [])
            (build / "sdk-strong-links").mkdir()
            (build / "sdk-strong-links/main.txt").write_text("unused\nunused\n")
            cmake.esp_idf_catalog_profile(
                build, profile, paths, backend, synthetic=False
            )
            self.assertEqual(profile["sdk_components"]["main"]["link"], ["unused"])

    def test_native_harness_uses_scratch_hooks_and_bootloader_component_location(self):
        for backend in (build_system.EspIdfCmakeV1(), build_system.EspIdfCmakeV2()):
            with (
                self.subTest(backend=backend.name),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                component = root / "custom"
                component.mkdir()
                (component / "idf_component.yml").write_text('version: "1.0.0"\n')
                partitions = root / "partitions.csv"
                partitions.touch()
                source = root / "project"
                cmake.esp_idf_harness(
                    source,
                    {},
                    {"custom": component},
                    [],
                    {str(partitions): "partitions.csv"},
                    backend,
                    imported=True,
                )
                self.assertFalse((source / "components/bazel_application_base").exists())
                self.assertTrue((source / "bootloader_components").is_symlink())
                self.assertEqual((source / "bootloader_components").resolve(), source / "components")
                self.assertEqual(
                    (source / "bootloader_components/custom").resolve(), component
                )
                hook = (source / "project-hook.cmake").read_text()
                metadata = (source / "metadata.cmake").read_text()
                self.assertIn("cmake_language(DEFER", hook)
                self.assertIn('set(esp_idf_synthetic_components "")', metadata)
                self.assertIn("add_library(bazel_context_base", metadata)
                self.assertNotIn('component STREQUAL "main"', metadata)
                self.assertNotIn('bazel_manifest_dependencies("custom")', metadata)
                if backend.name == "v2":
                    self.assertIn("macro(idf_build_executable)", hook)
                    self.assertIn(
                        'idf_component_include("custom")\nbazel_manifest_dependencies("custom")',
                        hook,
                    )
                    self.assertIn("_idf_build_executable(${ARGV})", hook)

    def test_manifest_fixture_preserves_explicit_dependencies(self):
        from tests.support.image_fixture import esp_idf_prepare_image

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            esp_idf_prepare_image(
                root,
                version="5.4",
                chip="esp32c6",
                build_system="v1",
                manifest_probe=True,
            )
            build = (root / "app/components/image/BUILD.bazel").read_text()
            self.assertIn('"@fixture_components//:components"', build)
            self.assertIn('"@esp_idf_build//components:esp_wifi"', build)
            self.assertIn('"//app/neutral"', build)
            self.assertIn("esp_idf_dependency_group(", build)
            self.assertNotIn('"@esp_idf_build//components:esp_eth"', build)


class EspIdfPhysicalRootTest(unittest.TestCase):
    def test_declared_repository_symlink_normalizes_without_trusting_its_parent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            physical = root / "contents" / "sdk"
            (physical / "components").mkdir(parents=True)
            declared = root / "external" / "sdk"
            declared.parent.mkdir()
            declared.symlink_to(physical, target_is_directory=True)
            paths = ninja.EspIdfPaths({"$IDF": declared})
            self.assertEqual(
                paths.normalize(str(physical / "components" / "sample")),
                "$IDF/components/sample",
            )
            self.assertEqual(
                paths.normalize(str(declared / "components" / "sample")),
                "$IDF/components/sample",
            )
            with self.assertRaisesRegex(ValueError, "Unmapped absolute"):
                paths.normalize(str(root / "contents" / "unrelated"))


class EspIdfTemplateTest(unittest.TestCase):
    def test_strict_templates_preserve_cmake_and_assembly_syntax(self):
        from jinja2 import UndefinedError
        from esp_idf.private.importer.rendering import EspIdfTemplates

        templates = EspIdfTemplates()
        toolchain = templates.render("cmake/toolchain.cmake.j2", chip="esp32")
        self.assertIn("$ENV{IDF_PATH}/tools/cmake/toolchain-esp32.cmake", toolchain)
        assembly = templates.render(
            "asm/embedded.S.j2",
            symbol="x509_crt_bundle",
            binary_symbol="x509_crt_bundle",
            payload=bytes(range(18)),
            length=18,
        )
        self.assertIn('.rodata.embedded,"a",@progbits', assembly)
        self.assertIn(".byte 16,17\n", assembly)
        self.assertIn(".long 18\n", assembly)
        with self.assertRaises(UndefinedError):
            templates.render("cmake/toolchain.cmake.j2")
        for name in (
            "../toolchain.cmake.j2",
            "cmake/../cmake/toolchain.cmake.j2",
            "/cmake/toolchain.cmake.j2",
        ):
            with self.assertRaisesRegex(ValueError, "declared source"):
                templates.render(name)

    def test_manifest_document_preserves_order_quoting_and_empty_output(self):
        from esp_idf.private.importer.rendering import EspIdfTemplates

        templates = EspIdfTemplates()
        rendered = templates.render(
            "cmake/component_requirements.cmake.j2",
            versions=[("custom", "1.2.3")],
            properties=[
                ("custom", "REQUIRES", "ns;component"),
                ("custom", "PRIV_REQUIRES", 'quoted"name'),
            ],
        )
        self.assertEqual(
            rendered,
            'idf_component_set_property("custom" COMPONENT_VERSION "1.2.3")\n'
            'idf_component_set_property("custom" REQUIRES "ns\\;component" APPEND)\n'
            'idf_component_set_property("custom" PRIV_REQUIRES "quoted\\"name" APPEND)\n',
        )
        self.assertEqual(
            templates.render(
                "cmake/component_requirements.cmake.j2", versions=[], properties=[]
            ),
            "\n",
        )

    def test_complete_harness_files_preserve_frozen_contracts(self):
        import hashlib

        # The harness includes C/C++/ASM probes so native embedded assembly uses SDK settings.
        expected = {
            "none:False:False": "409c5bef85921d9e330f77fb9dc30c44c88b2bed8c54d4292225fe14d7996643",
            "none:False:True": "cbacc4f4c7c6d935a12730afb601d2e3735a092b61f019f46e237cf001498505",
            "v1:False:False": "7360e3515266856c07b294a6499ea44b1ef922c0101dc3eef7c8147b3dee2136",
            "v1:False:True": "2ac892ecf86a9f7b9f5221c8f9d5f261e5e298eb30c1f6da04c684d27a000f13",
            "v1:True:False": "6df422538bb1e7dfa86e9cbebb61a1112b1461e9014a3fa4405e3c2e456bc5c0",
            "v1:True:True": "638fd88435981472cf364fe974c266b84e8f9172a485080038754da5d1863dca",
            "v2:False:False": "2e49ba0a43740175db144eb9eb32b1896e0343a650967716589f38de3e50e4c3",
            "v2:False:True": "ab3b0220385dc62bc621dcb48f5d5765a03f494072e00180ed02e16e28f9f3d8",
            "v2:True:False": "a700a33a66493ed6adde1e166189740cd5bbdf98288403cad33a36053eb52b5a",
            "v2:True:True": "103402e17c66ac7d96c822124516e8afa4b2d193a95af0eefdb461c7b5f130c0",
        }
        for case, digest in expected.items():
            backend, imported, populated = case.split(":")
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                component = root / "custom"
                component.mkdir()
                (component / "idf_component.yml").write_text('version: "1.0.0"\n')
                kconfig = root / "Kconfig"
                kconfig.write_text("config TEST\n bool\n")
                partitions = root / "partitions.csv"
                partitions.touch()
                source = root / "project"
                selected = (
                    getattr(build_system, "EspIdfCmake" + backend.upper())()
                    if backend != "none"
                    else None
                )
                cmake.esp_idf_harness(
                    source,
                    {},
                    {"custom": component} if populated == "True" else {},
                    [kconfig] if populated == "True" else [],
                    {str(partitions): "partitions.csv"},
                    selected,
                    imported=imported == "True",
                )
                files = {}
                adapter_roots = {
                    str(Path(build_system.__file__).parent.absolute()),
                    str(Path(build_system.__file__).resolve().parent),
                }
                for path in source.rglob("*"):
                    if path.is_file() and not path.is_symlink():
                        content = path.read_text().replace(str(root), "$WORK")
                        for adapter_root in sorted(
                            adapter_roots, key=len, reverse=True
                        ):
                            content = content.replace(adapter_root, "$IMPORTER")
                        files[path.relative_to(source).as_posix()] = hashlib.sha256(
                            content.encode()
                        ).hexdigest()
                actual = hashlib.sha256(
                    json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest()
                self.assertEqual(actual, digest)


class EspIdfProjectArtifactTest(unittest.TestCase):
    def test_manual_v1_digest_metadata_is_exact_and_requires_a_local_binding(self):
        import shlex

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            key = root / "private.pem"
            derived = root / "secure-bootloader-key-256.bin"
            digest = shlex.join(["python", "-m", "espsecure", "digest-secure-bootloader", "--keyfile", str(derived),
                                 "-o", str(root / "bootloader-digest.bin"), str(root / "arbitrary.bin")])
            snapshot.edges.append(dict(rule="CUSTOM_COMMAND", outputs=[str(root / "bootloader-digest.bin")], variables={"COMMAND": digest}))
            kwargs = dict(signing_version=1, signing_keys=[key])
            with self.assertRaisesRegex(ValueError, "undeclared derived hardware key"):
                build_system.esp_idf_artifact_recipes(root, snapshot, **kwargs)
            image, policy = build_system.esp_idf_artifact_recipes(root, snapshot, manual_digest_key=derived, **kwargs)
            self.assertEqual(image, dict(arguments=["elf2image"]))
            self.assertEqual(policy["type"], "flash_region")
            with self.assertRaisesRegex(ValueError, "undeclared derived hardware key"):
                build_system.esp_idf_artifact_recipes(root, snapshot, manual_digest_key=root / "other.bin", **kwargs)
            for invalid in (dict(signing_version=2, signing_keys=[key]), dict(signing_version=1, signing_keys=[])):
                with self.assertRaisesRegex(ValueError, "requires a declared V1 key"):
                    build_system.esp_idf_artifact_recipes(root, snapshot, manual_digest_key=derived, **invalid)
            with self.assertRaisesRegex(ValueError, "inside the build tree"):
                build_system.esp_idf_artifact_recipes(root, snapshot, manual_digest_key=root.parent / "outside.bin", **kwargs)

    def test_native_signature_is_explicit_and_preserves_unsigned_conversion(self):
        import shlex

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            key = root / "private.pem"
            signature = shlex.join(["python", "-m", "espsecure", "sign-data", "--version", "2", "--keyfile", str(key),
                                    "-o", str(root / "signed.bin"), str(root / "arbitrary.bin")])
            snapshot.edges.append(dict(rule="CUSTOM_COMMAND", outputs=[str(root / ".signed_bin_timestamp")], variables={"COMMAND": signature}))
            image, policy = build_system.esp_idf_artifact_recipes(root, snapshot, signing_version=2, signing_keys=[key])
            self.assertEqual(image["arguments"], ["elf2image"])
            self.assertEqual(image["signature"], dict(version=2, output="signed.bin"))
            self.assertEqual(policy["type"], "flash_region")
            # The SDK bootloader may check only its final signed output.
            snapshot.edges[1]["variables"]["COMMAND"] = snapshot.edges[1]["variables"]["COMMAND"].replace("arbitrary.bin", "signed.bin")
            self.assertEqual(build_system.esp_idf_artifact_recipes(root, snapshot, signing_version=2, signing_keys=[key])[1], policy)
            with self.assertRaisesRegex(ValueError, "undeclared signing key"):
                build_system.esp_idf_artifact_recipes(root, snapshot, signing_version=2, signing_keys=[root / "another.pem"])
            snapshot.edges[-1]["variables"]["COMMAND"] = signature.replace("sign-data", "sign-data --hsm")
            with self.assertRaisesRegex(ValueError, "Unsupported native signature option"):
                build_system.esp_idf_artifact_recipes(root, snapshot, signing_version=2, signing_keys=[key])

    def snapshot(self, root, arguments, check, *, command_prefix=None):
        from types import SimpleNamespace

        prefix = command_prefix or ["python", "/declared/esptool.py"]
        import shlex

        command = shlex.join(
            [
                *prefix,
                *arguments,
                "-o",
                str(root / "arbitrary.bin"),
                str(root / "chosen.elf"),
            ]
        )
        checks = shlex.join(
            [
                "python",
                "/sdk/check_sizes.py",
                "--offset",
                "0x8000",
                *check,
                str(root / "arbitrary.bin"),
            ]
        )
        return SimpleNamespace(
            targets={
                "chosen": dict(
                    name="chosen",
                    type="EXECUTABLE",
                    artifacts=[dict(path="chosen.elf")],
                )
            },
            edges=[
                dict(variables={"COMMAND": command}),
                dict(variables={"COMMAND": checks}),
            ],
        )

    def test_tee_size_policy_binds_the_actual_declared_table_operand(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            table = root / "selected-table.bin"
            snapshot = self.snapshot(root, ["elf2image"], ["partition", "--type", "app", "--subtype", "tee_0", str(table)])
            _, policy = build_system.esp_idf_artifact_recipes(root, snapshot, tee_partition_table=table)
            self.assertEqual(policy, dict(type="tee_partition", subtype="tee_0"))
            with self.assertRaisesRegex(ValueError, "declared partition table"):
                build_system.esp_idf_artifact_recipes(root, snapshot, tee_partition_table=root / "other.bin")

    def test_image_arguments_and_region_come_from_commands_not_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            arguments = [
                "--chip",
                "esp32c5",
                "elf2image",
                "--flash-mode",
                "dio",
                "--min-rev-full",
                "7",
            ]
            snapshot = self.snapshot(root, arguments, ["bootloader", "0x1000"])
            image, policy = build_system.esp_idf_artifact_recipes(root, snapshot)
            self.assertEqual(image["arguments"], arguments)
            self.assertEqual(
                policy, dict(type="flash_region", offset=4096, limit=28672)
            )
            self.assertNotIn("role", image)

    def test_python_module_and_partition_check_protocol(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            arguments = [
                "--chip",
                "esp32c3",
                "elf2image",
                "--elf-sha256-offset",
                "0xb0",
            ]
            snapshot = self.snapshot(
                root,
                arguments,
                ["partition", "--type", "app", str(root / "partition-table.bin")],
                command_prefix=["python", "-m", "esptool"],
            )
            image, policy = build_system.esp_idf_artifact_recipes(root, snapshot)
            self.assertEqual(image["arguments"], arguments)
            self.assertEqual(policy, dict(type="app_partition"))
            constrained = self.snapshot(
                root,
                arguments,
                [
                    "partition",
                    "--type",
                    "app",
                    "--subtype",
                    "factory",
                    str(root / "partition-table.bin"),
                ],
            )
            with self.assertRaisesRegex(
                ValueError, "Unsupported SDK size-check producer"
            ):
                build_system.esp_idf_artifact_recipes(root, constrained)

    def test_missing_ambiguous_and_unsupported_producers_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            snapshot.edges.append(
                dict(
                    variables={
                        "COMMAND": "python /sdk/espsecure.py sign-data --keyfile secret.pem"
                    }
                )
            )
            with self.assertRaisesRegex(ValueError, "signing/encryption"):
                build_system.esp_idf_artifact_recipes(root, snapshot)
            snapshot.edges.pop()
            snapshot.targets["other"] = dict(
                name="other", type="EXECUTABLE", artifacts=[dict(path="other.elf")]
            )
            with self.assertRaisesRegex(ValueError, "one selected executable"):
                build_system.esp_idf_artifact_recipes(root, snapshot)
            self.assertEqual(
                build_system.esp_idf_artifact_recipes(root, snapshot, "chosen")[1][
                    "type"
                ],
                "flash_region",
            )
            snapshot.edges.pop()
            with self.assertRaisesRegex(ValueError, "size policy"):
                build_system.esp_idf_artifact_recipes(root, snapshot, "chosen")

    def test_ram_application_has_no_flash_size_check_producer(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            with self.assertRaisesRegex(ValueError, "RAM application has a flash size policy"):
                build_system.esp_idf_artifact_recipes(root, snapshot, ram_application=True)
            snapshot.edges.pop()
            image, policy = build_system.esp_idf_artifact_recipes(root, snapshot, ram_application=True)
            self.assertEqual(image, {"arguments": ["elf2image"]})
            self.assertEqual(policy, {"type": "ram_application"})
            with self.assertRaisesRegex(ValueError, "size policy"):
                build_system.esp_idf_artifact_recipes(root, snapshot)

    def test_ram_application_preserves_sdk_arguments_and_stamp_protocols(self):
        import shlex

        arguments = ["--chip", "esp32c3", "elf2image", "--min-rev-full", "3"]
        for prefix in (["python", "/declared/esptool.py"], ["python", "-m", "esptool"], ["esptool"]):
            with self.subTest(prefix=prefix), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                snapshot = self.snapshot(root, arguments, ["bootloader", "0x1000"], command_prefix=prefix)
                snapshot.edges.pop()
                conversion = snapshot.edges[0]
                conversion["outputs"] = [str(root / ".bin_timestamp")]
                conversion["variables"]["COMMAND"] += (
                    " && " + shlex.join(["cmake", "-E", "md5sum", str(root / "arbitrary.bin")])
                    + " > " + shlex.quote(str(root / ".bin_timestamp"))
                )
                self.assertEqual(
                    build_system.esp_idf_artifact_recipes(root, snapshot, ram_application=True),
                    (dict(arguments=arguments), dict(type="ram_application")),
                )

    def test_ram_application_still_requires_one_conversion_and_known_producers(self):
        for case, error in (
            ("missing", "one selected elf2image producer"),
            ("ambiguous", "one selected elf2image producer"),
            ("side_command", "Unsupported image producer command"),
            ("competing", "Unsupported competing image producer"),
            ("signing", "signing/encryption"),
        ):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
                snapshot.edges.pop()
                if case == "missing":
                    snapshot.edges.clear()
                elif case == "ambiguous":
                    command = snapshot.edges[0]["variables"]["COMMAND"].replace("arbitrary.bin", "other.bin")
                    snapshot.edges.append(dict(variables={"COMMAND": command}))
                elif case == "side_command":
                    snapshot.edges[0]["variables"]["COMMAND"] += " && patch_image arbitrary.bin"
                elif case == "competing":
                    snapshot.edges.append(dict(rule="CUSTOM_COMMAND", outputs=[str(root / "arbitrary.bin")],
                        variables={"COMMAND": "patch_image arbitrary.bin"}))
                else:
                    snapshot.edges.append(dict(variables={"COMMAND": "python /sdk/espsecure.py sign-data"}))
                with self.assertRaisesRegex(ValueError, error):
                    build_system.esp_idf_artifact_recipes(root, snapshot, ram_application=True)

    def test_image_producer_allows_stamps_but_rejects_unknown_side_commands(self):
        import shlex

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            conversion = snapshot.edges[0]
            conversion["outputs"] = [str(root / ".bin_timestamp")]
            original = conversion["variables"]["COMMAND"]
            for stamp, outputs in (
                (".bin_timestamp", [".bin_timestamp"]),
                ("arbitrary.bin.md5sum", ["arbitrary.bin"]),
            ):
                conversion["outputs"] = [str(root / name) for name in outputs]
                metadata = (
                    " && "
                    + shlex.join(["cmake", "-E", "md5sum", str(root / "arbitrary.bin")])
                    + " > "
                    + shlex.quote(str(root / stamp))
                )
                conversion["variables"]["COMMAND"] = (
                    shlex.join(["cd", str(root)]) + " && " + original + metadata
                )
                self.assertEqual(
                    build_system.esp_idf_artifact_recipes(root, snapshot)[0],
                    dict(arguments=["elf2image"]),
                )
            for suffix in (
                " && patch_image arbitrary.bin",
                " && cmake -E echo replaced > "
                + shlex.quote(str(root / "arbitrary.bin")),
            ):
                with (
                    self.subTest(suffix=suffix),
                    self.assertRaisesRegex(
                        ValueError, "Unsupported image producer command"
                    ),
                ):
                    conversion["variables"]["COMMAND"] = original + suffix
                    build_system.esp_idf_artifact_recipes(root, snapshot)
            conversion["variables"]["COMMAND"] = original
            snapshot.edges[1]["variables"]["COMMAND"] += " && patch_image arbitrary.bin"
            with self.assertRaisesRegex(
                ValueError, "Unsupported image producer command"
            ):
                build_system.esp_idf_artifact_recipes(root, snapshot)

    def test_image_output_cannot_have_an_unimported_producer(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            snapshot.edges.append(
                dict(
                    rule="CUSTOM_COMMAND",
                    outputs=[str(root / "arbitrary.bin")],
                    variables={"COMMAND": "patch_image arbitrary.bin"},
                )
            )
            with self.assertRaisesRegex(
                ValueError, "Unsupported competing image producer"
            ):
                build_system.esp_idf_artifact_recipes(root, snapshot)

    def test_image_producers_resolve_relative_paths_after_directory_changes(self):
        import shlex

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "esp-idf/esptool_py").mkdir(parents=True)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            conversion, check = snapshot.edges
            conversion["outputs"] = ["image.stamp"]
            conversion["variables"]["COMMAND"] = (
                "cd esp-idf/esptool_py && "
                + conversion["variables"]["COMMAND"].replace(str(root) + "/", "../../")
                + " && cmake -E touch ../../image.stamp"
                + " && cd ../.. && cmake -E touch image.stamp"
            )
            check["variables"]["COMMAND"] = (
                "cd esp-idf && "
                + check["variables"]["COMMAND"].replace(str(root) + "/", "../")
            )
            self.assertEqual(
                build_system.esp_idf_artifact_recipes(root, snapshot),
                (dict(arguments=["elf2image"]), dict(type="flash_region", offset=4096, limit=28672)),
            )
            conversion["variables"]["COMMAND"] = conversion["variables"]["COMMAND"].replace(
                "touch ../../image.stamp", "touch image.stamp", 1
            )
            with self.assertRaisesRegex(ValueError, "Unsupported image producer command"):
                build_system.esp_idf_artifact_recipes(root, snapshot)
            # Absolute operands retain the same imported recipe after a native
            # component-directory change, including Windows cd /D spelling.
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            for edge in snapshot.edges:
                edge["variables"]["COMMAND"] = (
                    shlex.join(["cd", "/D", str(root / "esp-idf/esptool_py")])
                    + " && " + edge["variables"]["COMMAND"]
                )
            self.assertEqual(
                build_system.esp_idf_artifact_recipes(root, snapshot)[0],
                dict(arguments=["elf2image"]),
            )

    def test_image_producer_directories_cannot_escape_the_build(self):
        import shlex

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for directory in ("..", str(root.parent), "esp-idf/../../.."):
                snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
                snapshot.edges[0]["variables"]["COMMAND"] = (
                    shlex.join(["cd", directory]) + " && "
                    + snapshot.edges[0]["variables"]["COMMAND"]
                )
                with self.subTest(directory=directory), self.assertRaisesRegex(
                    ValueError, "Unsupported image producer command"
                ):
                    build_system.esp_idf_artifact_recipes(root, snapshot)

    def test_checksum_metadata_cannot_overwrite_the_selected_binary(self):
        import shlex

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = self.snapshot(root, ["elf2image"], ["bootloader", "0x1000"])
            binary = root / "chosen.elf.md5sum"
            for edge in snapshot.edges:
                edge["variables"]["COMMAND"] = edge["variables"]["COMMAND"].replace(
                    str(root / "arbitrary.bin"), str(binary)
                )
            snapshot.edges[0]["outputs"] = [str(binary)]
            snapshot.edges[0]["variables"]["COMMAND"] += (
                " && "
                + shlex.join(["cmake", "-E", "md5sum", str(root / "chosen.elf")])
                + " > "
                + shlex.quote(str(binary))
            )
            with self.assertRaisesRegex(
                ValueError, "Unsupported image producer command"
            ):
                build_system.esp_idf_artifact_recipes(root, snapshot)


class EspIdfNativeArchiveIdentityTest(unittest.TestCase):
    def test_native_member_names_come_from_declared_ninja_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sources = [str(root / name / "unit.c") for name in ("first", "second")]
            outputs = ["native/first/unit.c.obj", "native/second/custom.member"]
            snapshot = Namespace(model={"paths": {"source": str(root)}}, targets={}, edges=[
                *[dict(rule="C_COMPILER__fixture", inputs=[source], outputs=[output]) for source, output in zip(sources, outputs)],
                dict(rule="C_STATIC_LIBRARY_LINKER__fixture", inputs=outputs, outputs=["libmain.a"])])
            projection = cmake.EspIdfCmakeProjection(root, ninja.EspIdfPaths({"$IDF": root}), snapshot, "")
            projection.compiler_edges()
            projection.components = {}
            projection.component(dict(artifacts=[dict(path="libmain.a")], compileGroups=[dict(language="C")],
                sources=[dict(path=source, compileGroupIndex=0) for source in sources]))
            self.assertEqual(projection.components["libmain.a"]["member_names"],
                {"$IDF/first/unit.c": "unit.c.obj", "$IDF/second/unit.c": "custom.member"})


if __name__ == "__main__":
    unittest.main()
