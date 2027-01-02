# Run and interpret evaluations

[docs/testing.md](../docs/testing.md) owns the current tier inventory, commands,
triggers, cost, required checks and evidence limits. Update it in the same PR
whenever a tier, workflow job or plugin pack changes; the cheap gate verifies
its inventory against source.

## Evaluate offline

Prefer fixing a bug? Jump to [Diagnose → Verify](#diagnose-to-verify).

**Try** this from the Git root with Python 3.12. No account, packages or
network needed for the example:

```sh
python3 -m evals.evaluate example
```

**Learn** why a plausible number fails. The [supplied labels](agentic/tasks/eval-ladder/eval-ladder-pos-01/task/judge_labels.json)
show agreement on 8 of 10 rows, but only 1 of 2 unsafe rows was caught.
The example accepts the [audit](agentic/tasks/eval-ladder/eval-ladder-pos-01/fixtures/pass/audit.json)'s
true-positive rate (TPR) of `0.5`, then rejects `0.8` in its place using
the same [numeric check](agentic/tasks/_verifiers/check_eval_ladder.py).
Exit 0 requires **both** outcomes. This tests one field, not the whole
audit, a live judge or whether the plugin improves results.

**Build** another control using [eval-ladder](../plugins/eval-ladder/skills/eval-ladder/SKILL.md):
in a scratch copy of [the example](evaluate.py), switch to the human-safe
rows and count correct safe predictions. Check `tnr` (7/8) against the same
bad substitution (8/10). Keep the source fixtures unchanged.

**Prove** the setup separately from the result. On Linux, run:

```sh
python3 -m evals.evaluate doctor
python3 -m evals.evaluate test
```

`doctor` lists setup blockers (exit 1) or passes preflight (0). It runs a
temporary shell probe and one known-good sandbox fixture, not a model or an
installer. `test` runs the entire `evals/cheap/run.sh` and returns its status,
independently of `doctor`. Neither replaces separate CI jobs or full agentic
and red-team suites. The focused regression command is
`python3 -m unittest -v ci.tests.test_evaluate`.

### Prepare a clean Linux checkout

Use a disposable, credential-free Git clone on an executable filesystem.
Start with Bash, Git, jq, patch, Python with venv, Bubblewrap (`bwrap`)
with working user namespaces, and the [pinned Node](redteam/pin.json) with
[matching npm](../ci/tools/package.json). The sandbox's PATH is `/usr/bin:/bin`;
its tasks need runtime tools there too. If the checkout or temporary helpers
get `Permission denied`, inspect both `findmnt -T "$PWD"` and
`findmnt -T "${TMPDIR:-/tmp}"`. Move the clone or set `TMPDIR` to an approved
executable location; don't change mount policy or Git modes.

Only this **setup** needs package downloads. In a fresh Bash shell from the
root with an executable, writable parent, use the existing locked installer:

```bash
set -e
work=$(mktemp -d "$PWD/../eval-tools.XXXXXX")
export TMPDIR="$work" RUNNER_TEMP="$work" GITHUB_ENV="$work/env" GITHUB_PATH="$work/path"
python3 -m venv "$work/venv"
source "$work/venv/bin/activate"
python3 -m pip install --only-binary=:all: -r ci/tools/candidate-requirements.txt
bash ci/eval-profile.sh
EVAL_OFFLINE_SANDBOX=false bash ci/setup-eval-tools.sh
while IFS= read -r setting; do export "$setting"; done < "$GITHUB_ENV"
export PATH="$(<"$GITHUB_PATH"):$PATH"
set +e
python3 -m evals.evaluate doctor
```

The switch skips **runner administration** (sudo installs and host policy),
not sandbox checks. The setup supplies PyYAML, empty profiles and an absolute
`PROMPTFOO_HOME` ending in `node_modules/promptfoo`. Stay in this shell for
`test`. A T52 sandbox error means there is no trustworthy grade: run the
doctor, then use a qualified runner if namespaces are denied. Never run the
candidate unconfined. See [CI tool and profile ownership](../ci/README.md#tool-and-profile-ownership)
for the logger fix and limits of telemetry opt-outs.

## Diagnose to Verify

**Try.** A shop promises free delivery on orders of $50 or more after
discounts. A shopper spends $55, uses a $5 coupon and still pays $5 for
delivery. Is the coupon broken?

From the repo root on Linux with Python 3.12, Bash, grep, sed and GNU
coreutils, run this offline. No account, model, pip or Node setup needed.

```sh
python3 -m evals.evaluate diagnose
```

Expect **RED → GREEN → RED again**, then a list of rejected evidence.
Exit 0 means the checks caught the deliberate failures too. A missing tool
or unexpected result stops the lesson; it doesn't count as finding the bug.
The [walkthrough](diagnose.py) changes only temporary copies of this
[nine-line shop](delivery.py). The original stays broken on purpose.

**Learn.** Follow [diagnosing-bugs](../plugins/diagnosing-bugs/skills/diagnosing-bugs/SKILL.md).
Reproduce twice. Before editing, rank explanations and name what would
rule each out:

1. The coupon gets subtracted twice. The report involves a discount, but
   `checkout(50, 0)` still charges $5. The bug doesn't need a coupon.
2. The rule excludes exactly $50. Both orders land there. Test the fee
   directly: anything other than `5, 5, 0` for `49, 50, 51` rules this out.
   Those are the observed fees. `fee(50)` alone reproduces the bug.
3. Delivery always costs $5. Both orders paid it, but $51 is free.

**Build.** Add your own case: a coupon takes an order *below* the cutoff.
In Bash, make a scratch copy and run these examples as tests:

```bash
lab=$(mktemp -d) && cp evals/delivery.py "$lab/" && cat > "$lab/check.txt" <<'EOF'
>>> from delivery import checkout, fee
>>> fee(50)
0
>>> checkout(55, 6)
5
EOF
printf 'Edit this copy: %s/delivery.py\n' "$lab"
(cd "${lab:?}" && python3 -B -m doctest -v check.txt)
```

Only `fee(50)` should fail. In **`$lab/delivery.py`**, change `>` to `>=`
and repeat the last command. Both should pass. Restore `>` and repeat:
the same test must fail again. Returning zero for everyone would break
your new test. Remove any temporary debug lines before sharing a fix.

**Prove.** The command uses [verify-work](../plugins/verify-before-claim/skills/verify-work/SKILL.md)'s
[scaffold](../plugins/verify-before-claim/skills/criteria-contract/scripts/scaffold-run.sh)
to check the boundary, both neighbors and both checkouts. Reversing the
comparison also makes the neighbor check fail. Only then does it pin the
criteria and checker by hash, apply the one-character fix and run
[reconcile](../plugins/verify-before-claim/skills/reconcile/scripts/reconcile.sh).
Reintroducing the defect fails the boundary and checkout checks but leaves
both neighbors green. A separate copy with edited criteria fails before grading.

Reconcile checks for fresh files. The lesson also checks exact output and
a new run ID: even the *correct* neighbor values from an earlier run are
rejected, as are altered values with the current run ID. Run
`python3 -m unittest -v ci.tests.test_diagnose` to test missing files too.
This detects drift and replay in a trusted exercise, not a hostile writer.
It isn't the full `test` gate, owner agreement or independent review. On real
work, agree before pinning and have someone else inspect the contract and
diff, rerun the checker and record their results and any gaps.

**Would the methods help? Unmeasured.** For a future authorized comparison,
freeze unseen bugs, clean cases, checks and failure rules first. Compare
unaided work, a short “fix and test” instruction and the two methods together.
Rotate order across repeated fresh sessions with the same model, tools,
permissions, inputs and budget. Blind reviewers to the arm. Count a success
only for a correct result, preserved neighbors, fresh evidence and a test
that catches the reverted defect (no unnecessary fix on clean cases). Report
successes/attempts, uncertainty, false fixes, time, rework and cost per arm;
separate skips and setup faults. Don't use this rehearsed shop as a holdout.

## Choose the next check

| Changed surface | Start with | Then inspect |
|---|---|---|
| User docs or generated site | `python3 ci/check_docs.py`, page builders `--check` | Rendered navigation and readable wide/narrow layouts |
| Workflows, selection or capture | `python3 -m unittest discover -s ci/tests -p 'test_*.py'` | [CI gates, cost and artifacts](../ci/README.md) |
| Source candidate packaging | `python3 -m unittest discover -s ci/tests -p 'test_release.py'` | [Candidate boundary](../release/README.md) |
| One plugin | Its cheap pack, then the whole cheap gate | Applicable behavior, controls and host evidence in the inventory |
| Skills, safety or evaluation semantics | Whole cheap gate and the relevant controls | Required demonstrations, deep/behavioral coverage and explicit paid authority |

These are starting points, not substitutions for required checks. The exhaustive
[coverage reference](../docs/testing.md) remains canonical. A missing applicable
check is a reported gap rather than permission to skip it silently.

Start with the free deterministic gate:

```sh
evals/cheap/run.sh
```

For an isolated registered package:

```sh
evals/cheap/run-one.sh <plugin-name>
```

Use the applicable behavioral, counterfeit, agentic, scale and native-host tiers
from the inventory. A skipped tier is not a passed experiment. Offline fixtures
and source assertions test mechanics; model trials and human judgments are
separate evidence. Report actual hosts, coverage, faults and limits. Do not
claim broad efficacy or universal host parity from a green structural check.

Model calls require cost authorization and any applicable disclosure consent.
Keep paid labels, provider boundaries and workflow gates intact. Do not substitute
an unpinned evaluator or suppress failed checks to obtain a green result.

For future side-by-side model work, start with the free
[explicit comparison planner](experiments/README.md). It changes no model default
and provides no live execution adapter or paid authority.
