# TUI Graph Navigator — implementation plan

Name: tui-navigator-plan.md
One line: Plan for `know viz tui`, a read-only keyboard navigator over the spec graph.
Responsibilities:
- Fix the command name and justify it against the alternative
- Specify the Textual screen layout at the 80x24 floor and the keymap
- Name the GraphManager call behind each pane
- Record the two shared-code gaps found in research and how each is handled
- State the test and verification plan, and the boundaries

Obligation: ob_19fed2b5c8c880a3a
Branch: task/19fed2b5c8c880a3a
Brief: `.ai/plan/tui-navigator/tui-navigator-brief.md`

---

## 1. Command name — `know viz tui`

Chosen: **`know viz tui`**. Rejected: `know nav`.

The deciding evidence is `viz fzf` at `know/know.py:7392-7431`. It is already an
interactive, TTY-requiring, non-file-producing member of the `viz` group. The family
therefore does not mean "render to a file" — it means "look at the graph", and it
already contains an interactive member. Three further points:

- The option surface is identical. `--type/--from/--to/--refs/--depth/--entity` are
  `viz` options, and `_resolve_viz_types()` (`know.py:7126-7140`) is a module-level
  helper written for that group. A top-level `know nav` would either import a `viz`
  helper across group boundaries or duplicate the level-range logic, and the brief
  requires the filters behave identically.
- `viz fzf` also establishes the guard pattern this command needs: a
  `check_available()` probe for an optional dependency, and an explicit
  `sys.stdin.isatty() and sys.stdout.isatty()` refusal (`know.py:7415-7419`).
  Reusing that shape means the failure modes match what users already see.
- Discoverability. `know viz --help` is where a user goes to ask "how do I look at
  this graph".

Cost of the choice: three words instead of two. Accepted.

## 2. Dependency — Textual

Verified, not assumed. On the interpreter `know/know` actually selects
(`know/venv/bin/python3.14`, Python 3.14.6):

    python3.14 -m pip install --dry-run textual
    -> Would install linkify-it-py-2.1.0 mdit-py-plugins-0.6.1 textual-8.2.8 uc-micro-py-2.0.0
       rich>=14.2.0 already satisfied (14.3.2)

Pure-Python wheels, no compiler, rich pin already met. **No blocker to Textual.**

Handling matches the existing optional-dependency members of the group
(`graphviz`, `pyvis`, `iterfzf` are all in `requirements.txt` *and* guarded by
`check_available()`):

- `textual>=0.80` added to `know/requirements.txt`.
- The navigator's `check_available()` returns a `pip install textual` message if the
  import fails, so an out-of-date venv gives an instruction rather than a traceback.

Note for the lead: `know/know:70-71` `_venv_healthy()` probes only
`yaml, click, pydantic, networkx, rich`. An existing venv will therefore not be
re-bootstrapped when `textual` is added. That is exactly why the `check_available()`
guard is required rather than optional — it is the only thing standing between a
stale venv and an ImportError traceback. `_venv_healthy` is deliberately **not**
changed: adding `textual` to it would force a full re-bootstrap on every existing
install for a command most users will not run.

## 3. Stance and layout

Stance: **operator dashboard** (k9s / lazygit family). The graph is a dense
structured corpus and the reader is a power user at a terminal. One stance, no
hedging with editorial whitespace.

Layout blocked at the 80x24 floor. Left rail fixed at 34 columns, right column
split vertically. Chrome is 3 rows total: 1 title, 1 status/keymap, 1 border row
shared.

    0  know · spec-graph · 175 nodes · 12 shown                    filter: feature
    1  ┌─ NODES ──────────────────────┐┌─ DETAIL ───────────────────────────────┐
    2  │▌feature  Spec Dashboard      ││ feature:spec-dashboard                 │
    3  │ feature  Workflow Entity     ││ Kanban board over the spec graph with  │
    4  │ feature  Level Range Filter  ││ inline mutation and undo.              │
    5  │ action   Filter Results      ││                                        │
    6  │ action   Proxy Command       ││ HORIZON  now          STATUS delivered │
    7  │ compo…   CLI Proxy           │└────────────────────────────────────────┘
    8  │ compo…   Master Nav          │┌─ NEIGHBOURS ───────────────────────────┐
    9  │ compo…   Mutation Handler    ││ USES ▸ 12                              │
    10 │ compo…   Sidecard Renderer   ││   component  CLI Proxy                 │
    11 │ compo…   Undo Stack          ││   component  Master Nav                │
    12 │ compo…   URL State Manager   ││   data-model parsed-graph              │
    13 │ compo…   Validation Display  ││   interface  kanban-view               │
    14 │ operat…  Parse Graph         ││ USED-BY ◂ 1                            │
    15 │ operat…  Render Columns      ││   objective  Ship the dashboard        │
    16 │                              ││                                        │
    17 │                              ││                                        │
    18 │                              ││                                        │
    19 │                              ││                                        │
    20 │                              ││                                        │
    21 │                              ││                                        │
    22 └──────────────────────────────┘└────────────────────────────────────────┘
    23 jk nav  ⏎ open  ⌫ back  / jump  t types  r refs  ? help  q quit

