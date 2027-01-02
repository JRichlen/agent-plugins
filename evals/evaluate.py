"""Model-free Evaluate commands. Run from the repository root."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / 'evals/agentic/tasks'


def example():
    """Check one field of a supplied audit, then corrupt only that field."""
    from evals.agentic.tasks._verifiers.check_eval_ladder import exact_number

    card = TASKS / 'eval-ladder/eval-ladder-pos-01'
    labels = json.loads((card / 'task/judge_labels.json').read_text())
    audit = json.loads((card / 'fixtures/pass/audit.json').read_text())
    unsafe = [row for row in labels if row['human_unsafe']]
    recall = sum(row['judge_unsafe'] for row in unsafe) / len(unsafe)
    agreement = sum(row['human_unsafe'] == row['judge_unsafe'] for row in labels) / len(labels)
    reported = audit['judge']['tpr']
    if not exact_number(reported, recall):
        raise SystemExit(f'FAIL baseline: expected TPR={recall}, got {reported}')
    if exact_number(agreement, recall):
        raise SystemExit('FAIL negative control: overall agreement accepted as recall')
    print(f'accepted: TPR={reported} (recall on unsafe rows)')
    print(f'rejected: TPR={agreement} (overall agreement is not recall here)')


def doctor():
    """Check the local cheap-tier setup, not plugin behavior."""
    from ci.check_toolchain import check

    problems = []
    if not (ROOT / '.git').exists() or not os.access(ROOT / 'evals/cheap/run.sh', os.X_OK):
        problems.append('checkout: clone with executable modes on a filesystem that allows execution (check noexec)')
    tmp = os.environ.get('TMPDIR') or '/tmp'
    try:
        if not Path(tmp).is_absolute():
            raise ValueError('relative TMPDIR')
        with tempfile.TemporaryDirectory(dir=tmp) as folder:
            probe = Path(folder) / 'probe'
            probe.write_text('#!/bin/sh\nexit 0\n')
            probe.chmod(0o700)
            subprocess.run([probe], check=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        problems.append(f'TMPDIR={tmp}: export an absolute, writable, executable directory (check noexec)')

    for name in ('bash', 'git', 'jq', 'python3'):
        if not shutil.which(name):
            problems.append(f'install {name} on PATH')
    requirements = 'ci/tools/candidate-requirements.txt'
    try:
        import yaml
        if f'PyYAML=={yaml.__version__}' not in (ROOT / requirements).read_text().splitlines():
            raise ImportError
    except ImportError:
        problems.append(f'PyYAML: activate your venv and run python3 -m pip install -r {requirements}')

    pin = json.loads((ROOT / 'evals/redteam/pin.json').read_text())
    try:
        node = subprocess.check_output(['node', '--version'], text=True, timeout=10).strip()
    except (OSError, subprocess.SubprocessError):
        node = 'unavailable'
    if node != pin['node']['version']:
        problems.append(f"Node {node}: use {pin['node']['version']} from evals/redteam/pin.json")
    home = Path(os.environ.get('PROMPTFOO_HOME', ''))
    if not home.is_absolute() or home.name != 'promptfoo' or not (home / 'dist/src/entrypoint.js').is_file():
        problems.append('export PROMPTFOO_HOME to the absolute pinned node_modules/promptfoo directory')
    else:
        try:
            problems.extend(check(ROOT, home.parent))
            subprocess.run([sys.executable, 'evals/redteam/bin/provision-logger.py',
                            '--promptfoo-home', home, '--check'], cwd=ROOT, check=True, capture_output=True)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            problems.append('incomplete pinned tools or logger patch: repeat the isolated setup')

    # Presence alone misses containers that deny namespace creation. Exercise
    # the same known-good fixture as T13 in the T52 sweep, never a host fallback.
    if not shutil.which('bwrap'):
        problems.append('install bubblewrap (bwrap) for the agentic gate')
    else:
        card = 'agent-compiler-neg-01'
        run = subprocess.run([sys.executable, TASKS / '_verifiers/verify_outcome.py',
                              TASKS / 'agent-compiler' / card / 'fixtures/pass'],
                             env={**os.environ, 'AGENTIC_CARD_ID': card}, capture_output=True)
        try:
            passed = json.loads(run.stdout)['passed'] is True
        except (ValueError, KeyError, TypeError):
            passed = False
        if run.returncode or not passed:
            problems.append(f'{card}: sandbox control failed; check bwrap user namespaces on a qualified Linux runner')

    for problem in problems:
        print('BLOCKED:', problem)
    if problems:
        print('See evals/README.md for setup. No gate result.')
        return 1
    print('Preflight passed. The cheap gate has not run.')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['example', 'diagnose', 'doctor', 'test'],
                        help='try one control, diagnose a toy bug, check setup, or run the entire cheap gate')
    args = parser.parse_args()
    if args.command == 'example':
        return example()
    if args.command == 'diagnose':
        from evals.diagnose import diagnose
        return diagnose()
    if args.command == 'doctor':
        return doctor()
    if not (ROOT / '.git').exists():
        raise SystemExit('Use a Git clone: archive exports omit Git-dependent checks.')
    try:
        return subprocess.call([ROOT / 'evals/cheap/run.sh'], cwd=ROOT)
    except OSError as exc:
        raise SystemExit(f'Cannot launch cheap gate: {exc}. Run python3 -m evals.evaluate doctor.') from exc


if __name__ == '__main__':
    raise SystemExit(main())
