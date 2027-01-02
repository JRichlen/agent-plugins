# Run and interpret evaluations

[docs/testing.md](../docs/testing.md) owns the current tier inventory, commands,
triggers, cost, required checks and evidence limits. Update it in the same PR
whenever a tier, workflow job or plugin pack changes; the cheap gate verifies
its inventory against source.

## Evaluate offline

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