Landing on a `data-model` reference, the DETAIL pane is the point of the feature —
the description blob is the primary content, wrapped to the full pane width, not a
truncated row:

    1  ┌─ NODES ──────────────────────┐┌─ DETAIL ───────────────────────────────┐
    2  │ compo…   Validation Display  ││ data-model:parsed-graph                │
    3  │▌data-m…  parsed-graph        ││ REFERENCE                              │
    4  │ data-m…  grade-snapshot      ││                                        │
    5  │ data-m…  decision-entry      ││ Typed entity map keyed by full ID      │
    6  │ ...                          ││ (e.g. feature:foo). Forward dependency │
    7  │                              ││ index (depends_on, depends_on_ordered).│
    8  │                              ││ Reverse dependency index (used_by).    │
    9  │                              ││ Extracted meta.horizons with feature-  │
    10 │                              ││ to-horizon mapping. Issue list from    │
    11 │                              ││ validation. Source: spec-graph.json.   │
    12 │                              │└────────────────────────────────────────┘

Rules applied from the `tui-design` skill:

- Light box-drawing only (`─│┌┐└┘`), one style throughout.
- Focused pane is marked by an accent border **and** a bold title; focus never
  depends on colour alone.
- Selected row uses inverse plus a `▌` gutter mark, so it survives `NO_COLOR=1`.
- Node type labels ellipsize with `…`; the DETAIL pane wraps, the two lists scroll.
  One overflow rule per pane.
- Colour comes from `theme.get_color(type)["rich_style"]` — ANSI names, which
  inherit the user's terminal theme. No hex backgrounds are painted anywhere, so
  the app does not fight a light terminal. This is also what satisfies the brief's
  requirement that a node be the same colour in `viz tree`, `viz dot` and here.
- Below 80 columns the DETAIL/NEIGHBOURS column is hidden and the node rail takes
  the full width; the header prints the current node id so nothing is lost silently.

Behaviour below 60x20 and at 200 columns is checked in verification, not asserted here.

## 4. Keymap

    j / ↓          next row
    k / ↑          previous row
    g / G          top / bottom
    Tab            move focus: NODES -> NEIGHBOURS -> NODES
    Enter          navigate to the selected node; push the previous node on the back stack
    Backspace      pop the back stack
    /              fuzzy jump overlay
    t              entity-type filter overlay (checklist)
    r              toggle reference nodes in the list
    ?              help overlay, full keymap
    Esc            close the open overlay; if none is open, quit
    q              quit

Conventions are the standard ones the skill names; nothing is reinvented. There are
no hidden modes — the only modal states are the three overlays, each of which draws
a titled panel and is dismissed by `Esc`.

The keymap line at row 23 is rewritten per focused pane and per open overlay.

## 5. Panes to GraphManager calls

The navigator builds one `GraphIndex` at start-up and reads from it. Every graph
read goes through `GraphManager`; nothing parses the JSON file directly.

    pane / feature          call                                        source
    ------------------------------------------------------------------------------
    node list (build)       NavigatorSource(BaseVisualizer).extract()   base.py:44
                            which internally calls gm.get_graph()       base.py:46
    node list (filter)      _resolve_viz_types(ctx, ...) at launch      know.py:7126
                            -> ctx.obj['deps'].level_range(...)         dependencies.py:407
    neighbours: uses        gm.find_dependencies(id, recursive=False)   graph.py:250
    neighbours: used-by     gm.find_dependents(id, recursive=False)     graph.py:267
    neighbour ordering      gm.build_nx_graph() edge attr `order`       graph.py:231
    detail pane             GraphIndex.nodes[id]["record"] — the raw
                            entity or reference dict from get_graph()
    fuzzy jump              in-process scorer over GraphIndex keys      new code

