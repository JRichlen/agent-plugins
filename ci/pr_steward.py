"""Review GitHub metadata and lockfile data. Never execute the candidate."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess

REPO = 'JRichlen/agent-plugins'
BOT = 'dependabot[bot]'
LOCK = 'ci/tools/package-lock.json'
POLICY = 'model-call eligibility (no API evaluation)'
GRADER = 'confirm grader model resolves'
REQUIRED = set(json.loads((Path(__file__).resolve().parent / 'required-checks.json').read_text())['required_checks']) | {POLICY}


def api(path, **fields):
    cmd = ['gh', 'api', 'graphql' if path == 'graphql' else f'repos/{REPO}/{path}']
    for k, v in fields.items():
        cmd += ['-f', f'{k}={v}']
    return json.loads(subprocess.check_output(cmd, timeout=30))


def lock_review(old, new):
    if set(old) != set(new) or any(old[k] != new[k] for k in old if k != 'packages'):
        return False
    a, b = old['packages'], new['packages']
    if a.keys() != b.keys():
        return False
    changes = [k for k in a if a[k] != b[k]]
    if not 1 <= len(changes) <= 10:
        return False
    for k in changes:
        x, y = a[k], b[k]
        if not k.startswith('node_modules/') or x.get('hasInstallScript') or x.get('link'):
            return False
        if any(x.get(f) != y.get(f) for f in x.keys() | y.keys() if f not in ('version', 'resolved', 'integrity')):
            return False
        if not all(re.fullmatch(r'\d+\.\d+\.\d+', z['version']) for z in (x, y)):
            return False
        before, after = [tuple(map(int, z['version'].split('.'))) for z in (x, y)]
        if before >= after or before[0] != after[0] or (before[0] == 0 and before[1] != after[1]):
            return False
        name = k.split('node_modules/')[-1]
        expected = f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{y['version']}.tgz"
        if y['resolved'] != expected or not re.fullmatch(r'sha512-[A-Za-z0-9+/]{86}==', y['integrity']):
            return False
    return True


def checks_ok(jobs):
    states = {j['name']: j['conclusion'] for j in jobs}
    return (len(states) == len(jobs) and REQUIRED <= states.keys()
            and all(states[k] == ('skipped' if k == GRADER else 'success') for k in REQUIRED)
            and all(v in ('success', 'skipped') for v in states.values()))


def evaluate(n, main):
    p = api(f'pulls/{n}')
    sha = p['head']['sha']
    if (p['state'] != 'open' or p['draft'] or p['user']['login'] != BOT or p['head']['repo']['full_name'] != REPO
            or not p['head']['ref'].startswith('dependabot/npm_and_yarn/') or p['base']['ref'] != 'main'
            or p['base']['sha'] != main or p['mergeable_state'] != 'clean' or p['mergeable'] is not True
            or p['changed_files'] != 1 or p['commits'] != 1 or p['requested_reviewers'] or p['requested_teams']
            or any(t['name'].lower() not in ('dependencies', 'javascript', 'security') for t in p['labels'])):
        return 'Hold: scope, review, label or branch state', None
    files = api(f'pulls/{n}/files')
    if len(files) != 1 or files[0]['filename'] != LOCK or files[0]['status'] != 'modified':
        return 'Manual: not lock-only', None
    commit = api('commits/' + sha)
    if (commit['author']['login'] != BOT or not commit['commit']['verification']['verified']
            or [q['sha'] for q in commit['parents']] != [main]):
        return 'Hold: provenance or stale base', None
    query = '''query { repository(owner:"JRichlen",name:"agent-plugins") { pullRequest(number:%d) {
      headRefOid reviewDecision reviewThreads(first:100){totalCount nodes{isResolved}}
      statusCheckRollup: commits(last:1){nodes{commit{statusCheckRollup{state}}}}
    } } }''' % n
    review = api('graphql', query=query)['data']['repository']['pullRequest']
    threads = review['reviewThreads']
    if (review['headRefOid'] != sha or review['reviewDecision'] not in (None, 'APPROVED')
            or threads['totalCount'] != len(threads['nodes']) or any(not t['isResolved'] for t in threads['nodes'])
            or review['statusCheckRollup']['nodes'][0]['commit']['statusCheckRollup']['state'] != 'SUCCESS'):
        return 'Hold: reviews or status checks', None
    reviews = api(f'pulls/{n}/reviews?per_page=100')
    if len(reviews) == 100 or any(r['state'] == 'CHANGES_REQUESTED' for r in reviews):
        return 'Hold: review history', None
    runs = api(f'actions/workflows/evals.yml/runs?event=pull_request&head_sha={sha}&per_page=1')['workflow_runs']
    if not runs or runs[0]['conclusion'] != 'success' or runs[0]['head_sha'] != sha:
        return 'Hold: exact-head evals', None
    result = api(f"actions/runs/{runs[0]['id']}/jobs?per_page=100")
    if result['total_count'] != len(result['jobs']) or not checks_ok(result['jobs']):
        return 'Hold: incomplete or failed gates', None
    def lock(ref):
        import base64
        obj = api(f'contents/{LOCK}?ref={ref}')
        return json.loads(base64.b64decode(obj['content']))
    if not lock_review(lock(main), lock(sha)):
        return 'Manual: dependency graph or compatibility change', None
    return 'Eligible: verified lock-only update', (sha, commit['commit']['tree']['sha'])


def run(apply):
    main = api('commits/main')['sha']
    if apply and (os.environ.get('GITHUB_REPOSITORY') != REPO or os.environ.get('GITHUB_REF') != 'refs/heads/main'
                  or os.environ.get('GITHUB_SHA') != main or os.environ.get('GITHUB_EVENT_NAME') not in ('schedule','workflow_dispatch')):
        raise SystemExit('Requires current main workflow')
    now = dt.datetime.now(dt.timezone.utc)
    lines = ['### PR steward', 'Base: ' + main]
    selected = None
    for page in range(1, 11):
        batch = api(f'pulls?state=open&sort=created&direction=asc&per_page=100&page={page}')
        for p in batch:
            n = p['number']
            days = (now - dt.datetime.fromisoformat(p['updated_at'].replace('Z', '+00:00'))).days
            action = 'Draft' if p['draft'] else 'Manual review: check docs and examples'
            if p['user']['login'] == BOT:
                action, candidate = evaluate(n, main)
                if candidate and not selected:
                    selected = (n, *candidate)
            stale = ' · reconsider scope' if days >= 30 else ' · request update' if days >= 14 else ''
            lines.append(f'- [#{n}](https://github.com/{REPO}/pull/{n}): {action} · {days}d{stale}')
        if len(batch) < 100:
            break
    else:
        raise SystemExit('Incomplete inventory')
    print('\n'.join(lines))
    if apply:
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as report:
            print('\n'.join(lines), file=report)
        if selected:
            n, sha, tree = selected
            if evaluate(n, main)[1] != (sha, tree) or api('commits/main')['sha'] != main:
                raise SystemExit('Review changed')
            result = json.loads(subprocess.check_output(['gh','api','--method','PUT',f'repos/{REPO}/pulls/{n}/merge','-f','sha='+sha,'-f','merge_method=squash'], timeout=30))
            if not result['merged'] or api('commits/'+result['sha'])['commit']['tree']['sha'] != tree:
                raise SystemExit('Check merge outcome and tested tree')
            print('Merged', n, result['sha'])


def test():
    def sample(v):
        return {'packages': {'node_modules/a': {'version':v, 'resolved':f'https://registry.npmjs.org/a/-/a-{v}.tgz','integrity':'sha512-'+'A'*86+'=='}}}
    assert lock_review(sample('1.0.0'),sample('1.0.1'))
    assert not lock_review(sample('1.0.0'),sample('2.0.0'))
    assert not lock_review(sample('0.1.0'),sample('0.2.0'))
    for key, value in [('hasInstallScript',True),('resolved','https://example.org/a'),('integrity',''),('dependencies',{'b':'*'})]:
        bad = sample('1.0.1')
        bad['packages']['node_modules/a'][key] = value
        assert not lock_review(sample('1.0.0'),bad)
    jobs = [{'name':k,'conclusion':'skipped' if k == GRADER else 'success'} for k in REQUIRED]
    assert checks_ok(jobs) and not checks_ok(jobs[:-1])
    assert not checks_ok(jobs + [{'name':'other','conclusion':'cancelled'}])
    print('Steward controls passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--test', action='store_true')
    args = parser.parse_args()
    test() if args.test else run(args.apply)
