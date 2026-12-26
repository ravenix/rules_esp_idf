"""Counterprobes demonstrate that the example fakes do not silently pass."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


class EspIdfFreeRtosResultTest(unittest.TestCase):
    binary = None

    def test_bad_expectations_and_unexpected_calls_fail(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('TEST_TMPDIR')) as directory:
            report = Path(directory) / 'result.xml'
            env = os.environ.copy()
            env.pop('TESTBRIDGE_TEST_ONLY', None)
            env['XML_OUTPUT_FILE'] = str(report)
            result = subprocess.run([self.binary, '--unity-tag=negative'], env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            suite = ET.parse(report).getroot().find('testsuite')
            self.assertEqual(suite.get('tests'), '3')
            self.assertEqual(suite.get('failures'), '3')
            self.assertEqual(suite.get('skipped'), '0')
            for case in suite.findall('testcase'):
                self.assertIsNotNone(case.find('failure'), case.get('name'))


if __name__ == '__main__':
    EspIdfFreeRtosResultTest.binary = str(Path(sys.argv.pop(1)).resolve())
    unittest.main()
