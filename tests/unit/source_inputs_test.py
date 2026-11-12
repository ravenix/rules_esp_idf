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
                [["../textual/value.c"], ["../textual/value.c"], False],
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
