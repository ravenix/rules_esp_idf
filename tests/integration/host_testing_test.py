"""Isolated public host/firmware consumer using actual selected SDK sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from tests.support.paths import esp_idf_bazel, esp_idf_materialize_rules, esp_idf_module_root
from tests.support.cache_graph import EspIdfGraph


def esp_idf_host_testing(root, options):
    rules = esp_idf_materialize_rules(root / 'rules', options.rules_root)
    workspace = root / 'consumer'
    workspace.mkdir(exist_ok=True)
    for source in (rules / 'tests/fixtures/host_testing').iterdir():
        target = workspace / source.name.removesuffix('.tpl')
        content = source.read_text().replace('RULES_ROOT', rules.as_posix()).replace('SDK_VERSION', options.version).replace('TEST_CHIP', options.chip)
        target.write_text(content)
    shutil.copy2(rules / 'tests/host_testing/framework_free.cpp', workspace / 'framework_free.cpp')
    (workspace / '.bazelrc').write_text('common --enable_bzlmod\ncommon --lockfile_mode=off\nbuild --incompatible_strict_action_env\n')
    command = [options.bazel, '--nohome_rc', '--nosystem_rc', '--output_base=' + str(root / 'output')]
    flags = ['--noshow_progress', '--jobs=8']
    if options.repository_cache:
        flags += ['--repository_cache=' + options.repository_cache]
    report = dict(sdk=options.version, chip=options.chip, bazel=options.bazel, status='running', stages={})

    def run(stage, operation, *arguments, expected=0):
        result = subprocess.run(command + [operation, *flags, *arguments], cwd=workspace,
                                capture_output=True, text=True, timeout=3600)
        (root / (stage + '.log')).write_text(result.stdout + result.stderr)
        if result.returncode != expected:
            raise AssertionError(stage + ': ' + result.stdout + result.stderr)
        report['stages'][stage] = dict(status=result.returncode)
        return result

    try:
        # Bind original files explicitly before testing editable, private copies.
        paths = [
            'examples/system/unit_test/components/testable/mean.c',
            'examples/system/unit_test/components/testable/include/testable.h',
        ]
        run('source-files', 'build', *['@sdk_sources//:' + path for path in paths])
        source_root = next((root / 'output/external').glob('*+sdk_sources'))
        for path in paths:
            source = source_root / path
            shutil.copy2(source, workspace / source.name)
        report['original_sources'] = {Path(path).name: hashlib.sha256((source_root / path).read_bytes()).hexdigest() for path in paths}
        run('host', 'test', '//:framework_free', '//:sdk_unity', '--test_output=errors')
        xml = ET.parse(workspace / 'bazel-testlogs/sdk_unity/test.xml').getroot().find('testsuite')
        assert xml.get('tests') == '2' and xml.get('failures') == '0', ET.tostring(xml)
        raw = root / 'host-actions.json'
        result = run('host-graph', 'aquery', 'deps(//:framework_free)', '--output=jsonproto')
        raw.write_text(result.stdout)
        graph = EspIdfGraph(raw)
        assert not any('/private/testing/' in path for path in graph.paths.values()), 'Framework-free graph acquired Unity'
        assert not any('UNITY_INCLUDE_CONFIG_H' in value for action in graph.actions for value in action.get('arguments', [])), 'Unity flags leaked'
        report['framework_free_has_unity'] = False
        build = workspace / 'BUILD.bazel'
        build.write_text(build.read_text() + '\ncc_library(name="invalid_unity_consumer", deps=["@sdk//testing:unity"])\n')
        rejected = run('testonly', 'build', '//:invalid_unity_consumer', expected=1)
        assert 'testonly' in rejected.stderr.lower(), rejected.stderr
        report['production_unity_dependency_rejected'] = True
        run('firmware', 'build', '//:image')
        binary = workspace / 'bazel-bin/image/image.bin'
        elf = workspace / 'bazel-bin/image/image.elf'
        assert binary.stat().st_size and elf.stat().st_size
        assert b'testable_mean\0' in elf.read_bytes(), 'Shared source implementation missing in firmware'
        report['firmware_sha256'] = hashlib.sha256(binary.read_bytes()).hexdigest()
        if options.cache_probe:
            from tests.support.host_testing_cache import esp_idf_host_cache_probe
            esp_idf_host_cache_probe(root, options, report)
        report['status'] = 'passed'
    except Exception as error:
        report.update(status='failed', error=str(error))
        raise
    finally:
        (root / 'report.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
        destination = os.environ.get('TEST_UNDECLARED_OUTPUTS_DIR')
        if destination:
            for pattern in ('*.log', '*.profile.gz'):
                for source in root.glob(pattern):
                    shutil.copy2(source, Path(destination) / source.name)
            shutil.copy2(root / 'report.json', Path(destination) / 'report.json')
        subprocess.run(command + ['shutdown'], cwd=workspace, capture_output=True, timeout=60)


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bazel', default=None)
    parser.add_argument('--rules-root', type=Path, default=None)
    parser.add_argument('--work-root', type=Path)
    parser.add_argument('--repository-cache')
    # Origin: representative SDK and RISC-V native fixture selections.
    # Rationale: coverage choices do not define a chip or SDK support whitelist.
    parser.add_argument('--version', default='6.1.1')
    parser.add_argument('--chip', default='esp32c3')
    parser.add_argument('--cache-probe', action='store_true')
    options = parser.parse_args()
    options.bazel = options.bazel or esp_idf_bazel()
    options.rules_root = options.rules_root or esp_idf_module_root()
    if options.work_root:
        options.work_root.mkdir(parents=True, exist_ok=True)
        esp_idf_host_testing(options.work_root.resolve(), options)
    else:
        with tempfile.TemporaryDirectory(prefix='esp-idf-host-testing-', dir=os.environ.get('TEST_TMPDIR')) as directory:
            esp_idf_host_testing(Path(directory), options)


if __name__ == '__main__':
    esp_idf_main()
