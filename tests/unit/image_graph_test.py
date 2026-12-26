"""Test graph reachability/comparison independently of Bazel execution."""

import json
from pathlib import Path
import tempfile
import unittest

from tests.support.cache_graph import EspIdfGraph
from tests.support.image_cache import esp_idf_difference, esp_idf_sdk_source_body_probe
from tests.support.graph_comparison import esp_idf_compile_records, esp_idf_normalizer


class EspIdfImageGraphTest(unittest.TestCase):
    def graph(self):
        paths = [
            "app/one.cpp",
            "app/shared.h",
            "one.o",
            "one.a",
            "image.elf",
            "image.bin",
            "bin/app/published/image.bin",
            "app/two.cpp",
            "two.o",
            "two.a",
        ]
        # Full paths in a single pathFragment are sufficient for this fixture;
        # Bazel's split-fragment representation is reconstructed by EspIdfGraph.
        artifacts = [{"id": index, "pathFragmentId": index} for index in range(1, 11)]
        fragments = [
            {"id": index, "label": path} for index, path in enumerate(paths, 1)
        ]
        dependencies = [[1, 2], [3], [4, 10], [5], [6], [8, 2], [9]]
        outputs = [3, 4, 5, 6, 7, 9, 10]
        mnemonics = [
            "CppCompile",
            "EspIdfArchive",
            "EspIdfLink",
            "EspIdfImage",
            "Symlink",
            "CppCompile",
            "EspIdfArchive",
        ]
        actions = [
            {
                "mnemonic": mnemonic,
                "targetId": 1,
                "actionKey": str(index),
                "outputIds": [output],
                "inputDepSetIds": [index],
                "arguments": [
                    "gcc",
                    "-c",
                    paths[0 if index == 1 else 7],
                    "-o",
                    paths[output - 1],
                ],
            }
            for index, (mnemonic, output) in enumerate(zip(mnemonics, outputs), 1)
        ]
        data = dict(
            artifacts=artifacts,
            pathFragments=fragments,
            targets=[dict(id=1, label="//app:probe")],
            actions=actions,
            depSetOfFiles=[
                dict(id=index, directArtifactIds=items)
                for index, items in enumerate(dependencies, 1)
            ],
        )
        with tempfile.TemporaryDirectory() as temporary:
            filename = Path(temporary) / "graph.json"
            filename.write_text(json.dumps(data))
            return EspIdfGraph(filename)

    def test_source_change_does_not_reach_other_compile(self):
        graph = self.graph()
        affected = graph.affected({"app/one.cpp"})
        compiles = [
            index
            for index in affected
            if graph.actions[index]["mnemonic"] == "CppCompile"
        ]
        self.assertEqual(compiles, [0])
        self.assertIn(4, affected)  # Published binary depends on the changed source.

    def test_archive_change_only_reaches_link_and_publication(self):
        graph = self.graph()
        affected = graph.affected({"one.a"})
        self.assertEqual(
            {graph.actions[index]["mnemonic"] for index in affected},
            {"EspIdfLink", "EspIdfImage", "Symlink"},
        )

    def test_shared_header_and_publication_reach_both_compiles(self):
        graph = self.graph()
        self.assertEqual(graph.affected({"app/shared.h"}), set(range(7)))
        self.assertEqual(graph.reachable("/app/published/"), set(range(7)))

    def test_key_comparison_detects_path_changes_and_private_flags(self):
        graph, changed = self.graph(), self.graph()
        changed.actions[0]["actionKey"] = "changed-private-options"
        self.assertEqual(
            esp_idf_difference(graph, changed), dict(removed=0, added=0, changed=1)
        )
        changed.paths[3] = "different-output.o"
        self.assertEqual(
            esp_idf_difference(graph, changed), dict(removed=1, added=1, changed=0)
        )

    def test_compile_records_preserve_multiplicity_and_flags(self):
        graph = self.graph()
        normalize = esp_idf_normalizer(dict(source_roots={}, contexts={}))
        record = esp_idf_compile_records(graph, {0}, normalize)
        graph.actions.append(dict(graph.actions[0]))
        duplicated = esp_idf_compile_records(graph, {0, 7}, normalize)
        self.assertEqual(sum(record.values()), 1)
        self.assertEqual(sum(duplicated.values()), 2)
        graph.actions[7]["arguments"] = ["gcc", "-O2", "-c", "app/one.cpp"]
        self.assertEqual(len(esp_idf_compile_records(graph, {0, 7}, normalize)), 2)

    def test_output_seed_normalization_preserves_explicit_user_seeds(self):
        graph = self.graph()
        normalize = esp_idf_normalizer(dict(source_roots={}, contexts={}))
        graph.actions[0]["arguments"].insert(1, "-frandom-seed=one.o")
        before = esp_idf_compile_records(graph, {0}, normalize)
        graph.paths[3] = "renamed.o"
        graph.actions[0]["arguments"][1] = "-frandom-seed=renamed.o"
        self.assertEqual(before, esp_idf_compile_records(graph, {0}, normalize))
        graph.actions[0]["arguments"][1] = "-frandom-seed=explicit-user-seed"
        self.assertNotEqual(before, esp_idf_compile_records(graph, {0}, normalize))

    def test_sdk_body_probe_restores_file_after_failed_query(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = (
                root
                / "output_base/external/rules_esp_idf++esp_idf+esp_idf_build_sources/components/esp_wifi/src/wifi_init.c"
            )
            source.parent.mkdir(parents=True)
            source.write_bytes(b"original SDK source")
            model = (
                root
                / "output_base/execroot/_main/bazel-out/fastbuild/bin/app/_esp_idf_internal/factory/model.json"
            )
            model.parent.mkdir(parents=True)
            model.write_bytes(b"original model")

            def failed_query(name):
                self.assertNotEqual(source.read_bytes(), b"original SDK source")
                raise RuntimeError("failed query")

            with self.assertRaisesRegex(RuntimeError, "failed query"):
                esp_idf_sdk_source_body_probe(root / "output_base", failed_query, None)
            self.assertEqual(source.read_bytes(), b"original SDK source")
            self.assertFalse(source.with_name("wifi_init.cache-probe.tmp").exists())


class EspIdfImageFixtureTest(unittest.TestCase):
    def test_nested_rule_snapshot_survives_outer_runfiles_removal(self):
        from tests.support.paths import esp_idf_materialize_rules

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outer = root / "outer-entry.py"
            outer.write_text('print("declared entry")\n')
            source = root / "runfiles"
            entry = source / "esp_idf/private/runtime/checked_entry.py"
            entry.parent.mkdir(parents=True)
            entry.symlink_to(outer)
            snapshot = esp_idf_materialize_rules(root / "rules", source)
            outer.unlink()
            copied = snapshot / entry.relative_to(source)
            self.assertFalse(copied.is_symlink())
            self.assertEqual(copied.read_text(), 'print("declared entry")\n')

    def test_materialized_consumer_has_configs_and_no_parent_checkout_dependency(self):
        import ast
        from tests.support.image_fixture import esp_idf_prepare_image
        from tests.support.paths import esp_idf_module_root

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            esp_idf_prepare_image(root)
            self.assertIn(
                str(esp_idf_module_root().resolve()),
                (root / "MODULE.bazel").read_text(),
            )
            self.assertEqual((root / ".bazelversion").read_text().strip(), "9.3.1")
            self.assertFalse(list(root.rglob("*.tpl")))
            self.assertTrue((root / "app/components/optional/BUILD.bazel").is_file())
            self.assertIn(
                'name = "neutral_generated"',
                (root / "app/neutral/BUILD.bazel").read_text(),
            )
            module = (root / "app/esp_idf.MODULE.bazel").read_text()
            self.assertNotIn("idf.config", module)
            build = (root / "app/BUILD.bazel").read_text()
            for name in ("factory", "ota", "bootloader"):
                self.assertIn('name = "' + name + '"', build)
            packages = {}
            for path in root.rglob("BUILD.bazel"):
                tree = ast.parse(path.read_text())
                names = {
                    keyword.value.value
                    for call in ast.walk(tree)
                    if isinstance(call, ast.Call)
                    for keyword in call.keywords
                    if keyword.arg == "name" and isinstance(keyword.value, ast.Constant)
                }
                packages[path.parent.relative_to(root).as_posix()] = (names, tree)
            for package, (_, tree) in packages.items():
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Constant) or not isinstance(
                        node.value, str
                    ):
                        continue
                    label = node.value
                    if label.startswith(("//visibility:", "//conditions:")):
                        continue
                    if label.startswith("//"):
                        path, separator, target = label[2:].partition(":")
                        target = target if separator else Path(path).name
                    elif label.startswith(":"):
                        path, target = package, label[1:]
                    else:
                        continue
                    self.assertIn(path, packages, label)
                    self.assertTrue(
                        target in packages[path][0] or (root / path / target).is_file(),
                        label,
                    )

    def test_model_reader_accepts_current_and_historical_snapshot_declarations(self):
        from tests.support.graph_comparison import esp_idf_read_model

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "data.bzl"
            for name in ("ESP_IDF_MODEL", "LOCK"):
                path.write_text(
                    "# Imported metadata\n" + name + ' = {"contexts": {}}\n'
                )
                self.assertEqual(esp_idf_read_model(path), {"contexts": {}})
            path.write_text("ESP_IDF_MODEL = unsafe_call()\n")
            with self.assertRaises(ValueError):
                esp_idf_read_model(path)

    def test_profile_classifies_local_work_and_rejects_missing_action_spans(self):
        from tests.support.execution_cache import esp_idf_local_spawn_mnemonics, esp_idf_local_spawns

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "profile.json"
            actions = [
                dict(
                    cat="action processing",
                    ph="X",
                    ts=0,
                    dur=10,
                    tid=1,
                    name="Prepare launcher",
                    args={"mnemonic": "CopyFile"},
                ),
                dict(
                    cat="action processing",
                    ph="X",
                    ts=0,
                    dur=10,
                    tid=2,
                    name="Compile //app:main/main.cpp //app:image",
                    args={"mnemonic": "CppCompile"},
                ),
            ]
            local = [
                dict(cat="action count (local)", ph="X", ts=2, dur=3, tid=tid)
                for tid in (1, 2)
            ]
            path.write_text(json.dumps({"traceEvents": actions + local}))
            self.assertEqual(
                esp_idf_local_spawn_mnemonics(path), {"CopyFile": 1, "CppCompile": 1}
            )
            self.assertEqual(esp_idf_local_spawns(path), [
                dict(mnemonic="CopyFile", name="Prepare launcher"),
                dict(mnemonic="CppCompile", name="Compile //app:main/main.cpp //app:image"),
            ])
            path.write_text(json.dumps({"traceEvents": local}))
            with self.assertRaisesRegex(ValueError, "missing its action profile"):
                esp_idf_local_spawn_mnemonics(path)

    def test_process_summary_distinguishes_cache_hits_from_execution(self):
        from tests.support.execution_cache import esp_idf_process_counts

        summary = "INFO: 8 processes: 3 disk cache hit, 2 internal, 3 linux-sandbox.\n"
        self.assertEqual(
            esp_idf_process_counts(summary),
            {"disk cache hit": 3, "internal": 2, "linux-sandbox": 3},
        )
        self.assertEqual(esp_idf_process_counts("INFO: 0 processes.\n"), {})
        self.assertEqual(
            esp_idf_process_counts("INFO: 1 process: 1 internal.\n"), {"internal": 1}
        )
        self.assertEqual(
            esp_idf_process_counts("INFO: 1,822 processes: 1,822 disk cache hit.\n"),
            {"disk cache hit": 1822},
        )

    def test_execution_log_reader_preserves_cached_and_executed_spawns(self):
        from tests.support.execution_cache import (
            esp_idf_cached_spawn,
            esp_idf_execution_records,
        )

        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "execution.json"
            records = [
                dict(mnemonic="EspIdfCompile", runner="disk cache hit"),
                dict(mnemonic="EspIdfCompile", runner="remote cache hit"),
                dict(mnemonic="EspIdfCompile", remoteCacheHit=True),
                dict(mnemonic="EspIdfCompile", runner="remote", remoteCacheHit=False),
                dict(mnemonic="EspIdfLink", runner="local"),
            ]
            log.write_text(
                "\n".join(json.dumps(record, indent=2) for record in records)
            )
            loaded = esp_idf_execution_records(log)
            self.assertEqual(loaded, records)
            self.assertEqual(
                [record for record in loaded if not esp_idf_cached_spawn(record)],
                records[3:],
            )


if __name__ == "__main__":
    unittest.main()
