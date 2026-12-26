"""Fingerprint projections preserve runtime inputs and SDK metadata boundaries."""

from pathlib import Path
import tempfile
import unittest

from esp_idf.private.importer.managed_inputs import esp_idf_tree_fingerprint


class EspIdfManagedInputsTest(unittest.TestCase):
    def test_missing_trees_fail_instead_of_fingerprinting_empty_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'Missing managed input tree'):
                esp_idf_tree_fingerprint(Path(temporary) / 'missing', True)

    def test_sdk_metadata_inventory_and_source_contents_have_distinct_boundaries(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'Kconfig').write_text('config FEATURE\n    bool\n')
            (root / 'component.c').write_text('int first;\n')
            before = esp_idf_tree_fingerprint(root, False)
            (root / 'component.c').write_text('int second;\n')
            self.assertEqual(before, esp_idf_tree_fingerprint(root, False))
            (root / 'Kconfig').write_text('config OTHER\n    bool\n')
            changed = esp_idf_tree_fingerprint(root, False)
            self.assertNotEqual(before, changed)
            (root / 'nested').mkdir()
            (root / 'nested/idf_component.yml').write_text('dependencies: {}\n')
            self.assertNotEqual(changed, esp_idf_tree_fingerprint(root, False))

    def test_fingerprints_are_relocatable_and_include_all_runtime_file_contents(self):
        with tempfile.TemporaryDirectory() as temporary:
            first, second = Path(temporary) / 'first', Path(temporary) / 'second'
            for root in (first, second):
                root.mkdir()
                (root / 'backend.py').write_text('version = 1\n')
            before = esp_idf_tree_fingerprint(first, True)
            self.assertEqual(before, esp_idf_tree_fingerprint(second, True))
            (second / 'backend.py').write_text('version = 2\n')
            self.assertNotEqual(before, esp_idf_tree_fingerprint(second, True))

    def test_transient_bytecode_links_do_not_change_live_runtime_fingerprints(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, cache = Path(temporary) / 'runtime', Path(temporary) / 'bytecode'
            root.mkdir()
            (root / 'module.py').write_text('version = 1\n')
            before = {complete: esp_idf_tree_fingerprint(root, complete) for complete in (False, True)}
            cache.mkdir()
            try:
                (root / '__pycache__').symlink_to(cache, target_is_directory=True)
            except OSError:
                self.skipTest('Creating directory symlinks is unavailable')
            for complete, expected in before.items():
                self.assertEqual(expected, esp_idf_tree_fingerprint(root, complete))
            cache.rmdir()
            for complete, expected in before.items():
                self.assertEqual(expected, esp_idf_tree_fingerprint(root, complete))

    def test_linked_runtime_directories_and_cycles_are_not_silently_ignored(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, linked = Path(temporary) / 'runtime', Path(temporary) / 'linked'
            root.mkdir()
            linked.mkdir()
            (linked / 'module.py').write_text('version = 1\n')
            try:
                (root / 'dependency').symlink_to(linked, target_is_directory=True)
            except OSError:
                self.skipTest('Creating directory symlinks is unavailable')
            before = esp_idf_tree_fingerprint(root, True)
            (linked / 'module.py').write_text('version = 2\n')
            self.assertNotEqual(before, esp_idf_tree_fingerprint(root, True))
            (linked / 'cycle').symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'Cyclic managed input'):
                esp_idf_tree_fingerprint(root, True)


if __name__ == '__main__':
    unittest.main()
