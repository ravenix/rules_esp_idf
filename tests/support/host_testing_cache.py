"""Measure host test edits against raw firmware actions and actual spawns."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from tests.support.cache_graph import EspIdfGraph
from tests.support.execution_cache import esp_idf_local_spawns


def esp_idf_host_cache_probe(root, options, report):
    root = Path(root)
    workspace, rules = root / 'consumer', root / 'rules'
    command = [options.bazel, '--nohome_rc', '--nosystem_rc', '--output_base=' + str(root / 'output')]
    common = ['--noshow_progress', '--jobs=8']
    if options.repository_cache:
        common += ['--repository_cache=' + options.repository_cache]
    evidence = report.setdefault('cache', {})

    def run(stage, *extra):
        profile = root / (stage + '.profile.gz')
        result = subprocess.run(command + ['test', *common, '//:image', '//:sdk_unity', '//:framework_free',
                                '--test_output=errors', '--noslim_profile', '--profile=' + str(profile), *extra],
                                cwd=workspace, capture_output=True, text=True, timeout=3600)
        (root / (stage + '.log')).write_text(result.stdout + result.stderr)
        if result.returncode:
            raise AssertionError(stage + ': ' + result.stdout + result.stderr)
        counts = dict(Counter(item['mnemonic'] for item in esp_idf_local_spawns(profile)))
        evidence[stage] = dict(local_spawns=counts, cached_tests=(result.stdout + result.stderr).count('(cached)'))
        return counts

    def graph(stage, *extra):
        result = subprocess.run(command + ['aquery', *common, 'deps(//:image)', '--output=jsonproto', *extra],
                                cwd=workspace, capture_output=True, text=True, timeout=3600)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        path = root / (stage + '-actions.json')
        path.write_text(result.stdout)
        parsed = EspIdfGraph(path)
        mnemonics = tuple({action['mnemonic'] for action in parsed.actions})
        records = parsed.records(mnemonics=mnemonics)
        assert not any('/private/testing/' in value or '/host_fake.c' in value for value in parsed.paths.values()), 'Host-only inputs entered image graph'
        digest = hashlib.sha256(json.dumps(sorted((list(key), value) for key, value in records.items()), sort_keys=True).encode()).hexdigest()
        evidence.setdefault(stage, {}).update(raw_action_fingerprint=digest, actions=len(records))
        return records

    def no_firmware(counts):
        assert not any(name.startswith('EspIdf') and number for name, number in counts.items()), counts

    build = workspace / 'BUILD.bazel'
    original_build = build.read_text()
    fake = workspace / 'host_fake.c'
    adapter = rules / 'esp_idf/private/testing/unity_output.c'
    source = workspace / 'mean.c'
    original_adapter, original_source = adapter.read_text(), source.read_text()
    try:
        # Source membership is explicit and bound before the measured baseline.
        text = original_build.replace('srcs = ["framework_free.cpp"],', 'srcs = ["framework_free.cpp", "host_fake.c"],')
        assert text != original_build, 'Missing host fixture source declaration'
        build.write_text(text)
        fake.write_text('int esp_idf_test_fake_revision(void) { return 0; }\n')
        run('cache-baseline')
        baseline = graph('cache-baseline')
        counts = run('cache-unchanged')
        assert not counts, counts
        assert evidence['cache-unchanged']['cached_tests'] == 2, evidence['cache-unchanged']
        counts = run('cache-filter', '--test_filter=*::Mean of a test vector')
        no_firmware(counts)
        assert not counts.get('CppCompile'), counts
        assert graph('cache-filter', '--test_filter=*::Mean of a test vector') == baseline, 'Filter changed raw image actions'
        counts = run('cache-tags', '--test_arg=--unity-tag=mean')
        no_firmware(counts)
        assert not counts.get('CppCompile'), counts
        assert graph('cache-tags', '--test_arg=--unity-tag=mean') == baseline, 'Tag changed raw image actions'
        fake.write_text('int esp_idf_test_fake_revision(void) { return 1; }\n')
        counts = run('cache-fake')
        no_firmware(counts)
        assert counts.get('CppCompile') == 1, counts
        assert graph('cache-fake') == baseline, 'Fake edit changed raw image actions'
        adapter.write_text(original_adapter.replace('putchar(character);', 'putchar(character);\n    if (character == \'\\n\') fputs("[adapter probe]", stdout);'))
        counts = run('cache-adapter')
        no_firmware(counts)
        assert counts.get('CppCompile') == 1, counts
        assert graph('cache-adapter') == baseline, 'Adapter edit changed raw image actions'
        adapter.write_text(original_adapter)
        run('cache-adapter-restored')
        source.write_text(original_source.replace('int sum = 0;', 'volatile int esp_idf_probe_zero = 0;\n    int sum = esp_idf_probe_zero;'))
        assert source.read_text() != original_source, 'Missing original mean initialization'
        counts = run('cache-common-source')
        assert counts.get('EspIdfCompile') == 1 and not counts.get('EspIdfConfigure'), counts
        source.write_text(original_source)
        run('cache-source-restored')
        evidence['status'] = 'passed'
    finally:
        build.write_text(original_build)
        adapter.write_text(original_adapter)
        source.write_text(original_source)
        fake.unlink(missing_ok=True)
