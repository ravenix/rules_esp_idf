"""Dependency completeness, context isolation and shared-work scaling."""

import contextlib
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from esp_idf.private.importer.inputs import EspIdfInputScopes
from esp_idf.private.importer.ninja import EspIdfPaths
from esp_idf.private.importer.source_inputs import (
    EspIdfFileInventory,
    EspIdfIncludeGraph,
    EspIdfTextualInputs,
)
from esp_idf.private.runtime.compilation import EspIdfCompilePlan
from esp_idf.private.runtime.source_index import esp_idf_source_index_action


@contextlib.contextmanager
def _esp_idf_workspace(contents):
    with tempfile.TemporaryDirectory() as temporary:
        previous = Path.cwd()
        os.chdir(temporary)
        try:
            for filename, content in contents.items():
                path = Path(filename)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(
                    content.encode() if isinstance(content, str) else content
                )
            yield Path(temporary)
        finally:
            os.chdir(previous)


class EspIdfSourceInputsTest(unittest.TestCase):
    def test_link_projection_keeps_arbitrary_script_inputs_and_opaque_fallbacks(self):
        from esp_idf.private.runtime.linking import esp_idf_link_inputs

        contents = {
            "sdk/root.ld": 'INCLUDE payload.c\n#include "../native/values.h"\n',
            "native/payload.c": "SECTIONS {}\n",
            "native/values.h": "#define VALUE 1\n",
            "native/unused.c": "int unused;\n",
            "native/extra.bin": b"\0opaque",
            "native/libm.a": b"\x7fELF native library",
        }
        with _esp_idf_workspace(contents):
            parser = EspIdfTextualInputs()
            sources = dict(files=list(contents), lto_files=[], native_files=[path for path in contents if path.startswith("native/")],
                           textual={path: parser.directives(path) for path in contents})
            ld_sources = dict(references={path: parser.records[path][3] for path in contents})
            profile = dict(link=["sdk/root.ld"], linker={}, fragments=[], ldgen_libraries=[])
            roots = {"$GEN": "config"}
            index = dict(linkopts=["-lm"], link_inputs=["native/extra.bin"], archives={})
            selected = esp_idf_link_inputs(profile, index, sources, ld_sources, roots)
            self.assertEqual(selected, {"native/payload.c", "native/values.h", "native/extra.bin", "native/libm.a"})
            self.assertEqual(esp_idf_link_inputs(profile, dict(index, opaque_link_inputs=True), sources, ld_sources, roots), set(sources["native_files"]))
            self.assertEqual(esp_idf_link_inputs(profile, index, dict(sources, lto_files=["native/libm.a"]), ld_sources, roots), set(sources["native_files"]))
            for opaque in (["@flags.rsp"], ["-Wl,-T,custom.data"], ["-fplugin=extra.bin"]):
                self.assertEqual(esp_idf_link_inputs(profile, dict(index, linkopts=opaque), sources, ld_sources, roots), set(sources["native_files"]))
            ld_sources["references"]["sdk/root.ld"] = (["missing.file"], False)
            self.assertEqual(esp_idf_link_inputs(profile, index, sources, ld_sources, roots), set(sources["native_files"]))
            ld_sources["references"]["sdk/root.ld"] = ([], True)
            self.assertEqual(esp_idf_link_inputs(profile, index, sources, ld_sources, roots), set(sources["native_files"]))

    def test_sdk_index_merges_without_original_sdk_inputs(self):
        contents = {"sdk/api.h": '#include "detail.inc"\n', "sdk/detail.inc": "#define API 1\n",
                    "sdk/script.data": "INCLUDE payload.any\n", "sdk/payload.any": "payload\n",
                    "src/unit.c": '#include "../sdk/api.h"\nint unit = 1;\n',
                    "config/textual_inputs.json": "{}", "generated/config/sdkconfig.h": "#define CONFIG_VALUE 1\n"}
        with _esp_idf_workspace(contents):
            Path("model.json").write_text(json.dumps({"execution_roots": {"$IDF": "sdk"}}))
            esp_idf_source_index_action(dict(static=True, files=["sdk"], directories=["sdk"], output="sdk.json"))
            for path in Path("sdk").iterdir():
                path.unlink()
            spec = dict(model="model.json", directory="config", generated="generated", base_index="sdk.json",
                        files=["src/unit.c"], native_files=["src/unit.c"], native_directories=[],
                        directories=["config", "generated"], textual_inputs="config/textual_inputs.json",
                        output="index.json", link_index="link.json")
            esp_idf_source_index_action(spec)
            first = Path("index.json").read_bytes()
            self.assertEqual(json.loads(first)["textual"]["sdk/api.h"], [["detail.inc"], False])
            self.assertEqual(json.loads(Path("link.json").read_text())["references"]["sdk/script.data"], [["payload.any"], False])
            Path("src/unit.c").write_text(contents["src/unit.c"].replace("unit = 1", "unit = 2"))
            esp_idf_source_index_action(spec)
            self.assertEqual(Path("index.json").read_bytes(), first)
            base = json.loads(Path("sdk.json").read_text())
            del base["textual"]["sdk/api.h"]
            Path("sdk.json").write_text(json.dumps(base))
            with self.assertRaisesRegex(ValueError, "complete textual records"):
                esp_idf_source_index_action(spec)

    def test_projected_index_preserves_membership_and_changes_only_with_directives(self):
        contents = {
            "src/a.c": '#include "../headers/api.h"\nint a = 1;\n',
            "headers/api.h": '#include "../data/value.inc"\n',
            "data/value.inc": "#define VALUE 1\n",
            "native_tree/detail.bin": b"\x00payload",
            "native_tree/lto.a": b"\0.gnu.lto_.opts",
            "native_tree/lto_notice.txt": "GNU .gnu.lto_ documentation\n",
            "generated/config/sdkconfig.h": "#define CONFIG_VALUE 1\n",
            "config/textual_inputs.json": "{}",
        }
        with _esp_idf_workspace(contents):
            Path("native_tree/empty").mkdir()
            Path("model.json").write_text(json.dumps({"execution_roots": {"$IDF": "sdk", "$GEN": "config"}}))
            spec = dict(model="model.json", directory="config", generated="generated", output="index.json",
                        files=["src/a.c", "headers/api.h", "data/value.inc", "native_tree"],
                        native_files=["src/a.c", "headers/api.h", "data/value.inc", "native_tree"],
                        directories=["native_tree", "config", "generated"], native_directories=["native_tree"],
                        textual_inputs="config/textual_inputs.json")
            esp_idf_source_index_action(spec)
            original = Path("index.json").read_bytes()
            Path("src/a.c").write_text(contents["src/a.c"].replace("a = 1", "a = 2"))
            Path("data/value.inc").write_text("#define VALUE 2\n")
            esp_idf_source_index_action(spec)
            self.assertEqual(Path("index.json").read_bytes(), original)
            planner_spec = dict(source_index="index.json", output="plan", directory="config", generated="generated", nodes={"app": dict(srcs=["src/a.c"])})
            with patch.object(Path, "read_bytes", side_effect=AssertionError("planner read a source body")):
                plan = EspIdfCompilePlan(planner_spec, {"components": {}}, {"$IDF": "sdk", "$GEN": "generated"})
                inputs = plan.inputs("src/a.c", [], [], [])
                self.assertIn("headers/api.h", inputs)
                self.assertIn("data/value.inc", inputs)
                plan.inputs("src/a.c", [], [], ["native_tree/empty"])
                self.assertEqual(plan.textual.reads, 0)
            Path("src/a.c").write_text('#include "../native_tree/detail.bin"\n')
            esp_idf_source_index_action(spec)
            self.assertNotEqual(Path("index.json").read_bytes(), original)
            Path("native_tree/new.inc").write_text("new member")
            esp_idf_source_index_action(spec)
            index = json.loads(Path("index.json").read_text())
            self.assertIn("native_tree/new.inc", index["native_files"])
            self.assertEqual(index["lto_files"], ["native_tree/lto.a", "native_tree/lto_notice.txt"])
            self.assertEqual(index["link_lto_files"], ["native_tree/lto.a"])
            self.assertNotIn("config/textual_inputs.json", index["files"])
            del index["textual"]["src/a.c"]
            Path("index.json").write_text(json.dumps(index))
            with self.assertRaisesRegex(ValueError, "records differ"):
                EspIdfCompilePlan(planner_spec, {"components": {}}, {})

    def test_opaque_compiler_modes_keep_native_link_bindings(self):
        contents = {"unit.c": "int unit;\n", "flags.rsp": "-flto\n", "custom.specs": "*cc1:\n-flto\n"}
        with _esp_idf_workspace(contents):
            Path("config").mkdir()
            Path("generated").mkdir()
            for i, options in enumerate(([], ["-flto"], ["@flags.rsp"], ["-specs=custom.specs"], ["-fplugin=custom.so"])):
                plan = EspIdfCompilePlan(dict(output="plan_" + str(i), directory="config", generated="generated", files=list(contents),
                    nodes={"app": dict(srcs=["unit.c"])}, objects="objects", compiler="gcc", tool_environment={}),
                    {"components": {}}, {"$IDF": "sdk", "$GEN": "generated"})
                plan.unit("unit.c", options, [], [], "unit")
                self.assertEqual(plan.opaque_link_inputs, bool(options))

    def test_factored_bindings_preserve_file_unions_without_duplicate_markers(self):
        contents = {f"src/{i}/unit.c": '#include "shared.h"\n' for i in range(12)}
        contents.update({f"include/header_{i}.h": "" for i in range(20)})
        contents["include/shared.h"] = '#include "header_0.h"\n'
        with _esp_idf_workspace(contents):
            Path("config").mkdir(); Path("generated").mkdir()
            spec = dict(output="plan", directory="config", generated="generated", files=list(contents),
                        nodes={"app": dict(srcs=[name for name in contents if name.endswith(".c")])},
                        compiler="target-gcc", tool_environment={}, objects="objects")
            plan = EspIdfCompilePlan(spec, {"components": {}}, {"$IDF": "sdk", "$GEN": "generated"})
            expected = {}
            for source in spec["nodes"]["app"]["srcs"]:
                key = hashlib.sha256(source.encode()).hexdigest()
                expected[key] = set(plan.inputs(source, ["include"], [], [])) | {source}
                plan.unit(source, [], ["include"], [], source)
            plan.finish()
            groups = {path.name: {str(file.relative_to(path)) for file in path.rglob("*") if file.is_file()}
                      for path in Path("plan/inputs").iterdir()}
            for unit, files in expected.items():
                actual = set().union(*(groups[binding.name] for binding in (Path("plan/bindings") / unit).iterdir()))
                source = next(file for file in files if file.endswith(".c"))
                self.assertEqual(actual | {source}, files)
            self.assertEqual(sum(map(len, groups.values())), len(set().union(*groups.values())))

    def test_native_archive_name_markers_preserve_order_and_object_paths(self):
        with _esp_idf_workspace({}):
            Path("config").mkdir(); Path("generated").mkdir()
            plan = EspIdfCompilePlan(dict(output="plan", directory="config", generated="generated", files=[], nodes={},
                compiler="target-gcc", tool_environment={}, objects="objects", archives="archives"),
                {"components": {}}, {"$IDF": "sdk", "$GEN": "config"})
            original = ["objects/second/unit.o", "objects/first/unit.o"]
            native = ["unit.c.obj", "unit.c.obj"]
            plan.archive("libmain.a", original, native)
            key = hashlib.sha256(b"libmain.a").hexdigest()
            recipe = json.loads((Path("plan/archive") / key / "libmain.a.json").read_text())
            self.assertEqual(recipe["members"], original)
            self.assertEqual(recipe["member_names"], native)
            self.assertTrue((Path("plan/member_names") / key / "0/unit.c.obj/second/unit.o").is_file())
            self.assertTrue((Path("plan/member_names") / key / "1/unit.c.obj/first/unit.o").is_file())

    @unittest.skipIf(
        os.name == "nt", "Symlink creation requires an explicit Windows capability"
    )
    def test_configure_source_links_bind_declared_originals_without_scratch_paths(self):
        with _esp_idf_workspace(
            {"sdk/library/error.c": "int error;\n", "outside.c": ""}
        ) as root:
            directory = root / "config/library"
            directory.mkdir(parents=True)
            link = directory / "error.c"
            link.symlink_to(root / "sdk/library/error.c")
            paths = EspIdfPaths({"$IDF": root / "sdk", "$GEN": root / "config"})
            scopes = EspIdfInputScopes(paths, [str(root / "sdk/library/error.c")])
            self.assertEqual(scopes.directory("$GEN/library"), ["$GEN/library/error.c"])
            self.assertEqual(
                scopes.configure_links, {"$GEN/library/error.c": "$IDF/library/error.c"}
            )
            link.unlink()
            link.symlink_to(root / "outside.c")
            with self.assertRaisesRegex(ValueError, "Unmapped absolute path"):
                EspIdfInputScopes(paths).file(link)

    def test_scopes_are_exact_prefix_ranges_and_reused(self):
        inventory = EspIdfFileInventory(["a/x.h", "ab/y.h", "a/deep/z.inc", "other"])
        self.assertEqual(inventory.scope("a"), {"a/x.h", "a/deep/z.inc"})
        self.assertIs(inventory.scope("a"), inventory.scope("a"))
        self.assertEqual(inventory.scope("."), inventory.files)
        self.assertFalse(inventory.scope("absent"))

    def test_one_read_retains_distinct_configure_and_compile_projections(self):
        text = '/*\n#include "comment.h"\n*/\n#/**/include "actual.inc"\n#if 0\n#include "conditional.c"\n#endif\n#include_next <next.h>\n.include "data.S"\n.incbin "data.bin"\n'
        with _esp_idf_workspace({"source.c": text, "binary": b'\0#include "ignored"'}):
            index = EspIdfTextualInputs()
            self.assertEqual(index.quoted("source.c"), ["comment.h", "conditional.c"])
            literals, dynamic = index.directives("source.c")
            self.assertEqual(
                literals,
                ["actual.inc", "conditional.c", "next.h", "data.S", "data.bin"],
            )
            self.assertTrue(dynamic)
            self.assertEqual(index.reads, 1)
            self.assertEqual(index.directives("binary"), ([], False))
            self.assertEqual(index.directives("source.c"), (literals, dynamic))
            self.assertEqual(index.reads, 2)
            self.assertFalse(index.records["source.c"][2])

    def test_native_windows_separators_have_the_same_prefix_membership(self):
        with patch("esp_idf.private.importer.source_inputs.os.sep", "\\"):
            inventory = EspIdfFileInventory(
                [r"C:\sdk\inc\api.h", r"C:\sdk\include\other.h"]
            )
            self.assertEqual(inventory.scope(r"C:\sdk\inc"), {"C:/sdk/inc/api.h"})
            self.assertIs(inventory.scope(r"C:\sdk\inc"), inventory.scope("C:/sdk/inc"))

    def test_closures_terminate_cycles_and_keep_ordered_search_contexts(self):
        contents = {
            "source.c": "#include <api.h>\n",
            "first/api.h": '#include "cycle.h"\n',
            "first/cycle.h": '#include "api.h"\n',
            "second/api.h": "#include FILE\n",
        }
        with _esp_idf_workspace(contents):
            graph = EspIdfIncludeGraph(frozenset(contents), EspIdfTextualInputs())
            found, dynamic = graph.roots(["source.c"], ["first", "second"])
            self.assertEqual(found, {"source.c", "first/api.h", "first/cycle.h"})
            self.assertFalse(dynamic)
            found, dynamic = graph.roots(["source.c"], ["second", "first"])
            self.assertEqual(found, {"source.c", "second/api.h"})
            self.assertTrue(dynamic)

    def test_declared_inventory_matches_walk_with_relative_textual_edges(self):
        contents = {
            "sdk/inc/shared.h": '#include "../textual/value.c"\n',
            "sdk/textual/value.c": "#define VALUE 1\n",
            "sdk/inc/nested/other.inc": "",
            "sdk/inc/BUILD.bazel": "",
            "sdk/inc/__pycache__/ignored": "",
        }
        with _esp_idf_workspace(contents) as root:
            paths = EspIdfPaths({"$IDF": root / "sdk"})
            original = EspIdfInputScopes(paths)
            declared = EspIdfInputScopes(paths, [str(root / name) for name in contents])
            expected = original.compile(["$IDF/inc"])
            self.assertEqual(declared.compile(["$IDF/inc"]), expected)
            self.assertIn("$IDF/textual/value.c", expected)
            self.assertEqual(declared.compile(["$IDF/absent"]), [])
            self.assertEqual(declared.compile(["$IDF/inc/../inc"]), expected)
            snapshot = declared.textual_snapshot()
            self.assertEqual(
                snapshot["$IDF/inc/shared.h"],
                [["../textual/value.c"], ["../textual/value.c"], False, ([], False), 0],
            )

    @unittest.skipIf(
        os.name == "nt", "Symlink creation requires an explicit Windows capability"
    )
    def test_scratch_alias_spelling_does_not_change_declared_membership(self):
        contents = {
            "original/include/api.h": '#include "../detail.inc"\n',
            "original/detail.inc": "",
        }
        with _esp_idf_workspace(contents) as root:
            (root / "s").symlink_to(root / "original", target_is_directory=True)
            paths = EspIdfPaths(
                {"$COMPONENT_example": root / "original"},
                {"$COMPONENT_example": root / "s"},
            )
            scopes = EspIdfInputScopes(paths, [str(root / name) for name in contents])
            self.assertEqual(
                scopes.compile(["$COMPONENT_example/include"]),
                ["$COMPONENT_example/detail.inc", "$COMPONENT_example/include/api.h"],
            )

    def test_many_units_share_header_work_hashes_and_keep_original_bindings(self):
        contents = {f"src/unit_{i}.c": '#include "shared.h"\n' for i in range(200)}
        contents.update(
            {
                "include/shared.h": '#include "cycle.h"\n#include MACRO\n',
                "include/cycle.h": '#include "shared.h"\n',
                "include/detail.inc": "",
                "unused/readme": "#include MACRO\n",
            }
        )
        with _esp_idf_workspace(contents):
            Path("config").mkdir()
            Path("generated").mkdir()
            spec = dict(
                output="plan",
                directory="config",
                generated="generated",
                objects="objects",
                archives="archives",
                files=list(contents),
                directories=["config", "generated"],
                native_files=list(contents),
                native_directories=[],
                nodes={
                    "app": dict(srcs=[name for name in contents if name.endswith(".c")])
                },
                compiler="target-gcc",
                tool_environment={},
            )
            plan = EspIdfCompilePlan(
                spec, {"components": {}}, {"$IDF": "sdk", "$GEN": "config"}
            )
            with patch(
                "esp_idf.private.runtime.compilation.hashlib.sha256",
                wraps=hashlib.sha256,
            ) as digest:
                for i in range(200):
                    source = f"src/unit_{i}.c"
                    common, extra = plan.resolve_inputs(source, ["include"], [], [])
                    self.assertEqual(common | extra, set(contents) - {"unused/readme"})
                    plan.unit(source, [], ["include"], [], source)
            self.assertLess(
                digest.call_count, 205
            )  # One identity per unit, shared set hashes once.
            self.assertLess(
                plan.graph.visits, 210
            )  # Shared cyclic header closure, independent of TU count.
            self.assertEqual(plan.textual.reads, 203)
            self.assertNotIn("unused/readme", plan.textual.records)

    def test_snapshot_reuse_reads_only_new_native_files_and_excludes_metadata(self):
        with _esp_idf_workspace(
            {
                "sdk/shared.h": '#include "detail.inc"\n',
                "sdk/detail.inc": "",
                "src/a.c": '#include "shared.h"\n',
            }
        ):
            Path("config").mkdir()
            Path("generated").mkdir()
            snapshot = {
                "$IDF/shared.h": [["detail.inc"], ["detail.inc"], False],
                "$IDF/detail.inc": [[], [], False],
            }
            Path("config/textual_inputs.json").write_text(json.dumps(snapshot))
            spec = dict(
                output="plan",
                directory="config",
                generated="generated",
                objects="objects",
                archives="archives",
                files=["sdk/shared.h", "sdk/detail.inc", "src/a.c"],
                directories=["config", "generated"],
                nodes={"app": dict(srcs=["src/a.c"])},
                compiler="target-gcc",
                tool_environment={},
                textual_inputs="config/textual_inputs.json",
            )
            plan = EspIdfCompilePlan(
                spec, {"components": {}}, {"$IDF": "sdk", "$GEN": "config"}
            )
            self.assertEqual(
                plan.inputs("src/a.c", ["sdk"], [], []),
                ["sdk/detail.inc", "sdk/shared.h"],
            )
            self.assertEqual(plan.textual.reads, 1)
            self.assertNotIn("config/textual_inputs.json", plan.files)

    def test_macro_header_file_operands_keep_exact_declared_transitive_bindings(self):
        contents = {"src/a.c": "#include MBEDTLS_CONFIG_FILE\n",
                    "outside/config.h": '#include "detail.inc"\n',
                    "outside/detail.inc": "#define VALUE 1\n", "outside/unused.h": "unused\n"}
        with _esp_idf_workspace(contents):
            Path("config").mkdir(); Path("generated").mkdir()
            plan = EspIdfCompilePlan(dict(output="plan", directory="config", generated="generated",
                files=list(contents), nodes={"app": dict(srcs=["src/a.c"])},
                compiler="target-gcc", tool_environment={}, objects="objects"),
                {"components": {}}, {"$IDF": "outside", "$GEN": "config"})
            definition = 'MBEDTLS_CONFIG_FILE="outside/config.h"'
            expected = {"outside/config.h", "outside/detail.inc"}
            self.assertEqual(set(plan.inputs("src/a.c", [], [], [], defines=[definition])), expected)
            for options in (["-D" + definition], ["-D", definition]):
                self.assertEqual(set(plan.inputs("src/a.c", [], options, [])), expected)
            self.assertEqual(plan.inputs("src/a.c", [], [], [], defines=['VERSION="outside/config.h"']), [])
            self.assertEqual(plan.inputs("src/a.c", [], [], []), [])
            plan.unit("src/a.c", [], [], [definition], "macro-header")
            plan.finish()
            actual = {str(file.relative_to(group)) for group in Path("plan/inputs").iterdir()
                      for file in group.rglob("*") if file.is_file()}
            self.assertEqual(actual - {"src/a.c"}, expected)
            recipe = next(Path("plan/compile").rglob("*.json"))
            self.assertEqual(json.loads(recipe.read_text())["macro_files"], {"MBEDTLS_CONFIG_FILE": "outside/config.h"})
            self.assertEqual([str(path.relative_to(Path("plan/macro_files"))) for path in Path("plan/macro_files").rglob("config.h")],
                [hashlib.sha256(b"macro-header").hexdigest() + "/MBEDTLS_CONFIG_FILE/outside/config.h"])
            self.assertEqual(plan.inputs("src/a.c", [], ["-D" + definition, "-UMBEDTLS_CONFIG_FILE"], []), [])

    def test_macro_scope_reuse_does_not_leak_forced_inputs_between_contexts(self):
        contents = {
            "src/a.c": "#include HEADER\n",
            "outside/forced.h": "#define VALUE 1\n",
        }
        with _esp_idf_workspace(contents):
            Path("config").mkdir()
            Path("generated").mkdir()
            spec = dict(
                output="plan",
                directory="config",
                generated="generated",
                files=list(contents),
                nodes={"app": dict(srcs=["src/a.c"])},
            )
            plan = EspIdfCompilePlan(
                spec, {"components": {}}, {"$IDF": "sdk", "$GEN": "config"}
            )
            self.assertIn(
                "outside/forced.h",
                plan.inputs("src/a.c", [], ["-include", "outside/forced.h"], []),
            )
            self.assertNotIn("outside/forced.h", plan.inputs("src/a.c", [], [], []))
            self.assertEqual(plan.expand("$IDF/header"), "sdk/header")
            self.assertEqual(plan.expand("$IDF/header"), "sdk/header")


if __name__ == "__main__":
    unittest.main()
