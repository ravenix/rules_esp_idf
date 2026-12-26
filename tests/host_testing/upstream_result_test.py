"""Check actual original SDK positive and deliberately failing Unity cases."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


class EspIdfUpstreamResultTest(unittest.TestCase):
    binary = None

    def test_original_sdk_positive_and_negative_results(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('TEST_TMPDIR')) as directory:
            for args, selected, failures in ((['--unity-exclude-tag=fails'], 2, 0), ([], 3, 1)):
                report = Path(directory) / 'result.xml'
                env = os.environ.copy()
                env.pop('TESTBRIDGE_TEST_ONLY', None)
                env['XML_OUTPUT_FILE'] = str(report)
                result = subprocess.run([self.binary, *args], env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode == 0, failures == 0, result.stdout + result.stderr)
                suite = ET.parse(report).getroot().find('testsuite')
                self.assertEqual(int(suite.get('tests')), selected)
                self.assertEqual(int(suite.get('failures')), failures)
                self.assertEqual(suite.get('skipped'), '0')
                self.assertIn('Mean of a test vector', [item.get('name') for item in suite.findall('testcase')])


if __name__ == '__main__':
    EspIdfUpstreamResultTest.binary = str(Path(sys.argv.pop(1)).resolve())
    unittest.main()