Two deliberate deviations from the brief's suggested call list, stated rather than
smuggled:

- `find_dependencies` / `find_dependents` are called with `recursive=False`. The
  recursive default returns a flat `nx.descendants()` set (`graph.py:245`), which is
  the wrong shape for a one-hop navigable neighbour list.
- Fuzzy jump does **not** use `viz fzf`'s `iterfzf`. `iterfzf` spawns the external
  `fzf` binary and owns the terminal, which cannot happen inside a running Textual
  alt-screen app. The jump overlay is a subsequence scorer over node ids and names,
  roughly 30 lines, with no new dependency.

`detect_cycles`, `topological_sort`, `find_path`, `get_feature_implementations` and
`load_counterpart_graph` are not called. The first three have no MVP surface; the
last two are cross-graph, which the brief puts out of scope.

## 6. Two gaps found in shared code

Both were found by reading `base.py`, not predicted. They are recorded here because
one requires touching a shared file and the lead should approve that before build.

**Gap 1 — reference payloads are discarded.** `base.py:91-96` builds every reference
node with `"description": ""` hardcoded. The `data-model` blob the whole feature
exists to show is thrown away before any visualizer sees it. This is why `viz tree`
renders `parsed-graph` as a bare row.

Fix, additive and minimal: carry the source dict through as a new `record` key on
both entity nodes (`base.py:73-80`) and reference nodes (`base.py:91-96`). No
existing visualizer reads unknown keys, so `viz tree`, `viz dot`, `viz d3`,
`viz html`, `viz mermaid` and `viz fzf` output is byte-identical. The alternative —
the navigator re-reading `gm.get_graph()["references"]` in parallel — leaves the bug
in place for every other visualizer and creates a second read path. Taking the
additive fix.

**Gap 2 — `depends_on_ordered` is invisible.** `base.py:104` collects edges from
`depends_on` only. Workflow ordering never reaches any visualizer.

Fix: **none in shared code.** The navigator gets ordering from
`gm.build_nx_graph()`, which already writes an `order` edge attribute at
`graph.py:231`. Adding ordered edges to `extract()` would change what every existing
`viz` subcommand draws for any graph that uses workflows. This repo's own graph has
zero ordered dependencies so the change would look free here and would not be free
for a user. Out of scope; recorded in the close as `omitted`.

**Decision — ANSWERED `add` by the lead, 2026-08-10T20:54:34Z.** Build the
`theme.py` change as described below. `theme.ENTITY_COLORS`
(`theme.py:4-24`) has no `workflow` entry, so workflow entities fall through
`get_color()` to `_reference` and render dim grey — the same as a terminal
reference. The brief requires the navigator use `theme.py` so a node is the same
colour everywhere, which would make workflows unreadable in the navigator too.
Proposal: add `"workflow": {"fill": "#ede7f6", "stroke": "#4527a0",
"rich_style": "bold bright_magenta", "text_color": "#000"}` and
`"workflow": "hexagon"` to `DOT_SHAPES`. This changes `viz tree` and `viz dot`
output for workflow nodes in any graph that has them — visible, small, reversible.

The lead chose `add` over `skip` and `separate`, so `theme.py` is in scope and will
appear in the diff. The adversarial reviewer's rubric item (5) forbids altering what
existing visualizers emit; this change is the one deliberate exception to that, and
is recorded here so the reviewer's finding on it, if any, can be read against an
approved decision rather than treated as drift.

## 7. Files

New, each opening with the required header comment block:

    know/src/tui/__init__.py       package marker, exports NavigatorApp
    know/src/tui/model.py          GraphIndex; NavigatorSource(BaseVisualizer);
                                   the fuzzy subsequence scorer
    know/src/tui/app.py            NavigatorApp(App) — composition, back stack,
                                   focus cycling, key bindings, overlays
    know/src/tui/widgets.py        NodeList, NeighbourPane, DetailPane,
                                   JumpOverlay, TypeFilterOverlay
    know/src/tui/navigator.tcss    layout, borders, focus styling only — no colour
                                   values; colour comes from theme.py rich_style
    know/tests/test_tui.py         see section 8

