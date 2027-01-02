"""Offline regression proof for the delivery example."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Diagnose(unittest.TestCase):
    def test_walkthrough(self):
        run = subprocess.run([sys.executable, '-S', '-m', 'evals.evaluate', 'diagnose'],
                             cwd=ROOT, text=True, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('RED: fee(50) = 5, expected 0', run.stdout)
        self.assertIn('GREEN: 49 -> 5, 50 -> 0, 51 -> 0', run.stdout)
        self.assertIn('RED again: fee(50) = 5', run.stdout)
        self.assertIn('Rejected: replayed evidence, edited evidence, changed criteria', run.stdout)

    def test_green_without_files_is_not_a_result(self):
        run = subprocess.run([sys.executable, '-S', '-m', 'evals.evaluate', 'diagnose'],
                             cwd=ROOT, text=True, capture_output=True, timeout=30,
                             env={**os.environ, 'RG_TEST_DROP_EVIDENCE': '1'})
        self.assertEqual(run.returncode, 1)
        self.assertIn('evidence file missing', run.stderr)
        self.assertNotIn('GREEN:', run.stdout)

    def test_evidence_binds_both_trial_and_result(self):
        from evals.diagnose import expect
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp)
            (case / 'evidence').mkdir()
            receipt = case / 'evidence/1.out'
            receipt.write_bytes(b'first 0\n')
            expect(case, 'first', 0)
            for bad in (b'first 0\n', b'second 5\n', b'second 0\nextra\n'):
                receipt.write_bytes(bad)
                with self.subTest(bad=bad), self.assertRaisesRegex(SystemExit, 'Unexpected evidence'):
                    expect(case, 'second', 0)
