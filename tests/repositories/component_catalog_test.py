"""Public catalog first-build, overlay, local binding and source-view contracts."""

import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel, esp_idf_module_root


class EspIdfComponentCatalogRepositoryTest(unittest.TestCase):
    def test_first_build_overlays_local_edges_and_metadata_only_invalidation(self):
        with tempfile.TemporaryDirectory(prefix='esp-idf-component-catalog-') as temporary:
            base = Path(temporary)
            root = base / 'workspace'
            root.mkdir()
            (root / 'MODULE.bazel').write_text('''module(name="catalog_consumer")
bazel_dep(name="rules_esp_idf",version="0.0.0")
local_path_override(module_name="rules_esp_idf",path=RULES)
unused = use_repo_rule("@bazel_tools//tools/build_defs/repo:local.bzl","local_repository")
unused(name="unavailable",path="/does-not-exist/unused-catalog-overlay")
components = use_extension("@rules_esp_idf//esp_idf:component_manager.bzl","esp_idf_component_manager")
components.from_manifest(name="managed",sdk="//:sdk",
  manifest="//:app/idf_component.yml",download_dependencies=False,
  provided_dependencies={"vendor/first":"//:first/idf_component.yml","vendor/unused":"@unavailable//:idf_component.yml"})
use_repo(components,"managed")
'''.replace('RULES', json.dumps(str(esp_idf_module_root()))))
            (root / '.bazelrc').write_text('common --lockfile_mode=off\ncommon --repository_cache=' + str(base / 'downloads') + '\nbuild --disk_cache=' + str(base / 'actions') + '\n')
            (root / 'BUILD.bazel').write_text('exports_files(["_metadata/sdk.json","python","runtime.json","environment","paths.json","metadata.json","inputs.json","lock.txt","sdk/Kconfig","app/idf_component.yml","first/idf_component.yml","second/idf_component.yml"])\n')
            for component, text in {
                'app': 'dependencies:\n  vendor/first: "^1.0"\n',
                'first': 'version: 1.1.0\ndependencies:\n  vendor/second:\n    path: ../second\n',
                'second': 'version: 2.0.0\n',
            }.items():
                path = root / component
                path.mkdir()
                (path / 'idf_component.yml').write_text(text)
                (path / 'CMakeLists.txt').write_text('idf_component_register()\n')
                (path / (component + '.c')).write_text('int value;\n')
            sdk = root / 'sdk'
            (sdk / 'components/freertos').mkdir(parents=True)
            (sdk / 'Kconfig').write_text('# source anchor\n')
            (sdk / 'components/freertos/CMakeLists.txt').touch()
            (root / 'python').symlink_to(sys.executable)
            paths = []
            for index, value in enumerate(dict.fromkeys(sys.path)):
                path = Path(value)
                if value and path.is_dir():
                    name = 'packages' + str(index)
                    (root / name).symlink_to(path.resolve(), target_is_directory=True)
                    paths.append('@@//:' + name)
            release = dict(schema=1, version='6.1.0', source='@@//:sdk/Kconfig')
            metadata = dict(resolution_host='win64' if os.name == 'nt' else 'macos' if sys.platform == 'darwin' else 'linux-amd64', schema=1, release='@@//:_metadata/sdk.json', python='@@//:python', lock='@@//:lock.txt', python_version=f'{sys.version_info.major}.{sys.version_info.minor}')
            runtime = dict(metadata, metadata='@@//:metadata.json', environment='@@//:environment', managed_inputs='@@//:inputs.json')
            inputs = dict(schema=1, release=metadata['release'], source=release['source'], python=metadata['python'], lock=metadata['lock'], roots=paths, fingerprint='fixture-runtime-inputs')
            (root / '_metadata').mkdir()
            for name, value in [('_metadata/sdk', dict(release, kind='esp_idf_sdk', identity='@@//:sdk', series='6.1', manifest='@@//:sdk/tools/tools.json', requirements='@@//:requirements.txt', constraints='@@//:constraints.txt', runtime='@@//:runtime.json', python_metadata='@@//:metadata.json')), ('runtime', runtime), ('metadata', metadata), ('inputs', inputs), ('paths', paths)]:
                (root / (name + '.json')).write_text(json.dumps(value))
            (root / 'environment').write_text('{}\n')
            (root / 'lock.txt').write_text('idf-component-manager==' + importlib.metadata.version('idf-component-manager') + '\n')
            command = [esp_idf_bazel(), '--nohome_rc', '--nosystem_rc', '--output_base=' + str(base / 'output')]

            def esp_idf_invoke(operation='build', target='@managed//:catalog', extra=()):
                result = subprocess.run(command + [operation, target, '--noshow_progress', *extra], cwd=root, capture_output=True, text=True, timeout=300)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout + result.stderr

            try:
                self.assertFalse((base / 'output').exists())
                esp_idf_invoke()
                artifact = next((base / 'output/execroot').glob('*/bazel-out/*/bin/external/*/_esp_idf_internal/catalog/catalog.json'))
                first = json.loads(artifact.read_text())
                self.assertEqual({item['identity'] for item in first['candidates'].values()}, {'vendor/first', 'vendor/second'})
                self.assertEqual({item['kind'] for item in first['candidates'].values()}, {'provided', 'local'})
                self.assertNotIn(str(base), json.dumps(first))
                self.assertTrue(first['bindings'])
                self.assertNotIn('vendor/unused', first['provided'])
                before = artifact.stat().st_mtime_ns
                (root / 'first/first.c').write_text('int changed_body;\n')
                esp_idf_invoke()
                self.assertEqual(before, artifact.stat().st_mtime_ns)
                self.assertEqual(first, json.loads(artifact.read_text()))
                (root / 'first/new.inc').write_text('#define ADDED 1\n')
                exported = esp_idf_invoke('cquery', extra=('--output=files',))
                self.assertIn('new.inc', exported)
                manifest = root / 'first/idf_component.yml'
                manifest.write_text(manifest.read_text().replace('1.1.0', '1.2.0'))
                esp_idf_invoke()
                self.assertIn('1.2.0', {item['version'] for item in json.loads(artifact.read_text())['candidates'].values()})
                outside = base / 'outside'
                outside.mkdir()
                (outside / 'idf_component.yml').write_text('version: 1.0.0\n')
                manifest.write_text('version: 1.2.0\ndependencies:\n  vendor/escape:\n    path: ../../outside\n')
                failure = subprocess.run(command + ['build', '@managed//:catalog', '--noshow_progress'], cwd=root, capture_output=True, text=True, timeout=300)
                self.assertNotEqual(failure.returncode, 0)
                self.assertIn('escapes declared source repositories', failure.stderr)
            finally:
                subprocess.run(command + ['shutdown'], cwd=root, capture_output=True, timeout=60, check=False)


if __name__ == '__main__':
    unittest.main()
