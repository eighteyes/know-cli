# TUI Graph Navigator — context

Name: tui-navigator-context.md
One line: Key files, verified facts and decisions behind the tui-navigator plan.
Responsibilities:
- Record the files the build must read or touch, with line anchors
- Record facts verified by running commands, not by inference
- Record the decisions taken and the reason for each

## Files to read before touching anything

    know/know.py:7126-7140          _resolve_viz_types — the --from/--to/--type resolver
    know/know.py:7146-7150          the viz group definition
    know/know.py:7392-7431          viz fzf — the precedent for an interactive viz
                                    subcommand: check_available, TTY guard, ctx.invoke
    know/know.py:7461               the revision counter, currently "Revision: 5"
    know/src/graph.py:22            GraphManager.__init__(graph_path, require_exists)
    know/src/graph.py:203           get_dependencies — the graph section
    know/src/graph.py:231           build_nx_graph writes edge attr order=idx
    know/src/graph.py:245,250       find_dependencies: nx.descendants vs successors
    know/src/graph.py:262,267       find_dependents: nx.ancestors vs predecessors
    know/src/visualizers/base.py:28 BaseVisualizer.__init__
    know/src/visualizers/base.py:44 extract()
    know/src/visualizers/base.py:73 entity node dict construction
    know/src/visualizers/base.py:91 reference node dict — description hardcoded ""
    know/src/visualizers/base.py:104 edge collection — depends_on only
    know/src/visualizers/theme.py:4 ENTITY_COLORS — no workflow entry
    know/src/visualizers/theme.py:37 get_color, falls back to _reference
    know/src/dependencies.py:407    level_range
    know/know:70-71                 _venv_healthy probe list
    tests/test_graph.py:12-37       temp_graph_file fixture pattern

## Verified facts

Each was produced by running a command in this worktree, not inferred.

- `know/know.py` is 7463 lines, not the 7597 the brief cites. The brief's viz line
  numbers (7282-7560) are also stale; the group is at 7146-7433.
- The interpreter `know/know` selects is `know/venv/bin/python3.14`, Python 3.14.6.
  `know/venv/bin/python3` is a broken symlink resolving to system Python 3.9.6 —
  the launcher's `_find_venv_python` prefers versioned binaries so this does not
  bite, but do not invoke `venv/bin/python3` directly.
- `pip install --dry-run textual` on that interpreter resolves to textual 8.2.8 plus
  three pure-Python deps. `rich>=14.2.0` is already satisfied at 14.3.2.
- `~/.local/venvs/know` does not exist on this machine, so the launcher falls to the
  per-checkout `know/venv`. The worktree bootstrapped its own venv on first run.
- This repo's spec-graph: 64 entities (1 user, 2 objective, 29 feature, 0 workflow,
  11 action, 13 component, 8 operation), 111 references across 11 types including
  11 `data-model`, 52 nodes carrying dependencies, and **zero** `depends_on_ordered`.
- Reference payloads are not uniform. Beyond `description`, real fields in this graph
  include `commits`, `files`, `modules`, `classes`, `packages`, `status`, `file_path`.
  The detail pane must render arbitrary keys, not assume description-only.
- `know viz tree --entity feature:spec-dashboard --refs --depth 1` renders
  `[data-model] parsed-graph` as a bare label with no payload. That is the gap this
  feature closes, observed rather than assumed.

## Decisions

    Command is `know viz tui`, not `know nav`
      viz fzf already proves the group holds interactive commands, and
      _resolve_viz_types is a viz-group helper the navigator must reuse verbatim.

    Textual is a real requirements.txt entry AND a check_available guard
      Matches how graphviz, pyvis and iterfzf are already handled. The guard is
      load-bearing because _venv_healthy does not probe textual, so an existing
      venv will not re-bootstrap when the requirement is added.

    Colour comes from theme.py rich_style, never from hex in the tcss
      ANSI names inherit the user's terminal theme and survive NO_COLOR. Painting
      theme.py's hex fills would fight a light terminal, and would break the brief's
      requirement that a node look the same in viz tree and in the navigator.

    Neighbours use find_dependencies/find_dependents with recursive=False
      The recursive default returns a flat descendants set, which is the wrong shape
      for a one-hop navigable list.

    Fuzzy jump is an in-process scorer, not iterfzf
      iterfzf spawns the external fzf binary and takes the terminal, which cannot
      happen inside a running Textual alt-screen app.

    base.py gains an additive `record` key; base.py edge collection is untouched
      The record key is invisible to existing visualizers. Adding ordered edges to
      extract() would silently change every viz subcommand's output for any graph
      that uses workflows.

    --from/--to has no separate in-TUI control
      A level range resolves to a set of entity types, so it seeds the `t` type
      checklist. One live filter mechanism, not two that can disagree.

## Open item for the lead

`theme.ENTITY_COLORS` has no `workflow` entry, so workflow entities render dim grey
in every visualizer including the new one. Proposed addition is in the plan, section
6. It changes existing `viz tree` and `viz dot` output. Default if unanswered: make
the change.
