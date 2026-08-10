# TUI Graph Navigator — tasks

Name: tui-navigator-tasks.md
One line: Build checklist for know viz tui, ordered so each step is verifiable.
Responsibilities:
- Sequence the build into steps that can each be checked before the next
- Keep the gate visible: nothing below the gate line starts before the lead confirms

## Gate

- [x] Research complete
- [x] Plan written to `.ai/plan/tui-navigator/tui-navigator-plan.md`
- [x] Verifier plan committed to `.ai/verifier/ob_19fed2b5c8c880a3a/plan.md`
- [x] Blast radius declared: repo
- [ ] **Lead confirms the plan. Nothing below this line starts before that.**
- [x] Lead answered the `theme.py` workflow-colour item: **`add`** (2026-08-10)

## Dependency and shared code

- [ ] Add `textual>=0.80` to `know/requirements.txt`
- [ ] Install into the worktree venv, confirm `import textual` on `venv/bin/python3.14`
- [ ] `base.py` — carry `record` on entity nodes (73-80) and reference nodes (91-96)
- [ ] Confirm `viz tree`, `viz mermaid`, `viz dot` output is unchanged after that edit
- [ ] `theme.py` — add the `workflow` entry to ENTITY_COLORS and DOT_SHAPES (approved)
- [ ] Re-run `viz tree`/`viz dot` on a graph that has a workflow, confirm the colour
      and hexagon land and that nothing else in the output moved

## Model layer

- [ ] `know/src/tui/model.py` — `NavigatorSource(BaseVisualizer)` returning data
- [ ] `GraphIndex`: nodes, uses, used_by, built once from GraphManager
- [ ] Ordered neighbours read from `build_nx_graph()` edge attr `order`
- [ ] Fuzzy subsequence scorer over node ids and names

## Widgets and app

- [ ] `know/src/tui/widgets.py` — NodeList, DetailPane, NeighbourPane
- [ ] DetailPane renders arbitrary reference fields, not description-only
- [ ] JumpOverlay, TypeFilterOverlay, HelpOverlay
- [ ] `know/src/tui/navigator.tcss` — layout, borders, focus. No colour values.
- [ ] `know/src/tui/app.py` — NavigatorApp, back stack, focus cycling, bindings
- [ ] Narrow-terminal degradation: below 80 columns the right column hides

## CLI registration

- [ ] `viz tui` command in `know.py`, modelled on `viz_fzf` at 7392-7431
- [ ] `check_available()` guard with a `pip install textual` message
- [ ] TTY guard, same shape and wording style as `viz fzf`
- [ ] Bump the revision counter at the bottom of `know.py` from 5 to 6

## Tests

- [ ] `know/tests/test_tui.py` (the suite CI runs) fixture graph with an ordered
      workflow and a multi-field data-model reference
- [ ] GraphIndex: counts, one-hop direction, ordered sequence, `record` completeness
- [ ] Fuzzy scorer ranking
- [ ] Textual pilot at 80x24: j, Enter, Backspace change the current node id
- [ ] Textual pilot: DETAIL contains the full data-model description
- [ ] CLI guard: no TTY exits 1 with the guard message
- [ ] Full suite green — no regression in existing tests

## Manual verification and close

- [ ] tmux capture at 80x24 and 120x40
- [ ] `NO_COLOR=1` run
- [ ] `LANG=C` run
- [ ] Piped run hits the TTY guard, emits no escape codes
- [ ] `know check validate` clean
- [ ] `REVIEW.md` written, every check run in the turn its PASS is written
- [ ] Commit on `task/19fed2b5c8c880a3a`. No push, no PR, no merge.
- [ ] `/spec-verifier-check`, then report the stage the verdict file carries
