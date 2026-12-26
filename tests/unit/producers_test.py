"""Native producer extraction, execution and projected cache/input boundaries."""

import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from esp_idf.private.importer.harness import esp_idf_cmake_input_token
from esp_idf.private.importer.inputs import esp_idf_action_inputs
from esp_idf.private.importer.ninja import EspIdfPaths, esp_idf_ninja_edges
from esp_idf.private.importer.producers import (
    EspIdfProducerGraph,
    esp_idf_command_sequence,
    esp_idf_digest_metadata_sentinel,
    esp_idf_native_producers,
    esp_idf_verification_binding,
)
from esp_idf.private.runtime.build import esp_idf_generator_plan_action, esp_idf_native_requirements, esp_idf_producer_support
from esp_idf.private.runtime.producers import esp_idf_execute_producers, esp_idf_generator_action, esp_idf_timestamped_script


class EspIdfProducerTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.build = self.root / "build"
        self.build.mkdir()
        self.sdk = self.root / "sdk"
        self.sdk.mkdir()
        self.paths = EspIdfPaths({"$GEN": self.build, "$IDF": self.sdk, "$PYTHON": Path(sys.executable), "$CMAKE": self.root / "cmake"})

    def edge(self, outputs, inputs=(), command=None, **kwargs):
        return dict(outputs=list(outputs), inputs=list(inputs), implicit=[], order_only=[], validations=[], rule="CUSTOM_COMMAND" if command else "phony", variables={"COMMAND": command} if command else {}, **kwargs)

    def command(self, *args):
        return shlex.join([sys.executable, *map(str, args)])

    def test_cmake_input_tokens_depend_on_logical_path_not_inventory_position(self):
        inputs = {"source.csv": "layout/partitions.csv"}
        original = {source: esp_idf_cmake_input_token(relative) for source, relative in inputs.items()}
        inputs["another.pem"] = "ca.pem"
        updated = {source: esp_idf_cmake_input_token(relative) for source, relative in sorted(inputs.items())}
        self.assertEqual(original["source.csv"], updated["source.csv"])
        self.assertNotEqual(updated["another.pem"], updated["source.csv"])

    def test_native_fatfs_requires_cacheable_timestamps_for_both_generator_variants(self):
        for name in ("fatfsgen.py", "wl_fatfsgen.py"):
            with self.subTest(name=name):
                command = self.command(self.sdk / "components/fatfs" / name, self.sdk, "--output_file=" + str(self.build / "filesystem.bin"))
                recipe = esp_idf_command_sequence(command, self.build, self.paths)
                self.assertTrue(recipe[0]["file_metadata"])
                recipe = esp_idf_command_sequence(command + " --use_default_datetime", self.build, self.paths)
                self.assertIn("--use_default_datetime", recipe[0]["argv"])
                self.assertNotIn("file_metadata", recipe[0])

    def test_native_verification_key_uses_only_declared_public_file(self):
        private = self.sdk / "not_materialized_private.pem"
        public = self.sdk / "declared_public.bin"
        public.write_bytes(b"public verification material")
        paths = EspIdfPaths({"$GEN": self.build, "$IDF": self.sdk, "$PYTHON": Path(sys.executable),
                             "$CMAKE": self.root / "cmake", "$SIGNING_PUBLIC": public}, {"$SIGNING_KEY": private})
        paths.signing_version = 1
        output = self.build / "signature_verification_key.bin"
        edge = self.edge([str(output)], [str(private)], self.command("-m", "espsecure", "extract-public-key", "--keyfile", private, output))
        recipes = EspIdfProducerGraph(self.build, paths, [edge]).project(["$GEN/signature_verification_key.bin"])
        recipe = recipes["$GEN/signature_verification_key.bin"]
        self.assertEqual(recipe["inputs"], ["$SIGNING_PUBLIC"])
        self.assertEqual(recipe["commands"], [dict(argv=["$CMAKE", "-E", "copy", "$SIGNING_PUBLIC", "$GEN/signature_verification_key.bin"], cwd="$GEN")])
        self.assertNotIn("$SIGNING_KEY", repr(recipes))
        self.assertFalse(private.exists())

    def test_manual_reflash_metadata_projects_existence_without_deriving_a_key(self):
        for bits in (192, 256):
            values = dict(SECURE_BOOTLOADER_REFLASHABLE=True, SECURE_BOOT_BUILD_SIGNED_BINARIES=False,
                          **{"SECURE_BOOTLOADER_KEY_ENCODING_" + str(bits) + "BIT": True})
            sentinel = esp_idf_digest_metadata_sentinel(values, dict(version=1), self.build)
            self.assertEqual(sentinel.name, "secure-bootloader-key-" + str(bits) + ".bin")
            self.assertEqual(sentinel.read_bytes(), b"")
            sentinel.unlink()
            self.assertIsNone(esp_idf_digest_metadata_sentinel(dict(values, SECURE_BOOT_BUILD_SIGNED_BINARIES=True), dict(version=1), self.build))
            self.assertIsNone(esp_idf_digest_metadata_sentinel(values, None, self.build))
        with self.assertRaisesRegex(ValueError, "one SDK-resolved key encoding"):
            esp_idf_digest_metadata_sentinel(dict(SECURE_BOOTLOADER_REFLASHABLE=True), dict(version=1), self.build)

    def test_manual_v1_app_verification_uses_the_bound_declared_public_file(self):
        values = dict(SECURE_SIGNED_APPS_ECDSA_SCHEME=True, SECURE_BOOT_BUILD_SIGNED_BINARIES=False,
                      SECURE_BOOT_VERIFICATION_KEY="release/public_key.bin")
        public = str(self.root / "public.bin")
        binding = dict(version=1, public_key=public)
        resources = {public: "release/public_key.bin"}
        esp_idf_verification_binding(values, binding, resources, dict(type="app_partition"))
        with self.assertRaisesRegex(ValueError, "explicit native signing-key binding"):
            esp_idf_verification_binding(values, None, resources, dict(type="app_partition"))
        with self.assertRaisesRegex(ValueError, "differs from its bound public key"):
            esp_idf_verification_binding(values, binding, {str(self.root / "other.bin"): "release/public_key.bin"}, dict(type="app_partition"))
        with self.assertRaisesRegex(ValueError, "differs from its bound public key"):
            esp_idf_verification_binding(values, binding, {}, dict(type="app_partition"))
        esp_idf_verification_binding(dict(values, SECURE_BOOT_VERIFICATION_KEY=public), binding, {}, dict(type="app_partition"))
        # Native automatic extraction and the independent bootloader's inherited
        # public variable retain their separate, already explicit producer paths.
        esp_idf_verification_binding(dict(values, SECURE_BOOT_BUILD_SIGNED_BINARIES=True), None, {}, dict(type="app_partition"))
        esp_idf_verification_binding(values, None, {}, dict(type="flash_region"))

    def test_explicit_timestamp_is_utc_and_never_uses_host_ctime(self):
        script = self.sdk / "timestamp.py"
        output = self.root / "timestamp.txt"
        script.write_text('from datetime import datetime\nfrom pathlib import Path\nimport os, sys\nPath(sys.argv[1]).write_text(datetime.fromtimestamp(os.path.getctime("does-not-exist")).isoformat())\n')
        # Fixture input: Unix seconds for 2000-01-01 UTC, independent of host TZ.
        esp_idf_timestamped_script(946684800, str(script), [str(output)])
        self.assertEqual(output.read_text(), "2000-01-01T00:00:00")
        with self.assertRaises(FileNotFoundError):
            os.path.getctime("does-not-exist")

    def test_native_commands_preserve_quoted_operators_and_order(self):
        command = shlex.join(["cd", str(self.build)]) + " && " + self.command(self.sdk / "producer.py", "a && b", "x;y", "")
        commands = esp_idf_command_sequence(command, self.build, self.paths)
        self.assertEqual(commands, [dict(cwd="$GEN", argv=["$PYTHON", "$IDF/producer.py", "a && b", "x;y", ""])])
        for invalid in (command + " | echo x", command + "; echo x", self.command("-c") + " $(date)"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                esp_idf_command_sequence(invalid, self.build, self.paths)

    def test_phony_order_only_and_multi_output_dependencies_are_preserved(self):
        ninja = self.build / "build.ninja"
        ninja.write_text("build a b | c: CUSTOM_COMMAND\n  COMMAND = " + self.command(self.sdk / "a.py") + "\nbuild selected: phony a || b |@ c\n")
        edges = esp_idf_ninja_edges(ninja)
        self.assertEqual(edges[1]["order_only"], ["b"])
        self.assertEqual(edges[1]["validations"], ["c"])
        graph = EspIdfProducerGraph(self.build, self.paths, edges)
        graph.resolve("$GEN/selected")
        self.assertEqual(set(graph.recipes), {"$GEN/a", "$GEN/b", "$GEN/c"})
        self.assertIs(graph.recipes["$GEN/a"], graph.recipes["$GEN/b"])

    def test_cmake_source_sentinels_are_not_native_producers_or_undeclared_inputs(self):
        template = self.root / "undeclared-cmake/share/cmake/Modules/CMakeASMCompiler.cmake.in"
        source = self.sdk / "table.csv"
        source.write_text("factory,app,factory,,1M\n")
        sentinels = [self.edge([str(template)]), self.edge([str(source)])]
        native = self.edge(["table.bin"], [str(source)], self.command(self.sdk / "generate.py", source))
        graph = EspIdfProducerGraph(self.build, self.paths, sentinels + [native])
        recipe = graph.project(["$GEN/table.bin"])["$GEN/table.bin"]
        self.assertEqual(recipe["inputs"], ["$IDF/table.csv"])
        # Ignoring a no-op regeneration sentinel authorizes no foreign input.
        native["inputs"] = [str(template)]
        with self.assertRaisesRegex(ValueError, "Unmapped absolute path"):
            EspIdfProducerGraph(self.build, self.paths, sentinels + [native]).project(["$GEN/table.bin"])
        # Build-owned empty phony targets still participate in the dependency DAG.
        self.assertEqual(EspIdfProducerGraph(self.build, self.paths, [self.edge(["empty"])]).resolve("$GEN/empty"), [])

    def test_compilation_ordering_projects_generators_without_importing_objects(self):
        generator = self.edge(["header.h"], command=self.command(self.sdk / "generate.py"))
        compiler = self.edge(["object.obj"])
        compiler["rule"] = "C_COMPILER___idf_app_unscanned_"
        linker = self.edge(["library.a"], ["object.obj"])
        linker["rule"] = "C_STATIC_LIBRARY_LINKER___idf_app_"
        ordering = self.edge(["order"], ["header.h", "library.a"])
        graph = EspIdfProducerGraph(self.build, self.paths, [generator, compiler, linker, ordering])
        self.assertEqual(graph.compile_dependencies("$GEN/order"), ["$GEN/header.h"])
        self.assertEqual(set(graph.recipes), {"$GEN/header.h"})
        # A genuine generator input cannot silently cross the compile boundary.
        generator["inputs"] = ["object.obj"]
        with self.assertRaisesRegex(ValueError, "Unsupported native producer dependency"):
            EspIdfProducerGraph(self.build, self.paths, [generator, compiler]).resolve("$GEN/header.h")
        cyclic = [self.edge(["a"], ["b"]), self.edge(["b"], ["a"])]
        with self.assertRaisesRegex(ValueError, "Cyclic native producer ordering"):
            EspIdfProducerGraph(self.build, self.paths, cyclic).compile_dependencies("$GEN/a")

    def test_linker_script_outputs_are_owned_by_the_link_stage(self):
        generated = self.edge(["script.ld"], ["object.obj"], self.command(self.sdk / "ldgen.py"))
        compiler = self.edge(["object.obj"])
        compiler["rule"] = "C_COMPILER___idf_app_unscanned_"
        ordering = self.edge(["order"], ["script.ld"])
        graph = EspIdfProducerGraph(self.build, self.paths, [generated, compiler, ordering], ["$GEN/script.ld"])
        self.assertEqual(graph.compile_dependencies("$GEN/order"), [])
        self.assertEqual(graph.recipes, {})
        with self.assertRaisesRegex(ValueError, "Unsupported native producer dependency"):
            graph.resolve("$GEN/script.ld")
        # Real native extraction gets its stage boundary from model bindings,
        # without guessing .ld suffixes or generator script names.
        profile = {"components": {}, "linker": {"$GEN/script.ld": {}}}
        source = self.edge(["caller.obj"])
        source["order_only"] = ["order"]
        source["rule"] = "C_COMPILER___idf_caller_unscanned_"
        esp_idf_native_producers(self.build, self.paths, SimpleNamespace(edges=[generated, compiler, ordering, source]), profile)
        self.assertEqual(profile["producer_roots"]["compile"], [])
        self.assertEqual(profile["native_producers"], {})

    def test_object_order_aliases_allow_cmake_directories_and_keep_file_dependencies(self):
        directory = self.build / "esp-idf/log/CMakeFiles/__idf_log.dir"
        directory.mkdir(parents=True)
        header = self.edge(["header.h"], command=self.command(self.sdk / "generate.py"))
        # CMake embeds absolute probe-source paths below OBJECT_DIR. Logical
        # root substitution inside that suffix must not break directory ownership.
        compiler = self.edge([str(directory / self.sdk.relative_to(self.sdk.anchor) / "log.c.obj")])
        compiler["rule"] = "C_COMPILER____idf_log_"
        compiler["variables"] = {"OBJECT_DIR": str(directory)}
        ordering = self.edge(["order"], [str(directory), "header.h"])
        consumer = self.edge(["consumer.h"], command=self.command(self.sdk / "consume.py"))
        consumer["order_only"] = [str(directory)]
        graph = EspIdfProducerGraph(self.build, self.paths, [header, compiler, ordering, consumer])
        self.assertEqual(graph.compile_dependencies("$GEN/order"), ["$GEN/header.h"])
        self.assertEqual(set(graph.recipes), {"$GEN/header.h"})
        # Recognizing directory ordering must not authorize a direct generator
        # input, even after the same directory was visited through an alias.
        for logical in ("$GEN/consumer.h", graph.logical(str(directory))):
            with self.subTest(logical=logical), self.assertRaisesRegex(ValueError, "Missing native producer"):
                graph.resolve(logical)
        unrelated = self.build / "unrelated.dir"
        unrelated.mkdir()
        for missing in (directory / "missing.h", directory.parent / "missing.dir", unrelated):
            alias = self.edge(["missing_order"], [str(missing)])
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "Missing native producer"):
                EspIdfProducerGraph(self.build, self.paths, [compiler, alias]).compile_dependencies("$GEN/missing_order")
        compiler["variables"]["OBJECT_DIR"] = str(unrelated)
        alias = self.edge(["misbound_order"], [str(unrelated)])
        with self.assertRaisesRegex(ValueError, "Missing native producer"):
            EspIdfProducerGraph(self.build, self.paths, [compiler, alias]).compile_dependencies("$GEN/misbound_order")

    def test_native_partition_selection_uses_producer_arguments_and_keeps_flags(self):
        csv = self.root / "layout.input"
        csv.touch()
        paths = EspIdfPaths({"$GEN": self.build, "$IDF": self.sdk, "$PYTHON": Path(sys.executable), "$CMAKE_INPUT_0": csv})
        output = self.build / "layout/unusual.payload"
        edges = [self.edge([str(output)], [str(csv)], self.command(self.sdk / "arbitrary.py", "--extra-partition-subtypes", "data,vendor,0x40", "--", csv, output)), self.edge(["partition_table_bin"], [str(output)])]
        profile = {"components": {}}
        esp_idf_native_producers(self.build, paths, SimpleNamespace(edges=edges), profile)
        self.assertEqual(profile["artifacts"][0]["source"], "$CMAKE_INPUT_0")
        self.assertIn("--extra-partition-subtypes", profile["native_producers"][profile["artifacts"][0]["output"]]["commands"][0]["argv"])

    def test_generator_ordering_excludes_compile_and_link_stages_but_keeps_generators(self):
        source = self.sdk / "data.txt"
        source.touch()
        header = self.edge(["header.h"], [str(source)], self.command(self.sdk / "generate.py"))
        header["order_only"] = ["order"]
        prerequisite = self.edge(["version.h"], command=self.command(self.sdk / "version.py"))
        compiler = self.edge(["object.obj"])
        compiler["rule"] = "C_COMPILER___idf_app_"
        linker = self.edge(["script.ld"], ["object.obj"], "/undeclared/link-stage-tool")
        ordering = self.edge(["order"], ["version.h", "object.obj", "script.ld"])
        edges = [header, prerequisite, compiler, linker, ordering]
        graph = EspIdfProducerGraph(self.build, self.paths, edges, ["$GEN/script.ld"])
        recipes = graph.project(["$GEN/header.h"])
        self.assertEqual(set(recipes), {"$GEN/header.h", "$GEN/version.h"})
        self.assertEqual(recipes["$GEN/header.h"]["dependencies"], ["$GEN/version.h"])
        self.assertEqual(recipes["$GEN/header.h"]["inputs"], ["$IDF/data.txt"])
        for field in ("inputs", "implicit", "validations"):
            with self.subTest(field=field):
                header[field] = ["object.obj"]
                with self.assertRaisesRegex(ValueError, "Unsupported native producer dependency"):
                    EspIdfProducerGraph(self.build, self.paths, edges, ["$GEN/script.ld"]).resolve("$GEN/header.h")
                header[field] = [str(source)] if field == "inputs" else []

    def test_sdk_partition_table_flash_registration_is_only_the_layout(self):
        source = self.sdk / "table.csv"
        source.touch()
        output = self.build / "partition_table/partition-table.bin"
        relative = "partition_table/partition-table.bin"
        edges = [self.edge([str(output)], [str(source)], self.command(self.sdk / "gen.py", "--", source, output)),
            self.edge(["partition_table_bin"], [str(output)])]
        for name in ("partition-table", "partition_table"):
            with self.subTest(name=name):
                (self.build / "flasher_args.json").write_text(json.dumps({
                    "flash_files": {"0x8000": relative},
                    name: dict(offset="0x8000", file=relative, encrypted="false"),
                }))
                profile = dict(components={})
                esp_idf_native_producers(self.build, self.paths, SimpleNamespace(edges=edges), profile)
                self.assertEqual(len(profile["artifacts"]), 1)
                artifact = profile["artifacts"][0]
                self.assertEqual(artifact["role"], "layout")
                self.assertEqual(artifact["source"], "$IDF/table.csv")
                self.assertEqual(artifact["output"], "$GEN/" + relative)

    def test_native_ota_uses_target_and_flash_metadata_without_visiting_device_target(self):
        output = self.build / "arbitrary/empty.payload"
        edges = [self.edge([str(output)], command=self.command(self.sdk / "native.py", "8192", output)),
            self.edge(["blank_ota_data"], [str(output)]),
            self.edge(["flash"], ["blank_ota_data"], "/undeclared/device-tool --write")]
        (self.build / "flasher_args.json").write_text(json.dumps(dict(
            flash_files={"0x9000": "arbitrary/empty.payload"},
            otadata=dict(offset="0x9000", file="arbitrary/empty.payload", encrypted="false"))))
        profile = dict(components={})
        esp_idf_native_producers(self.build, self.paths, SimpleNamespace(edges=edges), profile)
        self.assertEqual(profile["artifacts"], [dict(name="otadata", role="flash", binding="producer", validation=dict(size="exact", types=[1], subtypes=[0]), output="$GEN/arbitrary/empty.payload", offset=36864, encrypted=False)])
        self.assertEqual(list(profile["native_producers"]), ["$GEN/arbitrary/empty.payload"])
        (self.build / "flasher_args.json").write_text('{"flash_files": {}}')
        empty = dict(components={})
        esp_idf_native_producers(self.build, self.paths, SimpleNamespace(edges=edges), empty)
        self.assertEqual(empty["artifacts"], [])

    def test_arbitrary_flash_registrations_bind_sources_and_skip_native_image_builds(self):
        source = self.sdk / "payload.bin"
        source.write_bytes(b"source")
        edges = [self.edge(["generated/filesystem.bin"], command=self.command(self.sdk / "generator.py", self.build / "generated/filesystem.bin")),
            dict(outputs=["application.bin", "bootloader.bin"], inputs=["native.elf"], implicit=[], order_only=[], validations=[], rule="C_COMPILER__native", variables={})]
        (self.build / "flasher_args.json").write_text(json.dumps(dict(
            flash_files={"0x10000": "application.bin", "0x1000": "bootloader.bin", "0x30000": "generated/filesystem.bin", "0x40000": str(source)},
            app=dict(offset="0x10000", file="application.bin", encrypted="false"),
            bootloader=dict(offset="0x1000", file="bootloader.bin", encrypted="false"),
            filesystem=dict(offset="0x30000", file="generated/filesystem.bin", encrypted="false"),
            calibration=dict(offset="0x40000", file=str(source), encrypted="false"))))
        profile = dict(components={})
        esp_idf_native_producers(self.build, self.paths, SimpleNamespace(edges=edges), profile)
        self.assertEqual(list(profile["native_producers"]), ["$GEN/generated/filesystem.bin"])
        artifacts = {item["name"]: item for item in profile["artifacts"]}
        self.assertEqual(artifacts["app"]["binding"], "image")
        self.assertEqual(artifacts["bootloader"]["binding"], "image")
        self.assertEqual(artifacts["filesystem"]["validation"], dict(size="bounded", types=[1]))
        self.assertEqual(artifacts["calibration"]["source"], "$IDF/payload.bin")
        self.assertEqual(artifacts["calibration"]["binding"], "file")

    def test_registered_utility_output_uses_exact_file_operand_and_not_sentinel(self):
        output = self.build / "filesystem.bin"
        utility = self.edge(["component/CMakeFiles/arbitrary_generator"],
                            command=self.command(self.sdk / "not_a_known_generator.py", "8192", self.sdk, output))
        # A device target must never be decoded/executed while finding this binding.
        device = self.edge(["CMakeFiles/flash"], command="/undeclared/device-tool --write")
        targets = {"generator": dict(type="UTILITY", name="arbitrary_generator", paths=dict(build="component")),
                   "flash": dict(type="UTILITY", name="flash", paths=dict(build="."))}
        (self.build / "flasher_args.json").write_text(json.dumps(dict(
            flash_files={"0x30000": "filesystem.bin"},
            filesystem=dict(offset="0x30000", file="filesystem.bin", encrypted="false"))))
        profile = dict(components={})
        esp_idf_native_producers(self.build, self.paths, SimpleNamespace(edges=[utility, device], targets=targets), profile)
        self.assertEqual(profile["artifacts"][0]["binding"], "producer")
        self.assertEqual(list(profile["native_producers"]), ["$GEN/filesystem.bin"])
        self.assertEqual(profile["native_producers"]["$GEN/filesystem.bin"]["outputs"], ["$GEN/filesystem.bin"])

    def test_utility_output_binding_rejects_ambiguity_and_ignores_nonutility_commands(self):
        output = self.build / "filesystem.bin"
        edges = [self.edge(["CMakeFiles/first"], command=self.command(self.sdk / "create.py", output)),
                 self.edge(["CMakeFiles/second"], command=self.command(self.sdk / "consume.py", output))]
        targets = [dict(type="UTILITY", name=name, paths=dict(build=".")) for name in ("first", "second")]
        graph = EspIdfProducerGraph(self.build, self.paths, edges)
        with self.assertRaisesRegex(ValueError, "Ambiguous native publication producer"):
            graph.bind_publication_output("$GEN/filesystem.bin", targets)
        graph = EspIdfProducerGraph(self.build, self.paths, edges)
        graph.bind_publication_output("$GEN/filesystem.bin", [])
        self.assertNotIn("$GEN/filesystem.bin", graph.edges)

    def test_absent_native_ota_needs_no_flash_manifest(self):
        profile = dict(components={})
        esp_idf_native_producers(self.build, self.paths, SimpleNamespace(edges=[]), profile)
        self.assertEqual(profile["artifacts"], [])
        self.assertEqual(profile["native_producers"], {})

    def test_publication_script_and_package_are_inputs_without_native_depends(self):
        script = self.sdk / "partition_table/native.py"
        script.parent.mkdir()
        script.write_text("import helper\n")
        helper = script.with_name("helper.py")
        helper.write_text("VALUE = 1\n")
        recipe = dict(outputs=["$GEN/empty.bin"], dependencies=[], inputs=[],
            commands=[dict(cwd="$GEN", argv=["$PYTHON", "$IDF/partition_table/native.py", "8192", "$GEN/empty.bin"])])
        profile = dict(components={}, sdk_components={}, application_settings={}, linker={}, link=[], fragments=[], ldgen_libraries=[], native_producers={"$GEN/empty.bin": recipe})
        with patch("esp_idf.private.importer.inputs.esp_idf_kconfig_inputs", return_value=[]):
            esp_idf_action_inputs(self.build, profile, self.paths, SimpleNamespace(edges=[]), declared_files=[str(script), str(helper)])
        self.assertIn("$IDF/partition_table/native.py", recipe["inputs"])
        self.assertIn("$IDF/partition_table/helper.py", recipe["inputs"])

    def test_compile_include_scopes_exclude_publication_outputs_from_shared_index(self):
        header, payload = "$GEN/include/shared.h", "$GEN/include/initial.bin"
        recipes = {output: dict(outputs=[output], dependencies=[], inputs=[], commands=[]) for output in (header, payload)}
        group = dict(srcs=[], includes=["$GEN/include"])
        profile = dict(components={"library":dict(groups=[group])}, sdk_components={}, application_settings={}, linker={}, link=[], fragments=[], ldgen_libraries=[],
            native_producers=recipes, producer_roots=dict(compile=[header]))
        with patch("esp_idf.private.importer.inputs.esp_idf_kconfig_inputs", return_value=[]):
            esp_idf_action_inputs(self.build, profile, self.paths, SimpleNamespace(edges=[]), declared_files=[])
        self.assertIn(header, group["inputs"])
        self.assertNotIn(payload, group["inputs"])

    def test_generated_assembly_keeps_its_native_binary_dependency(self):
        from esp_idf.private.runtime.build import EspIdfPlanningSession
        from unittest.mock import Mock
        output = self.build / "bundle.S"
        output.touch()
        session = EspIdfPlanningSession({})
        session.roots = {"$GEN": str(self.build)}
        session.generated = self.build
        session.plan = SimpleNamespace(files={str(output)})
        session.profile = dict(native_producers={"$GEN/bundle.S": dict(outputs=["$GEN/bundle.S"], dependencies=["$GEN/bundle.bin"])})
        session.compile = Mock()
        session.sdk_source("$GEN/bundle.S", "component", dict(inputs=[]), dict(options=[], includes=[], defines=[]))
        self.assertIn(str(self.build / "bundle.bin"), session.compile.call_args.args[-1])

    def test_cycles_missing_outputs_and_foreign_tools_fail(self):
        edges = [self.edge(["a"], ["b"], self.command(self.sdk / "a.py")), self.edge(["b"], ["a"], self.command(self.sdk / "b.py"))]
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            EspIdfProducerGraph(self.build, self.paths, edges).resolve("$GEN/a")
        with self.assertRaisesRegex(ValueError, "Missing native producer"):
            EspIdfProducerGraph(self.build, self.paths, []).resolve("$GEN/missing.h")
        with self.assertRaisesRegex(ValueError, "executable|Unmapped"):
            esp_idf_command_sequence("/usr/bin/python script.py", self.build, self.paths)

    def test_native_python_retains_selected_packages_after_changing_directory(self):
        packages = self.root / "selected_packages"
        packages.mkdir()
        (packages / "esp_idf_fixture_selected_package.py").write_text("VALUE = 'selected runtime'\n")
        script = self.sdk / "producer.py"
        script.write_text("from pathlib import Path\nimport sys\nfrom esp_idf_fixture_selected_package import VALUE\nPath(sys.argv[1]).write_text(VALUE)\n")
        graph = EspIdfProducerGraph(self.build, self.paths, [self.edge(["result"], command=self.command(script, self.build / "result"))])
        relative = os.path.relpath(packages, Path.cwd())
        with patch.dict(os.environ, {"PYTHONPATH": relative}):
            esp_idf_execute_producers(graph.project(["$GEN/result"]), {"$GEN": str(self.build), "$IDF": str(self.sdk)}, self.root / "output")
            self.assertEqual(os.environ["PYTHONPATH"], relative)
        self.assertEqual((self.root / "output/result").read_text(), "selected runtime")

    def test_native_chain_executes_once_and_publishes_only_outputs(self):
        script = self.sdk / "producer.py"
        script.write_text("from pathlib import Path\nimport sys\nfor name in sys.argv[1:]:\n p=Path(name); p.parent.mkdir(parents=True, exist_ok=True); p.write_text('native')\n")
        first = self.edge(["bundle", "bundle.side"], [str(script)], self.command(script, self.build / "bundle", self.build / "bundle.side"))
        second = self.edge(["bundle.S"], ["bundle"], self.command(script, self.build / "bundle.S"))
        graph = EspIdfProducerGraph(self.build, self.paths, [first, second])
        recipes = graph.project(["$GEN/bundle.S"])
        destination = self.root / "outputs"
        roots = {token: path for path, token in self.paths.roots if token in ("$GEN", "$IDF", "$PYTHON")}
        esp_idf_execute_producers(recipes, roots, destination)
        self.assertEqual(sorted(path.name for path in destination.iterdir()), ["bundle", "bundle.S", "bundle.side"])
        self.assertEqual((destination / "bundle.S").read_text(), "native")
        self.assertFalse((self.build / "bundle").exists())

    def test_executor_rejects_escape_cycles_and_missing_artifacts(self):
        recipe = dict(outputs=["$GEN/missing"], commands=[], dependencies=[], inputs=[])
        roots = {"$GEN": str(self.build)}
        with self.assertRaisesRegex(ValueError, "did not create"):
            esp_idf_execute_producers({"$GEN/missing": recipe}, roots, self.root / "outputs")
        recipe["dependencies"] = ["$GEN/missing"]
        with self.assertRaisesRegex(ValueError, "Cyclic or missing"):
            esp_idf_execute_producers({"$GEN/missing": recipe}, roots, self.root / "outputs")

    def test_executor_rejects_symlinks_as_native_producer_outputs(self):
        source = self.sdk / "payload.bin"
        source.write_bytes(b"declared source")
        script = self.sdk / "producer.py"
        script.write_text("from pathlib import Path\nimport sys\nPath(sys.argv[1]).symlink_to(Path(sys.argv[2]).resolve())\n")
        edge = self.edge(["output.bin"], [str(script), str(source)], self.command(script, self.build / "output.bin", source))
        recipes = EspIdfProducerGraph(self.build, self.paths, [edge]).project(["$GEN/output.bin"])
        with self.assertRaisesRegex(ValueError, "regular output"):
            esp_idf_execute_producers(recipes, {"$GEN": str(self.build), "$IDF": str(self.sdk)}, self.root / "outputs")

    def test_native_path_comments_are_reproducible_across_scratch_directories(self):
        script = self.sdk / "producer.py"
        script.write_text("from pathlib import Path\nimport sys\np=Path(sys.argv[1]); p.write_text('Data converted from '+sys.argv[1])\n")
        graph = EspIdfProducerGraph(self.build, self.paths, [self.edge(["source.S"], [str(script)], self.command(script, self.build / "source.S"))])
        recipes = graph.project(["$GEN/source.S"])
        roots = {"$GEN": str(self.build), "$IDF": str(self.sdk)}
        for name in ("first", "second"):
            esp_idf_execute_producers(recipes, roots, self.root / name)
        self.assertEqual((self.root / "first/source.S").read_bytes(), (self.root / "second/source.S").read_bytes())
        self.assertEqual((self.root / "first/source.S").read_text(), "Data converted from ./source.S")

    def test_mapped_native_inputs_retain_their_project_filename(self):
        script = self.sdk / "producer.py"
        script.write_text("from pathlib import Path\nimport sys\nPath(sys.argv[2]).write_text(Path(sys.argv[1]).name)\n")
        data = self.root / "foreign_name.pem"
        data.write_text("payload")
        paths = EspIdfPaths({"$GEN": self.build, "$IDF": self.sdk, "$PYTHON": Path(sys.executable), "$CMAKE_INPUT_0": data})
        graph = EspIdfProducerGraph(self.build, paths, [self.edge(["name.txt"], [str(script), str(data)], self.command(script, data, self.build / "name.txt"))])
        recipes = graph.project(["$GEN/name.txt"])
        esp_idf_execute_producers(recipes, {"$GEN": str(self.build), "$IDF": str(self.sdk), "$CMAKE_INPUT_0": str(data)}, self.root / "output", input_names={"$CMAKE_INPUT_0": "ca_cert.pem"})
        self.assertEqual((self.root / "output/name.txt").read_text(), "ca_cert.pem")

    def test_component_references_preserve_availability_and_manifest_scope(self):
        manifests = {"root": dict(public=["espressif/mdns"], private=["vendor/private"])}
        available = {"espressif__mdns": {}, "vendor__private": {}}
        resolved = {"espressif/mdns": "espressif__mdns", "vendor/private": "vendor__private"}
        leaf = dict(type="import", all_components=False, identity="espressif/mdns", manifests=["root"])
        self.assertEqual(esp_idf_native_requirements(leaf, manifests, available, resolved), dict(public=["espressif__mdns"], local=[]))
        self.assertEqual(esp_idf_native_requirements(dict(leaf, all_components=True), manifests, available, resolved), dict(public=["espressif__mdns"], local=["vendor__private"]))
        with self.assertRaisesRegex(ValueError, "Unavailable manifest"):
            esp_idf_native_requirements(dict(leaf, identity="vendor/inactive"), manifests, available)
        with self.assertRaisesRegex(ValueError, "Unavailable manifest"):
            esp_idf_native_requirements(leaf, manifests, available, {})
        renamed = dict(leaf, identity="vendor/library")
        self.assertEqual(esp_idf_native_requirements(renamed, manifests, {"driver": {}}, {"vendor/library": "driver"}), dict(public=["driver"], local=[]))
        sdk = dict(type="import", sdk="sdk", all_components=True, candidates=["espressif__mdns", "inactive"])
        self.assertEqual(esp_idf_native_requirements(sdk, {}, available), dict(public=["espressif__mdns"], local=[]))

    def test_generator_plans_keep_unrelated_recipes_and_inactive_work_separate(self):
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(self.root)
        (self.build / "config").mkdir()
        (self.build / "config/sdkconfig.h").write_text("#define VALUE 1\n")
        recipes = {"$GEN/" + name + ".S": dict(outputs=["$GEN/" + name + ".S"], dependencies=[], commands=[dict(cwd="$GEN", argv=["$PYTHON", "$IDF/" + name + ".py"])], inputs=["$IDF/" + name + ".py"]) for name in ("a", "b", "inactive")}
        for name in ("a", "b", "inactive"):
            (self.sdk / (name + ".py")).write_text("pass\n")
        profile = dict(config_values={}, sdk_components={"a": dict(public=[], private=[]), "b": dict(public=[], private=[])}, common_components=[], default_closure=["a", "b"], components={"esp-idf/" + name + "/lib.a": name for name in ("a", "b", "inactive")}, native_producers=recipes)
        model = dict(profiles={"build": profile}, execution_roots={"$GEN": "build", "$IDF": "sdk", "$PYTHON": "__worker_python__"}, components={name: dict(groups=[dict(srcs=["$GEN/" + name + ".S"], inputs=[])]) for name in ("a", "b", "inactive")})
        spec = dict(model="model.json", directory="build", output="plan", nodes={}, roots=[], tool_environment={})
        def plan():
            Path("model.json").write_text(json.dumps(model))
            esp_idf_generator_plan_action(spec)
            return {path.relative_to("plan").as_posix(): path.read_bytes() for path in Path("plan/recipes").rglob("*.json")}
        first = plan()
        self.assertEqual(len(first), 3)  # Configuration copy plus two independent chains.
        self.assertFalse(any(b"inactive" in data for data in first.values()))
        recipes["$GEN/b.S"]["commands"][0]["argv"].append("changed")
        second = plan()
        changed = [name for name in first if first[name] != second[name]]
        self.assertEqual(len(changed), 1)
        self.assertIn(b"$IDF/b.py", second[changed[0]])
        for path in Path("plan/inputs").rglob("*.py"):
            self.assertNotIn("inactive", path.as_posix())

        # Declared filesystem metadata reaches only its producer recipe.
        spec["stage"] = "publication"
        profile["artifacts"] = [dict(role="flash", binding="producer", output="$GEN/" + name + ".S") for name in ("a", "b")]
        recipes["$GEN/a.S"]["commands"][0]["file_metadata"] = True
        with self.assertRaisesRegex(ValueError, "FATFS PRESERVE_TIME"):
            plan()
        # Explicit fixture epochs differ by one second, not a host clock read.
        spec["file_timestamp"] = 946684800
        first = plan()
        spec["file_timestamp"] += 1
        second = plan()
        changed = [name for name in first if first[name] != second[name]]
        self.assertEqual(len(changed), 1)
        self.assertIn(b"$IDF/a.py", second[changed[0]])

    def test_publication_recipe_excludes_unread_configuration_and_has_an_index(self):
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(self.root)
        (self.build / "sdkconfig").write_text("unrelated=1")
        script = self.sdk / "native.py"
        script.write_text("from pathlib import Path\nimport sys\nPath(sys.argv[1]).write_text('native command')\n")
        output = "$GEN/ota_data_initial.bin"
        recipe = dict(outputs=[output], dependencies=[], inputs=["$IDF/native.py"],
            commands=[dict(cwd="$GEN", argv=["$PYTHON", "$IDF/native.py", output])])
        profile = dict(native_producers={output: recipe}, artifacts=[dict(name="otadata", role="flash", binding="producer", validation=dict(size="exact", types=[1], subtypes=[0]), output=output, offset=36864, encrypted=False)])
        model = dict(execution_roots={"$GEN": "build", "$IDF": "sdk"}, profiles=dict(build=profile))
        path = self.root / "model.json"
        path.write_text(json.dumps(model))
        spec = dict(model=str(path), directory=str(self.build), output=str(self.root / "plan"), stage="publication", tool_environment={})
        esp_idf_generator_plan_action(spec)
        recipes = sorted((self.root / "plan/recipes").glob("*/recipe.json"))
        self.assertEqual(len(recipes), 2)
        native = next(path for path in recipes if path.parent.name != "index")
        before = native.read_bytes()
        projected = json.loads(before)
        self.assertEqual(projected["support"], [])
        esp_idf_generator_action(projected, self.root / "generated")
        esp_idf_generator_action(json.loads((self.root / "plan/recipes/index/recipe.json").read_text()), self.root / "generated")
        self.assertEqual((self.root / "generated/ota_data_initial.bin").read_text(), "native command")
        self.assertEqual(json.loads((self.root / "generated/index.json").read_text())["artifacts"], profile["artifacts"])
        (self.build / "sdkconfig").write_text("unrelated=2")
        esp_idf_generator_plan_action(spec)
        self.assertEqual(native.read_bytes(), before)

    def test_independent_publication_and_layout_projections_keep_stable_recipes(self):
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(self.root)
        (self.build / "sdkconfig").write_text("unread")
        source = self.sdk / "payload.bin"
        source.write_bytes(b"declared source")
        recipes = {"$GEN/"+name: dict(outputs=["$GEN/"+name], dependencies=[], inputs=[], commands=[dict(cwd="$GEN", argv=["$PYTHON", "$IDF/generator.py", name])]) for name in ("layout", "filesystem", "other")}
        artifacts = [dict(role="layout", binding="producer", output="$GEN/layout"), dict(role="flash", binding="producer", output="$GEN/filesystem")]
        artifacts.append(dict(role="flash", binding="file", source="$IDF/payload.bin", output="$GEN/copied.bin"))
        profile = dict(native_producers=recipes, artifacts=artifacts)
        model = dict(profiles=dict(build=profile), execution_roots={"$GEN":"build", "$IDF":"sdk"})
        def plan(stage):
            Path("model.json").write_text(json.dumps(model))
            esp_idf_generator_plan_action(dict(model="model.json", directory="build", output=stage, stage=stage, tool_environment={}))
            return {path.relative_to(stage).as_posix(): path.read_bytes() for path in Path(stage+"/recipes").rglob("*.json")}
        before = plan("publication")
        layout_before = plan("layout")
        self.assertEqual(len(layout_before), 1)
        self.assertTrue(all(b"filesystem" not in recipe and b"copied.bin" not in recipe for recipe in layout_before.values()))
        # Source bindings execute as copies through the same projected action contract.
        copy_recipe = next(json.loads(value) for value in before.values() if "copies" in json.loads(value))
        esp_idf_generator_action(copy_recipe, "copied")
        self.assertEqual(Path("copied/copied.bin").read_bytes(), b"declared source")
        artifacts.append(dict(role="flash", binding="producer", output="$GEN/other"))
        recipes["$GEN/other"]["commands"][0]["argv"].append("changed")
        after = plan("publication")
        for name, value in before.items():
            if "/index/" not in name:
                self.assertEqual(after[name], value)
        self.assertEqual(plan("layout"), layout_before)

    def test_publication_support_is_scoped_to_the_connected_closure(self):
        support = {"config/sdkconfig.json": "config-file", "sdkconfig": "defaults", "unrelated.txt": "other"}
        def recipe(argument):
            return {"$GEN/output": dict(inputs=[], commands=[dict(argv=["$PYTHON", "script.py", argument, "$GEN/output"], cwd="$GEN")])}
        self.assertEqual(esp_idf_producer_support(recipe("8192"), support), {})
        self.assertEqual(esp_idf_producer_support(recipe("--config=$GEN/config"), support), {"config/sdkconfig.json": "config-file"})
        self.assertEqual(esp_idf_producer_support(recipe("$GEN/sdkconfig"), support), {"sdkconfig": "defaults"})


if __name__ == "__main__":
    unittest.main()
