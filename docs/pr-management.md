# Pull request management

The [PR steward](../.github/workflows/pr-steward.yml) runs on main at 04:27 and 16:27 UTC. Open Actions → PR steward → Summary to see the queue. A maintainer can run it manually on main. For a read-only preview, authenticate `gh` and run `python3 -I ci/pr_steward.py` from trusted main. Run `python3 -I ci/pr_steward.py --test` for offline controls.

## Dependency updates

- Prioritize critical and high security advisories. Review the affected installed paths, not just the package name. Check all nested versions and retained pins after a clean install. Never dismiss an alert to clear the queue.
- The steward processes at most one eligible signed Dependabot lockfile PR per run. It inspects GitHub metadata and data files, never executes a PR or uses a personal token. It requires an up-to-date main parent, clean merge state, green exact-head CI and no unresolved review. The first eligible PR by creation date wins. A `hold` label blocks automatic merge. Disable the workflow to stop all automatic merges.
- Only stable, same-major upgrades to existing npm packages in `ci/tools/package-lock.json` qualify. Pre-1.0 minor jumps, lifecycle changes, new packages, graph changes, overrides, major versions and workflow changes require a maintainer. Do not silently discard a blocked update: ask Dependabot to rebase if stale, or prepare a reviewed `no-paid/` replacement. Link every superseded PR and close it only after the fixed versions land and are verified.
- For a red build, inspect the first failing job and compare main. Fix the cause, not the assertion. Never rerun paid jobs without authorization. The grader probe may be skipped only under the repository cost policy; no skipped model evaluation proves effectiveness. Inspect the merge tree and main checks before declaring release readiness. If a regression lands, pause automation, open a reviewed revert and link the failing run.

## Human review and documentation

- No automatic merge of human PRs. A maintainer checks the exact head, independent review, unresolved conversations, required jobs and current base. Never use admin override. Re-review changes since the last verdict. Keep drafts out of the merge queue.
- For behavior changes, include a before/after example, a reproducible check, risks, cost and rollback. Update user docs or explain why none are needed. For docs-only changes verify links and commands, distinguish local from hosted results and preserve normal checks. When workflows change update the inventory in [testing](testing.md).
- After 14 days without activity the summary prompts a maintainer to ask what is blocked. After 30 days, decide whether to rebase, split or close with a reason, a successor link and reopening instructions. Never close solely on age, especially security fixes and work awaiting a maintainer. Review security exceptions daily and the remaining queue weekly. The summary is advisory; it does not write stale comments or close human work.
