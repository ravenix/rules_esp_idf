"""Naming, test placement and transitive repository cache-boundary contracts."""

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace

from tests.support.paths import esp_idf_module_root


class EspIdfStructureTest(unittest.TestCase):
    def test_named_constants_explain_origin_and_static_rationale(self):
        root = esp_idf_module_root()
        for directory in (root / "esp_idf", root / "tests"):
            for path in sorted(directory.rglob("*")):
                if path.suffix not in (".py", ".bzl"):
                    continue
                # rules_python creates foreign launcher modules beside runfiles.
                # Only this repository's sources own the annotation convention.
                if any(part.endswith((".venv", ".runfiles")) for part in path.relative_to(root).parts):
                    continue
                if path.name.startswith("_") and path.name.endswith("_stage2_bootstrap.py"):
                    continue
                source = path.read_text()
                lines = source.splitlines()
                for node in ast.walk(ast.parse(source)):
                    if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                        continue
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    names = [name.id for target in targets for name in ast.walk(target)
                             if isinstance(name, ast.Name) and name.id.isupper()]
                    if not names:
                        continue
                    block, position = [], node.lineno - 2
                    while position >= 0 and lines[position].lstrip().startswith("#"):
                        block.append(lines[position].strip())
                        position -= 1
                    for marker in ("# Origin: ", "# Rationale: "):
                        self.assertTrue(any(line.startswith(marker) and line[len(marker):].strip() for line in block),
                                        (str(path.relative_to(root)), names, marker))

    def test_kconfig_work_budget_matches_analysis_and_runtime(self):
        from esp_idf.private.runtime.kconfig_conditions import ESP_IDF_CONDITION_LIMIT

        source = (esp_idf_module_root() / "esp_idf/private/rules/kconfig_conditions.bzl").read_text()
        declared = next(ast.literal_eval(node.value) for node in ast.parse(source).body
                        if isinstance(node, ast.Assign) and any(
                            isinstance(target, ast.Name) and target.id == "ESP_IDF_CONDITION_LIMIT"
                            for target in node.targets))
        self.assertEqual(declared, ESP_IDF_CONDITION_LIMIT)
        self.assertGreater(declared, 0)

    def test_python_test_matrix_reuses_declared_interpreters_and_explicit_default(self):
        root = esp_idf_module_root()
        module = ast.parse((root / "MODULE.bazel").read_text())

        def declarations(owner, operation):
            return [
                {item.arg: ast.literal_eval(item.value) for item in node.value.keywords}
                for node in module.body
                if isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Attribute)
                and isinstance(node.value.func.value, ast.Name)
                and node.value.func.value.id == owner
                and node.value.func.attr == operation
            ]

        toolchains = declarations("python", "toolchain")
        defaults = [item["python_version"] for item in toolchains if item.get("is_default")]
        self.assertEqual(len(defaults), 1)
        versions = {item["python_version"] for item in toolchains}
        policy = {"Label": str, "struct": SimpleNamespace}
        policy_file = root / "esp_idf/private/repositories/release_catalog.bzl"
        exec(compile(policy_file.read_text(), str(policy_file), "exec"), policy)
        constraints = policy["ESP_IDF_CONSTRAINTS"]
        self.assertTrue(constraints)
        self.assertEqual({entry.python_version for entry in constraints.values()} | {"3.12"}, versions)
        for release in policy["ESP_IDF_RELEASES"]:
            self.assertIn(".".join(release.removeprefix("v").split("-")[0].split(".")[:2]), constraints)
        self.assertTrue(all(not hasattr(entry, "python_interpreter") for entry in constraints.values()))
        self.assertEqual(toolchains, [dict(is_default=True, python_version="3.12"), dict(python_version="3.10")])
        parsed = declarations("test_pip", "parse")
        self.assertEqual({item["python_version"] for item in parsed}, versions)
        self.assertTrue(all(item["download_only"] for item in parsed))
        self.assertTrue(all(set(item["extra_pip_args"]) == {"--only-binary=:all:", "--require-hashes"} for item in parsed))
        self.assertEqual({item["hub_name"] for item in parsed}, {"rules_esp_idf_test_deps"})
        self.assertEqual({item["requirements_lock"] for item in parsed}, {"//tests:requirements_lock.txt"})
        bootstrap = declarations("python_tools", "configure")
        self.assertEqual(bootstrap[0]["python_version"], "3.12")
        self.assertEqual(bootstrap[0]["interpreter"], "@python_3_12_host//:python")

        imports = [ast.literal_eval(argument) for node in module.body
                   if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                   and getattr(node.value.func, "id", "") == "use_repo"
                   and isinstance(node.value.args[0], ast.Name) and node.value.args[0].id == "python"
                   for argument in node.value.args[1:]]
        self.assertEqual(set(imports), {"python_" + version.replace(".", "_") + "_host" for version in versions})

        tests = {}
        for node in ast.parse((root / "tests/unit/BUILD.bazel").read_text()).body:
            if (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and node.value.func.id == "py_test"
            ):
                values = {item.arg: ast.literal_eval(item.value) for item in node.value.keywords}
                self.assertIn(values["python_version"], versions)
                if values["main"] == "runtime_test.py":
                    tests[values["name"]] = values["python_version"]
        self.assertEqual(set(tests.values()), versions)
        self.assertEqual(len(tests), len(versions))
        self.assertEqual(tests["esp_idf_runtime_test"], defaults[0])

        suite = next(
            node.value for node in ast.parse((root / "tests/BUILD.bazel").read_text()).body
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and any(item.arg == "name" and ast.literal_eval(item.value) == "esp_idf_unit_tests"
                    for item in node.value.keywords)
        )
        labels = ast.literal_eval(next(item.value for item in suite.keywords if item.arg == "tests"))
        runtime_labels = {label for label in labels if label.startswith("//tests/unit:esp_idf_runtime")}
        self.assertEqual(runtime_labels, {"//tests/unit:" + name for name in tests})

    def test_build_runtime_excludes_repository_acquisition(self):
        root = esp_idf_module_root()
        source = (root / "esp_idf/private/importer/BUILD.bazel").read_text()
        library = next(
            node.value
            for node in ast.parse(source).body
            if isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Call)
            and getattr(node.value.func, "id", "") == "py_library"
        )
        files = ast.literal_eval(
            next(item.value for item in library.keywords if item.arg == "srcs")
        )
        for name in (
            "component_discovery.py",
            "component_repository.py",
            "compiler_contract.py",
        ):
            self.assertNotIn(name, files)
        forbidden = {"component_discovery", "component_repository", "compiler_contract"}
        for path in [
            *(root / "esp_idf/private/runtime").glob("*.py"),
            *(root / "esp_idf/private/importer" / name for name in files),
        ]:
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    self.assertFalse(
                        forbidden.intersection((node.module or "").split(".")), path
                    )

    def test_owned_declarations_use_the_complete_namespace(self):
        root = esp_idf_module_root()
        for path in [
            *root.glob("esp_idf/**/*.bzl"),
            *root.glob("esp_idf/**/*.py"),
            *root.glob("tests/**/*.bzl"),
        ]:
            for node in ast.parse(path.read_text()).body:
                if isinstance(node, ast.FunctionDef):
                    self.assertTrue(
                        node.name.startswith(("esp_idf_", "_esp_idf_")),
                        (path, node.name),
                    )
                elif isinstance(node, ast.ClassDef):
                    self.assertTrue(node.name.startswith("EspIdf"), (path, node.name))
                elif (
                    isinstance(node, ast.Assign)
                    and isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Name)
                    and node.value.func.id == "provider"
                ):
                    self.assertTrue(
                        all(target.id.startswith("EspIdf") for target in node.targets),
                        path,
                    )

    def test_class_methods_use_python_names_without_shadowing_state(self):
        for path in (esp_idf_module_root() / "esp_idf").rglob("*.py"):
            for cls in ast.walk(ast.parse(path.read_text())):
                if not isinstance(cls, ast.ClassDef):
                    continue
                methods = {
                    node.name for node in cls.body if isinstance(node, ast.FunctionDef)
                }
                for name in methods:
                    self.assertFalse(
                        name.startswith(("esp_idf_", "_esp_idf_")),
                        (path, cls.name, name),
                    )
                attributes = {
                    node.attr
                    for node in ast.walk(cls)
                    if isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Name)
                    and node.value.id == "self"
                    and isinstance(node.ctx, ast.Store)
                }
                self.assertFalse(
                    methods & attributes, (path, cls.name, methods & attributes)
                )

    def test_permanent_tests_and_probes_live_under_tests(self):
        root = esp_idf_module_root()
        for path in root.rglob("*"):
            if path.is_file() and (
                path.name.endswith(("_test.py", "_test.bzl", "_check.py"))
                or path.name == "analysis_probes.bzl"
            ):
                self.assertEqual(path.relative_to(root).parts[0], "tests", path)

    def test_repository_implementation_loads_preserve_cache_boundaries(self):
        root = esp_idf_module_root()

        def esp_idf_loads(relative, seen=None):
            seen = set() if seen is None else seen
            if relative in seen:
                return seen
            seen.add(relative)
            for node in ast.parse((root / relative).read_text()).body:
                if not (
                    isinstance(node, ast.Expr)
                    and isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Name)
                    and node.value.func.id == "load"
                ):
                    continue
                label = node.value.args[0].value
                if label.startswith("//"):
                    dependency = label[2:].replace(":", "/")
                elif label.startswith(":"):
                    dependency = (Path(relative).parent / label[1:]).as_posix()
                else:
                    continue
                esp_idf_loads(dependency, seen)
            return seen

        prefix = "esp_idf/private/repositories/"
        for entry in [
            "sdk.bzl",
            "tool_repositories.bzl",
            "release_repositories.bzl",
            "python_runtime_impl.bzl",
        ]:
            loads = esp_idf_loads(prefix + entry)
            for forbidden in [
                "constraints.bzl",
                "release_catalog.bzl",
                "releases.bzl",
                "sdk_python.bzl",
                "shared_tools.bzl",
                "tool_selection.bzl",
            ]:
                self.assertNotIn(prefix + forbidden, loads, (entry, loads))
            self.assertFalse(
                any("/private/rules/" in item or "/private/commands/" in item for item in loads), (entry, loads)
            )
        facade_loads = esp_idf_loads(prefix + "sdk.bzl")
        self.assertNotIn(prefix + "host_platforms.bzl", facade_loads)
        self.assertNotIn(prefix + "execution_registration.bzl", facade_loads)
        self.assertEqual(esp_idf_loads(prefix + "sdk_declarations.bzl"), {
            prefix + "sdk_declarations.bzl", prefix + "sdk_declaration_schema.bzl",
        })
        self.assertNotIn(
            prefix + "compatibility_repositories.bzl",
            esp_idf_loads(prefix + "tool_repositories.bzl"),
        )

    def test_binary_wheel_materialization_does_not_load_source_builder(self):
        source = (esp_idf_module_root() / "esp_idf/private/repositories/python_wheels.bzl").read_text()
        self.assertNotIn('load(":python_source.bzl"', source)
        self.assertNotIn('"--no-index"', source)

    def test_python_provisioning_uses_public_rules_python_apis(self):
        root = esp_idf_module_root()
        sources = list((root / "esp_idf").glob("python*.bzl"))
        sources.extend((root / "esp_idf/private/repositories").glob("python*.bzl"))
        for path in sources:
            for node in ast.walk(ast.parse(path.read_text())):
                if not isinstance(node, ast.Call):
                    continue
                if isinstance(node.func, ast.Attribute) and node.func.attr in ("download", "download_and_extract"):
                    self.assertEqual(node.func.attr, "download", path)
                    self.assertIn("sha256", [kw.arg for kw in node.keywords], path)
                if isinstance(node.func, ast.Name) and node.func.id == "load":
                    self.assertFalse(
                        node.args[0].value.startswith("@rules_python//python/private/"),
                        path,
                    )

    def test_generated_fixture_declarations_use_the_namespace(self):
        for path in (esp_idf_module_root() / "tests").rglob("*.py"):
            for literal in ast.walk(ast.parse(path.read_text())):
                if (
                    not isinstance(literal, ast.Constant)
                    or not isinstance(literal.value, str)
                    or "def " not in literal.value
                ):
                    continue
                try:
                    fixture = ast.parse(literal.value)
                except SyntaxError:
                    continue
                for node in fixture.body:
                    if isinstance(node, ast.FunctionDef):
                        name = node.name
                    elif (
                        isinstance(node, ast.Assign)
                        and isinstance(node.value, ast.Call)
                        and isinstance(node.value.func, ast.Name)
                        and node.value.func.id
                        in ("rule", "repository_rule", "module_extension")
                    ):
                        name = node.targets[0].id
                    else:
                        continue
                    self.assertTrue(
                        name.startswith(("esp_idf_", "_esp_idf_")), (path, name)
                    )


if __name__ == "__main__":
    unittest.main()
