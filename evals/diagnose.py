"""Rehearse Diagnose → Verify on disposable copies, never on user code."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / 'plugins/verify-before-claim/skills'
SCAFFOLD = SKILLS / 'criteria-contract/scripts/scaffold-run.sh'
RECONCILE = SKILLS / 'reconcile/scripts/reconcile.sh'

# Fixed expressions in the pinned criteria. Never take commands from the user.
CHECKS = (('fee(50)', 0), ('[fee(49), fee(51)]', [5, 0]),
          ('[checkout(55, 5), checkout(50, 0)]', [0, 0]))


def contract():
    return ''.join(
        f'## #{n} {expr} must give {want}\n'
        f'check_cmd: "$PYTHON" -EBS -c \'import os; from delivery import fee, checkout; '
        f'got = {expr}; print(os.environ["TRIAL"], got); raise SystemExit(got != {want})\'\n'
        for n, (expr, want) in enumerate(CHECKS, 1))


def run(script, *args, status=0, markers=()):
    trial = uuid4().hex
    env = {**os.environ, 'PYTHON': sys.executable, 'TRIAL': trial}
    proc = subprocess.run(['bash', script, *args], text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, env=env)
    if proc.returncode != status or not all(m in proc.stdout for m in markers):
        raise SystemExit(f'Unexpected {script.name} result ({proc.returncode}): {proc.stdout}')
    return trial


def matches(output, trial, value):
    return output == f'{trial} {value}\n'.encode()


def expect(case, trial, *values):
    for n, value in enumerate(values, 1):
        output = (case / f'evidence/{n}.out').read_bytes()
        if not matches(output, trial, value):
            raise SystemExit(f'Unexpected evidence for #{n}: {output!r}')


def walkthrough(root):
    args = ('--slug', 'delivery', '--root', root)
    run(SCAFFOLD, *args)
    case = root / '.redgate/delivery'
    (case / 'CRITERIA.md').write_text(contract())
    toy = case / 'delivery.py'
    original = Path(__file__).with_name('delivery.py').read_text()
    toy.write_text(original)
    checker = case / 'check.sh'

    for _ in range(2):
        red = run(checker, status=1, markers=('#1 FAIL', '#2 PASS', '#3 FAIL'))
        expect(case, red, 5, [5, 0], [5, 5])
    print('Coupon or no coupon: both charge 5. The direct fee fails too.')
    print('RED: fee(50) = 5, expected 0')
    neighbors = case / 'evidence/2.out'
    replay = neighbors.read_bytes()

    # Make the neighboring prices fail too before trusting their check.
    toy.write_text(original.replace('net > 50', 'net < 50'))
    control = run(checker, status=1, markers=('#2 FAIL',))
    expect(case, control, 5, [0, 5], [5, 5])
    toy.write_text(original)
    run(SCAFFOLD, '--pin', 'delivery', '--root', root, markers=('pinned:',))
    print('Pinned the three checks. Change > to >= in a scratch copy.')

    toy.write_text(original.replace('net > 50', 'net >= 50'))
    green = run(RECONCILE, *args, markers=('VERDICT PASS',))
    expect(case, green, 0, [5, 0], [0, 0])
    print('GREEN: 49 -> 5, 50 -> 0, 51 -> 0; both checkouts free')

    # Same values, wrong trial; then right trial, wrong values.
    edited = neighbors.read_bytes().replace(b'[5, 0]', b'[0, 0]')
    if matches(replay, green, [5, 0]) or matches(edited, green, [5, 0]):
        raise SystemExit('Evidence control failed: replay or edit accepted')

    # Mutate separate copies. Leave the pinned, fixed case intact.
    broken = shutil.copytree(case, root / 'broken/.redgate/delivery')
    (broken / 'delivery.py').write_text(original)
    again = run(RECONCILE, '--slug', 'delivery', '--root', root / 'broken', status=1,
                markers=('#1\tFAIL', '#2\tPASS', '#3\tFAIL'))
    expect(broken, again, 5, [5, 0], [5, 5])
    print('RED again: fee(50) = 5; neighbors still pass')
    drift = shutil.copytree(case, root / 'drift/.redgate/delivery')
    (drift / 'CRITERIA.md').write_text(contract() + '\n')
    run(RECONCILE, '--slug', 'delivery', '--root', root / 'drift', status=1, markers=('CRITERIA drift',))
    print('Rejected: replayed evidence, edited evidence, changed criteria')


def diagnose():
    try:
        with tempfile.TemporaryDirectory() as folder:
            walkthrough(Path(folder))
    except OSError as exc:
        raise SystemExit(f'Cannot run tutorial: {exc}. Check Bash, coreutils and temporary storage.') from exc
