"""Exercise the compiled SDK runner's status, lifecycle, filters and JUnit."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


class EspIdfUnityRunnerTest(unittest.TestCase):
    binaries = []

    def run_case(self, *args, binary=0, filter=None, environment=None):
        env = os.environ.copy()
        for key in ('TESTBRIDGE_TEST_ONLY', 'TEST_TOTAL_SHARDS', 'TEST_SHARD_INDEX',
                    'TEST_SHARD_STATUS_FILE', 'ESP_IDF_UNITY_FIXTURE_HOOK'):
            env.pop(key, None)
        if filter is not None:
            env['TESTBRIDGE_TEST_ONLY'] = filter
        env.update(environment or {})
        with tempfile.TemporaryDirectory(dir=os.environ.get('TEST_TMPDIR')) as directory:
            report = Path(directory) / 'result.xml'
            env['XML_OUTPUT_FILE'] = str(report)
            result = subprocess.run([self.binaries[binary], *args], env=env,
                                    capture_output=True, text=True, timeout=30)
            suite = ET.parse(report).getroot().find('testsuite') if report.exists() else None
        return result, suite

    def test_positive_unicode_and_exact_tag(self):
        result, suite = self.run_case('--unity-tag=pass')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(suite.get('tests'), '1')
        self.assertEqual(suite.get('failures'), '0')
        self.assertEqual(suite.find('testcase').get('name'), 'pass <&" ü')
        result, _ = self.run_case('--unity-tag=pas')
        self.assertNotEqual(result.returncode, 0)

    def test_filter_and_tag_intersection_and_exclusion(self):
        result, suite = self.run_case('--unity-tag=suite', '--unity-exclude-tag=fail', filter='*::pass*')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(suite.get('tests'), '1')
        result, _ = self.run_case('--unity-tag=pass', '--unity-tag=suite', filter='*::pass <?" ü')
        self.assertEqual(result.returncode, 0, result.stderr)
        result, _ = self.run_case('--unity-tag=pass', filter='*::missing')
        self.assertNotEqual(result.returncode, 0)

    def test_assertion_failure_and_xml_escaping(self):
        result, suite = self.run_case('--unity-tag=fail')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(suite.get('failures'), '1')
        self.assertIn('PASS is text', suite.find('testcase/failure').text)
        self.assertIn('<&"', suite.find('testcase/failure').text)

    def test_ignore_has_reason(self):
        result, suite = self.run_case('--unity-tag=ignore')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(suite.get('skipped'), '1')
        self.assertIn('explicit reason', suite.find('testcase/skipped').text)

    def test_setup_and_teardown_fail(self):
        for hook in ('setup', 'teardown'):
            with self.subTest(hook=hook):
                result, suite = self.run_case('--unity-tag=pass', environment={'ESP_IDF_UNITY_FIXTURE_HOOK': hook})
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(suite.get('failures'), '1')
                self.assertIn(hook + ' failed', suite.find('testcase/failure').text)

    def test_unsupported_duplicate_empty_and_invalid_arguments(self):
        for args in (['--unity-tag=device'], ['--unity-tag=duplicate'],
                     ['--unity-tag='], ['--unity-tag=[pass]'], ['--unknown']):
            with self.subTest(args=args):
                result, suite = self.run_case(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(suite.get('errors'), '1')
        result, suite = self.run_case(binary=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(suite.get('errors'), '1')

    def test_sharding_fails_without_status_claim(self):
        result, suite = self.run_case('--unity-tag=pass', environment={'TEST_TOTAL_SHARDS': '2', 'TEST_SHARD_INDEX': '0'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('sharding', result.stderr)
        self.assertEqual(suite.get('errors'), '1')

    def test_premature_success_is_failure(self):
        result, suite = self.run_case('--unity-tag=exit')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('before completing', result.stderr)
        self.assertIsNone(suite)

    def test_failure_count_never_wraps_to_success(self):
        result, suite = self.run_case(binary=2)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(suite.get('tests'), '256')
        self.assertEqual(suite.get('failures'), '256')


if __name__ == '__main__':
    EspIdfUnityRunnerTest.binaries = [str(Path(value).resolve()) for value in sys.argv[1:4]]
    unittest.main(argv=[sys.argv[0], *sys.argv[4:]])
