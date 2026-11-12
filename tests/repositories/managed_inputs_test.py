"""First-command builds, real tree watches and bounded extension locks."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tests.support.paths import esp_idf_bazel, esp_idf_module_root


class EspIdfManagedInputsRepositoryTest(unittest.TestCase):
    def test_first_build_initializes_inputs_and_preserves_resolution_invalidation(self):
        with tempfile.TemporaryDirectory(prefix='esp-idf-managed-inputs-') as temporary:
            base = Path(temporary)
            root = base / 'workspace'
            root.mkdir()
            (root / 'MODULE.bazel').write_text('''module(name="managed_inputs_consumer")
bazel_dep(name="rules_esp_idf", version="0.0.0")
bazel_dep(name="rules_python", version="2.5.0")
local_path_override(module_name="rules_esp_idf", path=RULES)
python = use_extension("@rules_python//python/extensions:python.bzl", "python")
python.toolchain(python_version="3.12")
use_repo(python, py="python_3_12_host")
inputs = use_repo_rule("@rules_esp_idf//esp_idf/private/repositories:managed_inputs.bzl", "esp_idf_managed_inputs_repository")
inputs(name="inputs", metadata="//:metadata.json", python="@py//:python", roots=["//:packages"])
inputs(name="unused_inputs", metadata="//:missing.json", python="@py//:python", roots=[])
probe = use_extension("//:probe.bzl", "esp_idf_probe")
use_repo(probe, "result")
'''.replace('RULES', json.dumps(str(esp_idf_module_root()))))
            (root / '.bazelrc').write_text(
                'common --repository_cache=' + str(base / 'downloads') + '\n' +
                'build --disk_cache=' + str(base / 'actions') + '\n')
            (root / 'BUILD.bazel').write_text('''load(":smoke.bzl", "esp_idf_smoke")
exports_files(["release.json", "sdk/Kconfig", "packages"])
esp_idf_smoke(name="smoke", src="@result//:value.json")
''')
            (root / 'smoke.bzl').write_text('''def _esp_idf_smoke_impl(ctx):
    output = ctx.actions.declare_file(ctx.label.name + ".json")
    ctx.actions.expand_template(template=ctx.file.src, output=output, substitutions={})
    return [DefaultInfo(files=depset([output]))]
esp_idf_smoke = rule(implementation=_esp_idf_smoke_impl, attrs={"src":attr.label(allow_single_file=True)})
''')
            sdk = root / 'sdk'
            sdk.mkdir()
            (sdk / 'Kconfig').write_text('# original\n')
            (sdk / 'source.c').write_text('int first;\n')
            for number in range(1200):
                directory = sdk / ('component' + str(number // 20))
                directory.mkdir(exist_ok=True)
                (directory / ('source' + str(number) + '.c')).write_text('int source;\n')
            packages = root / 'packages'
            packages.mkdir()
            (packages / 'backend.py').write_text('version = 1\n')
            (root / 'release.json').write_text(json.dumps(dict(source='@@//:sdk/Kconfig')))
            # Canonicalize the interpreter label through a fixture repository so
            # the fixture never guesses rules_python's generated repository name.
            (root / 'identity.bzl').write_text('''def _esp_idf_identity_impl(ctx):
    ctx.file("metadata.json", json.encode(dict(python=str(ctx.attr.python), release="@@//:release.json", lock="@@//:lock.txt")))
    ctx.file("BUILD.bazel", 'exports_files(["metadata.json"], visibility=["//visibility:public"])')
esp_idf_identity = repository_rule(implementation=_esp_idf_identity_impl, attrs={"python":attr.label()})
''')
            module = root / 'MODULE.bazel'
            module.write_text(module.read_text().replace('metadata="//:metadata.json"', 'metadata="@identity//:metadata.json"') +
                              'identity = use_repo_rule("//:identity.bzl", "esp_idf_identity")\nidentity(name="identity", python="@py//:python")\n')
            (root / 'probe.bzl').write_text('''def _esp_idf_result_impl(ctx):
    ctx.file("value.json", ctx.attr.value)
    ctx.file("BUILD.bazel", 'exports_files(["value.json"], visibility=["//visibility:public"])')
esp_idf_result = repository_rule(implementation=_esp_idf_result_impl, attrs={"value":attr.string()})
def _esp_idf_probe_impl(ctx):
    value = ctx.read(Label("@inputs//:inputs.json"))
    print("Managed input fixture resolved")
    esp_idf_result(name="result", value=value)
esp_idf_probe = module_extension(implementation=_esp_idf_probe_impl)
''')
            command = [esp_idf_bazel(), '--nohome_rc', '--nosystem_rc', '--output_base=' + str(base / 'output')]
            environment = dict(os.environ)

            def esp_idf_invoke(operation, target):
                result = subprocess.run(command + [operation, target, '--noshow_progress'], cwd=root,
                                        env=environment, capture_output=True, text=True, timeout=300)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout + result.stderr

            def esp_idf_query():
                return esp_idf_invoke('query', '@result//:value.json')

            try:
                for name in ('output', 'downloads', 'actions'):
                    self.assertFalse((base / name).exists())
                self.assertFalse((root / 'MODULE.bazel.lock').exists())
                self.assertIn('Managed input fixture resolved', esp_idf_invoke('build', '//:smoke'))
                artifact = root / 'bazel-bin/smoke.json'
                first = json.loads(artifact.read_text())
                self.assertEqual(first['schema'], 1)
                self.assertEqual(len(first['fingerprint']), 64)
                before = artifact.stat().st_mtime_ns
                lock = json.loads((root / 'MODULE.bazel.lock').read_text())
                record = lock['moduleExtensions']['//:probe.bzl%esp_idf_probe']['general']
                files = [value for value in record['recordedInputs'] if value.startswith('FILE:')]
                self.assertGreater(len(files), 0)
                self.assertLess(len(files), 5)
                self.assertNotIn('component0/source', json.dumps(record))
                self.assertNotIn('Managed input fixture resolved', esp_idf_invoke('build', '//:smoke'))
                self.assertEqual(before, artifact.stat().st_mtime_ns)
                (sdk / 'source.c').write_text('int second;\n')
                self.assertNotIn('Managed input fixture resolved', esp_idf_query())
                (sdk / 'Kconfig').write_text('# changed\n')
                self.assertIn('Managed input fixture resolved', esp_idf_query())
                nested = sdk / 'new_component'
                nested.mkdir()
                (nested / 'idf_component.yml').write_text('dependencies: {}\n')
                self.assertIn('Managed input fixture resolved', esp_idf_query())
                (packages / 'backend.py').write_text('version = 2\n')
                self.assertIn('Managed input fixture resolved', esp_idf_query())
                linked = root / 'linked_backend'
                linked.mkdir()
                (linked / 'backend.py').write_text('version = 1\n')
                try:
                    (packages / 'linked').symlink_to(linked, target_is_directory=True)
                except OSError:
                    pass  # Some hosts do not allow creating directory symlinks.
                else:
                    self.assertIn('Managed input fixture resolved', esp_idf_query())
                    (linked / 'backend.py').write_text('version = 2\n')
                    self.assertIn('Managed input fixture resolved', esp_idf_query())
                subprocess.run(command + ['shutdown'], cwd=root, env=environment, check=True, timeout=30)
                self.assertNotIn('Managed input fixture resolved', esp_idf_invoke('build', '//:smoke'))
                self.assertNotEqual(first['fingerprint'], json.loads(artifact.read_text())['fingerprint'])
            finally:
                subprocess.run(command + ['shutdown'], cwd=root, env=environment,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)


if __name__ == '__main__':
    unittest.main()
