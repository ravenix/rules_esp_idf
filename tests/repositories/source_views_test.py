"""Explicit local source views preserve source ownership and complete watches."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel, esp_idf_module_root


class EspIdfSourceViewsTest(unittest.TestCase):
    def test_local_membership_changes_and_foreign_packages(self):
        with tempfile.TemporaryDirectory(prefix='esp-idf-source-view-', dir=os.environ.get('TEST_TMPDIR')) as temporary:
            root = Path(temporary)
            component = root / 'component'
            (component / 'private').mkdir(parents=True)
            (root / 'BUILD.bazel').write_text('exports_files(["component/idf_component.yml"])\n')
            (component / 'idf_component.yml').write_text('version: "1.0.0"\n')
            foreign = component / 'private/BUILD.bazel'
            foreign.write_text('exports_files([])\n')
            (component / 'private/body.c').write_text('/* textual source */\n')
            (component / '.git').write_text('gitdir: metadata\n')
            (root / 'MODULE.bazel').write_text('''module(name="source_consumer")
bazel_dep(name="rules_esp_idf", version="0.0.0")
local_path_override(module_name="rules_esp_idf", path=RULES)
view = use_repo_rule("@rules_esp_idf//esp_idf:repositories.bzl", "esp_idf_source_repository")
view(name="sources", root="//:component/idf_component.yml")
'''.replace('RULES', json.dumps(str(esp_idf_module_root()))))
            command = [esp_idf_bazel(), '--batch', '--output_base=' + str(root / 'output'), 'build', '--lockfile_mode=off', '--noshow_progress']
            for names in (['private/body.c'], ['private/body.c', 'new.inc']):
                if 'new.inc' in names:
                    (component / 'new.inc').write_text('/* newly declared tree member */\n')
                    (component / 'private/body.c').write_text('/* updated body */\n')
                result = subprocess.run(command + ['@sources//:' + name for name in names], cwd=root,
                                        capture_output=True, text=True, timeout=180)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                generated = next((root / 'output/external').glob('*+sources'))
                exposure = (generated / 'BUILD.bazel').read_text()
                self.assertNotIn('glob(', exposure)
                self.assertIn('filegroup(name=\"sources\"', exposure)
                self.assertNotIn('private/BUILD.bazel', exposure)
                self.assertNotIn('".git"', exposure.replace("'", '"'))
                self.assertEqual((generated / 'private/body.c').read_text(), (component / 'private/body.c').read_text())
            self.assertEqual(foreign.read_text(), 'exports_files([])\n')
            self.assertFalse(any((root / 'output/external').glob('*sdk_sources+esp_idf')))


if __name__ == '__main__':
    unittest.main()
