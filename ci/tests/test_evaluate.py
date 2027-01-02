"""Model-free controls for the local Evaluate entry point."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class Evaluate(unittest.TestCase):
    def test_example_rejects_agreement_as_recall_without_dependencies(self):
        run = subprocess.run([sys.executable, '-S', '-m', 'evals.evaluate', 'example'],
                             cwd=ROOT, text=True, capture_output=True, env={'PATH': ''})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('accepted: TPR=0.5', run.stdout)
        self.assertIn('rejected: TPR=0.8', run.stdout)

    def test_blind_grader_turns_example_red(self):
        from evals.evaluate import example
        with patch('evals.agentic.tasks._verifiers.check_eval_ladder.exact_number', return_value=True):
            with self.assertRaisesRegex(SystemExit, 'negative control'):
                example()

    def test_doctor_reports_independent_prerequisites_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = subprocess.run([sys.executable, '-S', '-m', 'evals.evaluate', 'doctor'],
                                 cwd=ROOT, text=True, capture_output=True,
                                 env={'PATH': tmp, 'TMPDIR': str(Path(tmp) / 'missing')})
        self.assertEqual(run.returncode, 1, run.stderr)
        for hint in ('TMPDIR', 'candidate-requirements.txt', 'PROMPTFOO_HOME', 'bwrap'):
            self.assertIn(hint, run.stdout)
        self.assertNotIn('Traceback', run.stderr)

    def test_test_command_propagates_the_whole_gate_status(self):
        from evals.evaluate import main
        # Don't recursively start cheap from its own discovery suite.
        with patch.object(sys, 'argv', ['evaluate', 'test']), patch('subprocess.call', return_value=17) as run:
            self.assertEqual(main(), 17)
            run.assert_called_once_with([ROOT / 'evals/cheap/run.sh'], cwd=ROOT)

    def test_toolchain_receipt_uses_configured_package(self):
        from evals.agentic.run import _detect_toolchain
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, PROMPTFOO_HOME=folder):
            Path(folder, 'package.json').write_text('{"version":"test-marker"}')
            self.assertEqual(_detect_toolchain()['promptfoo'], 'test-marker')

    def test_no_implicit_promptfoo_install(self):
        env = os.environ.copy()
        env.pop('PROMPTFOO_HOME', None)
        env.pop('NPX_CACHE_ROOT', None)
        with tempfile.TemporaryDirectory() as tmp:
            for script, args in [('promptfoo.sh', ['--version']), ('netproof.sh', ['--artifacts', tmp])]:
                with self.subTest(script=script):
                    run = subprocess.run([ROOT / 'evals/redteam/bin' / script, *args],
                                         env=env, text=True, capture_output=True)
                    self.assertNotEqual(run.returncode, 0)
                    self.assertIn('export PROMPTFOO_HOME', run.stderr)
                    self.assertNotIn('/home/', run.stderr)

    def test_missing_sandbox_is_not_an_empty_subject_verdict(self):
        from evals.agentic.tests.test_corpus import run_verifier
        tasks = ROOT / 'evals/agentic/tasks'
        with tempfile.TemporaryDirectory() as empty, patch.dict(os.environ, PATH=empty):
            with self.assertRaisesRegex(AssertionError, 'agent-compiler-neg-01.*bwrap'):
                run_verifier('evals/agentic/tasks/_verifiers/verify_outcome.py',
                             tasks / 'agent-compiler/agent-compiler-neg-01/fixtures/pass',
                             card_id='agent-compiler-neg-01')
