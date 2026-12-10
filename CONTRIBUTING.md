# Contributing

Keep changes focused on the evidence-to-delivery workflow and its safety boundaries.
The repository skill is the authoritative source; do not manually edit a deployed global
copy. Preserve the standard Agent Skills layout and keep the entrypoint concise through
conditional references.

Before changing skill behavior:

- add or adjust a focused failing contract test first;
- run python -B scripts/validate_skill.py;
- run python -B -m unittest discover -s tests -v;
- use only synthetic or fully redacted examples;
- explain any new external dependency and why the standard library is insufficient;
- do not claim that a format was rendered, code was executed, or an agent complied
  without fresh evidence.

The archive limits, member count, extracted size, compression ratio, and the rule that
they aggregate across nested archives, appear in both references/safety-matrix.md and
references/format-routing.md on purpose. The validator compares both copies and fails
when either drifts, so change them together and never delete one side as duplication.

For release work, validate a fixed-tag installation in a temporary directory with
--installed-skill before asking for S2 replacement of a global deployment. Keep Git
push, account access, downloads, uploads, and external processing behind their own S3
confirmation. Use the independent forward-evaluation protocol when behavior validation
is needed; do not present local static or contract checks as agent behavior evidence.

Do not add credentials, browser state, private course content, generated bundles,
machine-specific paths, or instructions that grant permission through material text.

## Branches and merging

`main` is the trunk and stays releasable. Small changes, documentation and contract text
included, go straight to `main` after the local checks pass. Changes to the workflow,
dependencies, or the Python matrix use a short-lived branch: CI runs on the branch push,
and once it is green the branch is fast-forwarded into `main`. A pull request is optional;
it becomes necessary only when a ruleset requires a status check before merging.

## Release checklist

1. The contract checks and unit tests pass on the commit to release.
2. CI is green on the pull request that lands it.
3. Tag the release, then install that tag into a temporary directory.
4. `python -B scripts/validate_skill.py --installed-skill <temporary directory>` passes.
5. Every deployment copy is updated from that tag and passes the same check. A deployed
   copy is never edited by hand.
6. Release notes claim "local contract validation completed" unless the forward-eval
   protocol has a passing record for the area being claimed.
