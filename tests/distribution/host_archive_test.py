"""Execute real host cases from an isolated release archive, across selected SDKs."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET

from tests.support.paths import esp_idf_bazel


def esp_idf_host_archive(root, options):
    with tarfile.open(options.archive) as stream:
        stream.extractall(root, filter='data')
    workspace = root / 'rules_esp_idf'
    module = workspace / 'MODULE.bazel'
    original = module.read_text()
    # Origin: the root's explicit development SDK declaration, not consumer inputs.
    # Rationale: exercise the unchanged host suite with two qualified SDK profiles.
    selection = 'name = "esp_idf",\n    version = "6.1",'
    assert original.count(selection) == 1, 'Expected one development SDK selection'
    command = [options.bazel, '--nohome_rc', '--nosystem_rc', '--output_base=' + str(root / 'output')]
    # Qualification must execute each selected SDK's cases, even for equal bytes.
    flags = ['--noshow_progress', '--jobs=8', '--test_output=errors', '--nocache_test_results']
    if options.repository_cache:
        flags += ['--repository_cache=' + options.repository_cache]
    report = dict(status='running', sdk_results={})
    try:
        for version in options.versions:
            module.write_text(original.replace(selection, selection.replace('"6.1"', json.dumps(version))))
            result = subprocess.run(command + ['test', '//tests/host_testing:esp_idf_host_tests', *flags],
                                    cwd=workspace, capture_output=True, text=True, timeout=3600)
            (root / (version + '.log')).write_text(result.stdout + result.stderr)
            if result.returncode:
                raise AssertionError(version + ': ' + result.stdout + result.stderr)
            logs = workspace / 'bazel-testlogs/tests/host_testing'
            query = subprocess.run(command + ['query', 'tests(//tests/host_testing:esp_idf_host_tests)',
                                              '--noshow_progress'], cwd=workspace, capture_output=True,
                                   text=True, timeout=180)
            if query.returncode:
                raise AssertionError(query.stdout + query.stderr)
            results = {}
            for label in sorted(query.stdout.splitlines()):
                assert label.startswith('//tests/host_testing:'), label
                name = label.split(':', 1)[1]
                path = logs / name / 'test.xml'
                document = ET.parse(path)
                cases = document.findall('.//testcase')
                assert cases and not document.findall('.//failure') and not document.findall('.//error'), path
                results[name] = dict(cases=len(cases), skipped=len(document.findall('.//skipped')))
            assert results, 'Empty host suite'
            assert results['esp_idf_upstream_unity_test'] == dict(cases=2, skipped=0), results
            assert results['esp_idf_freertos_example_test'] == dict(cases=3, skipped=0), results
            report['sdk_results'][version] = results
        report['status'] = 'passed'
    except Exception as error:
        report.update(status='failed', error=str(error))
        raise
    finally:
        module.write_text(original)
        (root / 'report.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
        destination = os.environ.get('TEST_UNDECLARED_OUTPUTS_DIR')
        if destination:
            for path in [root / 'report.json', *root.glob('*.log')]:
                shutil.copy2(path, Path(destination) / path.name)
        subprocess.run(command + ['shutdown'], cwd=workspace, capture_output=True, timeout=60)


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--bazel')
    parser.add_argument('--repository-cache')
    parser.add_argument('--work-root', type=Path)
    # Origin: SDK selections with executed host/profile qualification.
    # Rationale: representative compatibility evidence, not a release support whitelist.
    parser.add_argument('--versions', nargs='+', default=['6.1', '6.1.1'])
    options = parser.parse_args()
    if not options.archive:
        from python.runfiles import runfiles
        options.archive = Path(runfiles.Create().Rlocation('rules_esp_idf/tests/distribution/rules_esp_idf.tar.gz'))
    options.bazel = options.bazel or esp_idf_bazel()
    if options.work_root:
        options.work_root.mkdir(parents=True, exist_ok=True)
        esp_idf_host_archive(options.work_root.resolve(), options)
    else:
        with tempfile.TemporaryDirectory(prefix='esp-idf-host-archive-', dir=os.environ.get('TEST_TMPDIR')) as directory:
            esp_idf_host_archive(Path(directory), options)


if __name__ == '__main__':
    esp_idf_main()
