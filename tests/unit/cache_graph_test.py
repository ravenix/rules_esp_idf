"""Exercise cache comparisons against dependency, environment and key changes."""

from tests.support.paths import esp_idf_module_root

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from tests.support.cache_check import esp_idf_check_unselected_archive, esp_idf_prepare
from tests.support.cache_graph import EspIdfGraph


class EspIdfCacheGraphTest(unittest.TestCase):
    def graph(self, private_input="private.h", environment="one", key="same", ids=0):
        paths = [
            "neutral.c",
            private_input,
            "neutral.o",
            "first.elf",
            "bin/first_package/image.bin",
            "bin/second_package/image.bin",
        ]
        data = dict(
            pathFragments=[dict(id=i + ids, label=p) for i, p in enumerate(paths, 1)],
            artifacts=[dict(id=i + ids, pathFragmentId=i + ids) for i in range(1, 7)],
            depSetOfFiles=[
                dict(id=1 + ids, directArtifactIds=[1 + ids, 2 + ids]),
                dict(id=2 + ids, directArtifactIds=[3 + ids]),
                dict(id=3 + ids, directArtifactIds=[4 + ids]),
            ],
            actions=[
                dict(
                    mnemonic="CppCompile",
                    actionKey=key,
                    arguments=["gcc", "-c", "neutral.c"],
                    environmentVariables=[dict(key="MODE", value=environment)],
                    inputDepSetIds=[1 + ids],
                    outputIds=[3 + ids],
                ),
                dict(mnemonic="Link", inputDepSetIds=[2 + ids], outputIds=[4 + ids]),
                dict(mnemonic="Copy", inputDepSetIds=[3 + ids], outputIds=[5 + ids]),
                dict(mnemonic="Copy", inputDepSetIds=[3 + ids], outputIds=[6 + ids]),
            ],
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "graph.json"
            p.write_text(json.dumps(data))
            return EspIdfGraph(p)

    def test_both_publications_share_one_compile_and_ids_do_not_matter(self):
        graph = self.graph()
        self.assertEqual(
            graph.compiles("/first_package/"), graph.compiles("/second_package/")
        )
        self.assertEqual(len(graph.compiles("/first_package/")), 1)
        self.assertEqual(graph.records(), self.graph(ids=100).records())

    def test_input_environment_and_action_key_changes_are_visible(self):
        baseline = self.graph().records()
        for kwargs in [
            dict(private_input="other.h"),
            dict(environment="two"),
            dict(key="changed"),
        ]:
            self.assertNotEqual(baseline, self.graph(**kwargs).records())

    def test_python_preparation_detects_same_package_in_several_configurations(self):
        graph = self.graph()
        graph.paths = {
            1: "bazel-out/exec-factory/bin/external/package/bin/script",
            2: "bazel-out/exec-ota/bin/external/package/bin/script",
            3: "bazel-out/exec-ota/bin/external/another-python/bin/script",
        }
        graph.actions = [
            dict(mnemonic="PyVenvRewriteBin", outputIds=[identifier])
            for identifier in graph.paths
        ]
        variants = graph.python_preparations()
        self.assertEqual(
            variants["external/package/bin/script"], ["exec-factory", "exec-ota"]
        )
        self.assertEqual(variants["external/another-python/bin/script"], ["exec-ota"])
        self.assertEqual(
            graph.python_preparations({0})["external/package/bin/script"],
            ["exec-factory"],
        )


class EspIdfConsumerPreparationTest(unittest.TestCase):
    def test_two_sdk_cache_consumer_keeps_packages_without_operator_rules(self):
        import ast

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            esp_idf_prepare(root, esp_idf_module_root(), "esp32c5", "6.1-beta1")
            tree = ast.parse((root / "BUILD.bazel").read_text())
            calls = [
                node.value
                for node in tree.body
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            ]
            for function_name, names in (
                (
                    "esp_idf_image",
                    {"first_app", "first_boot", "second_app", "second_boot"},
                ),
                ("esp_idf_package", {"first_image", "second_image"}),
            ):
                actual = {
                    next(
                        ast.literal_eval(kw.value)
                        for kw in call.keywords
                        if kw.arg == "name"
                    )
                    for call in calls
                    if isinstance(call.func, ast.Name) and call.func.id == function_name
                }
                self.assertEqual(actual, names)
            build = (root / "BUILD.bazel").read_text()
            self.assertNotIn("esp_idf_flash", build)
            self.assertNotIn("FLASH_CONFIG", build)
            self.assertNotIn("flash_config", build)


class EspIdfManifestProbeRecoveryTest(unittest.TestCase):
    def probe(self, fail_query):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            external = root / "external"
            sdk = external / "sdk"
            sdk.mkdir(parents=True)
            manifest = sdk / "tools.json"
            content = dict(
                tools=[
                    dict(
                        name="gcc",
                        versions=[
                            dict(
                                name="release",
                                **{
                                    "linux-amd64": dict(sha256="a" * 64),
                                    "linux-arm64": dict(sha256="b" * 64),
                                },
                            )
                        ],
                    )
                ]
            )
            original = json.dumps(content).encode()
            manifest.write_bytes(original)
            descriptor = dict(
                manifest="@@sdk//:tools.json",
                compiler="gcc",
                tools=dict(gcc=dict(version="release", download_host="linux-amd64")),
            )
            graph = SimpleNamespace(records=lambda **kwargs: {"object": "unchanged"})
            stages = []

            def read_binding():
                version = json.loads(manifest.read_text())["tools"][0]["versions"][0]
                return dict(
                    compiler_inventory={
                        host: record["sha256"]
                        for host, record in version.items()
                        if isinstance(record, dict)
                    }
                )

            def query(stage):
                stages.append(stage)
                if stage == "unselected_host_archive":
                    version = json.loads(manifest.read_text())["tools"][0]["versions"][
                        0
                    ]
                    self.assertEqual(version["linux-amd64"]["sha256"], "a" * 64)
                    self.assertNotEqual(version["linux-arm64"]["sha256"], "b" * 64)
                    if fail_query:
                        raise RuntimeError("Query failed")
                return graph

            if fail_query:
                with self.assertRaisesRegex(RuntimeError, "Query failed"):
                    esp_idf_check_unselected_archive(
                        query,
                        external,
                        descriptor,
                        graph,
                        lambda: {"compiler": 1},
                        read_binding,
                    )
                self.assertEqual(stages, ["unselected_host_archive"])
            else:
                result = esp_idf_check_unselected_archive(
                    query,
                    external,
                    descriptor,
                    graph,
                    lambda: {"compiler": 1},
                    read_binding,
                )
                self.assertTrue(
                    result["action_definitions_stable"] and result["return_stable"]
                )
                self.assertEqual(
                    stages,
                    ["unselected_host_archive", "unselected_host_archive_return"],
                )
            self.assertEqual(manifest.read_bytes(), original)
            backups = list(root.glob("*.backup"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), original)
            self.assertEqual(list(sdk.iterdir()), [manifest])

    def test_probe_restores_original_bytes_and_retains_recovery_data(self):
        self.probe(False)

    def test_query_failure_restores_original_manifest(self):
        self.probe(True)


if __name__ == "__main__":
    unittest.main()