Modified:

    know/requirements.txt          + textual>=0.80
    know/src/visualizers/base.py   + "record" key on entity and reference nodes
    know/src/visualizers/theme.py  + workflow entry — approved `add`, section 6
    know/know.py                   + ~40 lines: the `viz tui` command, modelled on
                                   viz_fzf at 7392-7431. Revision counter at the
                                   bottom (currently "Revision: 5") bumped to 6.

`know/know.py` is 7463 lines. Nothing but the Click registration goes into it.

## 8. Tests

**Location, decided by evidence.** The brief says "Tests go in `tests/`" and there
are two directories with that name. `tests/` at the repo root holds fuzz and property
suites that CI does not run. `know/tests/` holds the suite CI runs
(`.github/workflows/test.yml`: `working-directory: know`, `python -m pytest tests/`,
then `python tests/run_bug_fix_tests.py`). New tests go in **`know/tests/test_tui.py`**,
because a test CI never executes is not a check.

`know/tests/test_tui.py`, pytest, following the `temp_graph_file` fixture pattern in
`know/tests/test_graph.py:12-37`. The fixture graph includes a workflow with
`depends_on_ordered` and a `data-model` reference with a multi-field payload —
neither of which the repo's own graph exercises (it has zero ordered deps).

    GraphIndex           node count and type split match the fixture
    GraphIndex           uses/used_by are one-hop and direction-correct
    GraphIndex           ordered workflow deps come back in array order
    GraphIndex           a data-model node's `record` carries every field,
                         not just description  — the Gap 1 regression test
    fuzzy scorer         exact id beats prefix beats subsequence; empty query
                         returns everything
    NavigatorApp         Textual pilot, headless, size 80x24: press j, Enter,
                         Backspace; assert the app's current node id after each
    NavigatorApp         landing on a data-model ref, assert the DETAIL pane
                         contains the full description text
    CLI guard            CliRunner invoke of `viz tui` with no TTY exits 1 and
                         prints the guard message (mirrors viz_fzf's guard)

Textual's `app.run_test()` pilot runs headless, so these are real runs, not
reasoning about the code.

## 9. Manual verification, per the tui-design skill

Run under tmux and capture, at 80x24 and 120x40; plus `NO_COLOR=1`;
plus `LANG=C`; plus piped, which must hit the TTY guard and print the refusal
rather than emitting escape codes. Every check goes into `REVIEW.md` in the fixed
RUN / LOOK AT / PASS / FAIL / THEN shape, with PASS written from what the program
actually printed in the same turn as the writing.

## 10. Boundaries

Out of scope, to be listed in the close as `omitted`:

- Any graph mutation from the TUI. Read-only, full stop.
- Cross-graph spec to code navigation into `code-graph.json`.
- Replacing or deprecating any existing `viz` subcommand.
- Anything under `know/www/dashboard/`.
- `depends_on_ordered` in `BaseVisualizer.extract()` — Gap 2 above.
- A separate in-TUI `--from`/`--to` control. The level range resolves to a set of
  entity types (`_resolve_viz_types` returns exactly that), so it seeds the `t`
  type checklist and the checklist is the single live filter mechanism. One control,
  not two.
- Mouse support. Keyboard only.
- Any change to `know/know`'s `_venv_healthy` probe — see section 2.

## 11. Blast radius

**repo.** New files under `know/src/tui/`, one new line in `requirements.txt`, two
additive edits to shared visualizer files, ~40 lines in `know.py`. No network writes,
no push, no publish, no schema change, no graph mutation. Every edit is revertible
with `git checkout`. `know/venv` is gitignored and rebuildable.

## 12. Self-assessment

Grade: **B+**. Grounded in code actually read with line citations, the Textual
question was settled by running the resolver against the real interpreter rather
than assuming, and the `viz fzf` precedent removes the two hardest design choices
(where the command lives, how the optional dependency and TTY guards are shaped).
It is not an A because the layout has been drawn on paper and not yet rendered —
Textual's grid at exactly 80 columns is the thing most likely to need a second
pass — and because Gap 1 requires touching a file six other visualizers read from.

Confidence of a successful build if approved as written: ~85%.

## 13. Open item requiring the lead

**Resolved.** The one open item — the `workflow` colour entry in `theme.py`, section
6 — was answered `add` on 2026-08-10T20:54:34Z. No open items remain in the plan.

Still outstanding, and not an item this section can close: **confirmation of the plan
itself**. The obligation reads `[task/spec/open]` and the build has not started.
