"""Execution-platform input selection and fail-closed host mismatches."""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from tests.support.paths import esp_idf_module_root


class EspIdfExecutionPlatformsTest(unittest.TestCase):
    def test_only_selected_worker_tools_are_action_inputs(self):
        source = esp_idf_module_root() / "esp_idf/private/rules/actions.bzl"
        tree = ast.parse(source.read_text())
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "esp_idf_build_action")
        namespace = dict(ESP_IDF_EXECUTION_TYPE="execution", depset=lambda direct=(), transitive=(): list(direct) + [item for group in transitive for item in group], json=SimpleNamespace(encode=lambda value: value), fail=lambda message: (_ for _ in ()).throw(ValueError(message)))
        policy = source.with_name("execution_policy.bzl")
        exec(compile(policy.read_text(), str(policy), "exec"), namespace)
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), "exec"), namespace)
        runtime = SimpleNamespace(executable="python-binary", arguments=["lock.txt", "3.12"], lock=SimpleNamespace(path="lock.txt"), files=["worker-python"])
        tool = SimpleNamespace(compiler=SimpleNamespace(path="gcc"), cmake=SimpleNamespace(path="cmake"), ninja=SimpleNamespace(path="ninja"), files=["worker-tools"], environment={})
        binding_source = source.with_name("toolsets.bzl")
        binding_tree = ast.parse(binding_source.read_text())
        binding = next(node for node in binding_tree.body if isinstance(node, ast.FunctionDef) and node.name == "esp_idf_bind_sdk")
        namespace["struct"] = SimpleNamespace
        exec(compile(ast.Module(body=[binding], type_ignores=[]), str(source), "exec"), namespace)
        local = SimpleNamespace(files=["local-tools"])
        imported = SimpleNamespace(runtimes={"sdk": runtime}, host="local", toolsets={"sdk|chip": local},
                                   all_toolsets={"sdk|chip": {"local": local, "worker": tool}},
                                   imports={"sdk": "import-runtime"}, python_metadata={})
        source_sdk = SimpleNamespace(identity="sdk", root=SimpleNamespace(dirname="sdk"), files=[], release="release")
        sdk = namespace["esp_idf_bind_sdk"](SimpleNamespace(toolchains={"execution": imported}), source_sdk, "chip")
        actions = SimpleNamespace(declare_file=lambda name: SimpleNamespace(path=name), write=Mock(), run=Mock())
        ctx = SimpleNamespace(label=SimpleNamespace(name="image"), actions=actions, toolchains={"execution":SimpleNamespace(runtimes={"sdk":runtime}, host="worker", path_separator=":")})
        namespace["esp_idf_build_action"](ctx, SimpleNamespace(sdk=sdk), "artifact", {}, [], [SimpleNamespace(path="image/output")], "EspIdfImage")
        self.assertEqual(actions.run.call_args.kwargs["execution_requirements"], {"block-network": "1"})
        self.assertIn("worker-tools", actions.run.call_args.kwargs["inputs"])
        self.assertIn("worker-python", actions.run.call_args.kwargs["inputs"])
        self.assertNotIn("local-tools", actions.run.call_args.kwargs["inputs"])
        self.assertNotIn("PYTHONPATH", actions.run.call_args.kwargs["env"])
        self.assertEqual(actions.run.call_args.kwargs["executable"], "python-binary")
        self.assertEqual(actions.run.call_args.kwargs["arguments"][:3], ["lock.txt", "3.12", "esp_idf_build_artifact"])
        ctx.toolchains["execution"].host="unregistered"
        with self.assertRaisesRegex(ValueError, "matching compiler"):
            namespace["esp_idf_build_action"](ctx, SimpleNamespace(sdk=sdk), "artifact", {}, [], [SimpleNamespace(path="image/output")], "EspIdfImage")


if __name__ == "__main__":
    unittest.main()
