"""Repository catalogs own typed roots; no redundant manifest BUILD rule exists."""

import ast
import unittest
from tests.support.paths import esp_idf_module_root


class EspIdfManifestAnalysisTest(unittest.TestCase):
    def test_catalog_roots_are_independent_of_active_configuration(self):
        root = esp_idf_module_root()
        tree = ast.parse((root / "esp_idf/private/rules/catalogs.bzl").read_text())
        assignment = next(node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "esp_idf_component_catalog" for target in node.targets))
        attributes = next(item.value for item in assignment.value.keywords if item.arg == "attrs")
        self.assertIn("roots", {key.value for key in attributes.keys})
        self.assertNotIn("defaults", {key.value for key in attributes.keys})
        self.assertNotIn("esp_idf_component_manifest", (root / "esp_idf/defs.bzl").read_text())
        imports = (root / "esp_idf/private/rules/imports.bzl").read_text()
        self.assertIn("sources.roots", imports)
        self.assertNotIn("EspIdfManifestDeclarationInfo", imports)


if __name__ == "__main__":
    unittest.main()
