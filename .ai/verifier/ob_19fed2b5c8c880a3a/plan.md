---
task_id: ob_19fed2b5c8c880a3a
spec: .ai/plan/tui-navigator/tui-navigator-plan.md
claim: >
  After this work, `know viz tui` exists as a read-only Textual navigator that lists
  spec-graph nodes under the same type/level filter the rest of `viz` uses, drills
  through uses and used-by with a back stack, and renders a data-model reference's
  full payload in a detail pane — none of which is reachable from the CLI today.
blast_radius: repo
worker_family: anthropic-claude
reviewer_family: anthropic-claude (single family reachable — see notes)
verdict_rule: conjunctive-v1
workflow: .ai/verifier/ob_19fed2b5c8c880a3a/verify.workflow.js
workflow_name: verify-ob-19fed2b5c8c880a3a
---

## standing

- build:   `./know/know --version`
- tests:   `cd know && "$(ls venv/bin/python3.[0-9]* | tail -1)" -m pytest tests/ -q`
- bugfix:  `cd know && "$(ls venv/bin/python3.[0-9]* | tail -1)" tests/run_bug_fix_tests.py`
- graph-no-worse:
           `know check validate`'s count of `Invalid dependency` lines must be <= 23.
           Not a pass/fail on the command — see notes.
- policy:  changed paths vs `c1fa64b` must all match
           `know/src/tui/` | `know/src/visualizers/base.py` | `know/src/visualizers/theme.py` |
           `know/know.py` | `know/requirements.txt` | `know/tests/test_tui.py` |
           `.ai/` | `REVIEW.md`
- root:    worktree toplevel is the task worktree AND branch is `task/19fed2b5c8c880a3a`

Baseline of the standing set on the pre-work tree, measured by workflow run
`wf_9090410e-696` (not by hand — see the correction note below):

    build           exit 0   "know, version 0.3.0"
    tests           exit 0   88 passed
    bugfix          exit 0   7 passed, 0 failed
    graph-no-worse  exit 0   23 Invalid dependency lines, at the pinned baseline
    policy          exit 0   policy-ok
    root            exit 0   root-ok

## bespoke

- id: b1
  proves: the command exists and is registered under the `viz` group
  command: `./know/know viz tui --help`
  fails_before: true          # measured, exit 2 — "No such command 'tui'"
  kind: script

- id: b2
  proves: the navigator's model, keymap navigation, data-model detail pane and
          TTY guard behave as specified — the behavioural half of the claim
  command: `cd know && "$(ls venv/bin/python3.[0-9]* | tail -1)" -m pytest tests/test_tui.py -q`
  fails_before: true          # measured, exit 4 — file does not exist
  kind: test

Two, not one, because the claim has a surface half (a command exists in the right
place with the right flags) and a behavioural half (it navigates and renders). A
single check covering both would not distinguish a registered command that does
nothing from an unregistered one.

## adversarial

- input: spec + diff only
- rubric: >
    Try to refute that the diff delivers the claim. Look specifically for:
    (1) a `viz tui` command that registers but does not reuse `_resolve_viz_types`,
        so `--from`/`--to`/`--type` behave differently from the other viz subcommands;
    (2) a detail pane that truncates or summarises a data-model reference's payload
        rather than rendering it in full, or that reads only `description` and drops
        the other reference fields this graph actually carries (commits, files,
        modules, classes, packages, status, file_path);
    (3) any write path to the graph — the feature is read-only, so any call that can
        mutate, save, or shell out to a mutating `know` command is blocking;
    (4) tests that assert on internals rather than running the app, i.e. a
        `tests/test_tui.py` with no Textual pilot run, which would let b2 pass without
        the navigator working;
    (5) a change to `BaseVisualizer.extract()` that alters what existing visualizers
        emit — the spec permits only an additive `record` key, and explicitly forbids
        adding `depends_on_ordered` to edge collection;
    (6) colour applied as hex background rather than via
        `theme.get_color(type)["rich_style"]`, which would break the spec's
        requirement that a node look the same here as in `viz tree`.
- severity_scale: minor | major | blocking

## notes

**Absent standing checks.** This repo has no enforced typecheck and no enforced
formatter. `mypy` and `black` are in `know/requirements.txt` but neither has a config
file, and `black --check know/src/` fails on the pre-work tree (34 files would
reformat). Adding either as a standing check would fail on unrelated code and produce
a permanent red, so both are recorded as absent rather than invented. `bugfix` is included instead —
it is what CI actually runs alongside pytest (`.github/workflows/test.yml`).

**`know check validate` is not a standing check, and the correction is on the record.**
The first version of this plan listed it as `graph` and claimed a measured `exit 0`.
That claim was wrong. It was measured as `./know/know check validate | tail -4; echo $?`,
which reports the exit code of `tail`, not of `know`. Run directly, the command exits
**1** on the pre-work tree with 23 pre-existing `Invalid dependency` lines — nothing to
do with this task. The pre-dispatch run (`wf_9090410e-696`) halted on it, which is the
verifier doing precisely what it exists for, one stage before the build.

It is replaced by `graph-no-worse`, which pins the count at the measured baseline of 23
and fails only if this task raises it. That holds the work to "did not make the graph
worse" instead of to a bar the repository does not currently clear. If the lead would
rather the 23 be fixed, that is a separate obligation — it is not this task's to carry,
and folding it in would make a red gate permanent.

Generalisable rule, since it nearly shipped a false green: **never read `$?` after a
pipeline.** `cmd | tail` reports `tail`'s status. Redirect to a file and test the exit
code, or set `pipefail`.

**Test location.** The brief says "Tests go in `tests/`". There are two: `tests/` at
the repo root holds fuzz and property suites that CI does not run, and `know/tests/`
holds the suite CI does run (`cd know && python -m pytest tests/`). The verifier
targets `know/tests/test_tui.py`, because a test CI never executes is not a check.

**Reviewer family.** Only one model family is reachable from this session, so the
adversarial reviewer runs a different tier of the same family rather than a different
family. This is a weaker control than the design calls for — it does not address
shared blind spots from shared training data — and is recorded here rather than
papered over.

**Python interpreter.** Commands resolve the venv interpreter dynamically with
`ls venv/bin/python3.[0-9]* | tail -1`, mirroring `_find_venv_python` in `know/know`.
`know/venv/bin/python3` is a broken symlink on this machine resolving to system
Python 3.9.6; a hardcoded `python3` would silently grade the wrong interpreter.

**Not a finding.** Pre-existing `know check validate` warnings about orphaned
`implementation:` and `acceptance-criterion:` references exist on the pre-work tree
and are outside this task. The revision-counter bump in `know.py` and the new
`textual` line in `requirements.txt` are required by the spec, not scope creep.

**baseline_run_id**: `wf_c47a35d2-d68` — the pre-dispatch run against the pre-work
tree. Its result is the `fails_before` evidence and the proof the script parses and
its agents reach the real worktree:

    standing   6/6 run, 0 failed
    bespoke    2/2 run, 2 failed  — b1 exit 2 ("No such command 'tui'"),
                                    b2 exit 4 ("file or directory not found")
    adversarial ran, returned 3 blocking findings correctly refuting the claim
                against an empty diff

The adversarial reviewer independently confirmed HEAD == c1fa64b and that
`know/src/tui/` does not exist, which is the evidence that it reads the graded tree
rather than a sibling checkout. `spec-verifier-check` compares against this run.

Superseded run `wf_9090410e-696` halted at standing on the `graph` check described
above; it is retained here as the record of the correction, not as a baseline.
