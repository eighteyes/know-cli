# TUI Graph Navigator — implementation brief

Name: tui-navigator-brief.md
One line: Dispatch brief for a keyboard-driven terminal navigator over the know graph.
Responsibilities:
- State the resolved scope and the disambiguation that produced it
- Name the existing code the implementation must reuse rather than reinvent
- Fix the MVP boundary and the explicit non-goals
- Define the plan-stage gate and the review contract

## The ask

Sean: "fire up some work in know. i'd like a tui navigator, so we can explore the
graph and see data models from the command line"

## Resolved ambiguity — read this before scoping

"See data models" was ambiguous between two readings. It is resolved to reading (b)
against the project, not by guess:

- (a) REJECTED — the graph's own schema (entity/edge type definitions know-cli enforces).
- (b) ACCEPTED — the `data-model` reference type stored inside user graphs.

Evidence: `data-model` is a first-class terminal reference type defined at
`know/config/dependency-rules.json:41` as "Detailed model schemas", listed in the
`reference_types` array (line 15) and exemplified at line 30 as
`feature:analytics can depend on data-model:analytics-model`. The graph's own schema
is a separate layer (`entity_description` / `entity_note`, lines 306-325). Roughly 90
usages across docs, templates and test generators all treat it as a reference type.

This repo's own spec-graph holds 11 `data-model` references, so the feature is
dogfoodable on day one. Their payload is a free-form description blob, e.g.

    know get data-model:parsed-graph
    → { "description": "Typed entity map keyed by full ID ... Source: spec-graph.json." }

References attach to entities as ordinary graph dependencies — `know graph up
feature:spec-dashboard` returns `data-model:*`, `api-contract:*`, `business-logic:*`
alongside entity deps. The navigator therefore surfaces data models by landing on an
entity and rendering its reference dependencies grouped by type, with `data-model`
given a first-class detail pane. It does not need a separate data-model index.

## Existing surface — reuse, do not reinvent

Language is Python, CLI is Click, terminal output is Rich, graph algorithms NetworkX.
A Node.js shim at `bin/know.js` wraps the Python entry point.

Reuse these directly:

	know/src/graph.py	`GraphManager` — the query layer. `find_dependencies`,
				`find_dependents`, `build_nx_graph`, `detect_cycles`,
				`topological_sort`, `find_path`,
				`get_feature_implementations`, `load_counterpart_graph`.
				Already free of CLI coupling. This is the navigator's model.
	know/src/visualizers/base.py	`BaseVisualizer` — `extract() -> VisualizationData`,
				`render(data)`, `run()`. `VisualizationData` carries
				`nodes` (with `type`, `name`, `description`, `is_ref`,
				`phase`, `status`), `edges`, `clusters`. Level filtering
				and `_focus_subgraph()` depth limiting are already built.
	know/src/visualizers/theme.py	per-entity-type colour theme. The TUI must use
				this, so a node is the same colour in `viz tree`,
				`viz dot` and the navigator.
	know/know.py:7282-7560	the `viz` subcommand family and `_resolve_viz_types()`,
				which implements the `--from`/`--to` level range added
				in c1fa64b. The navigator's filters must behave identically.

`know/know.py` is 7597 lines. Do NOT add the navigator to it. New code lives under
`know/src/` in its own module; `know.py` gets only the thin Click registration.

## Framework decision — Textual

Adopt Textual as a new dependency in `know/requirements.txt`. Reasoning: Rich is
already a dependency, Textual is by the same author and consumes Rich renderables
directly, so `theme.py` colours and the existing Rich `Tree` used by `viz tree` port
across instead of being rewritten against a foreign rendering model.

If, during plan stage, you find a concrete blocker to Textual, say so and stop —
do not silently substitute blessed, urwid, or a hand-rolled Rich `Live` loop.

Load the `tui-design` skill before laying out any screen.

## MVP boundary

In scope:

1. A keyboard-driven full-screen navigator, registered as a new command. Propose the
   name at plan stage — `know viz tui` keeps it inside the family that already owns
   `--from`/`--to`/`--type`/`--depth`; `know nav` is shorter. Pick one, justify it,
   do not ship both.
2. An entity list, filterable by entity type and by the same `--from`/`--to` level
   range `viz` already supports.
3. Drill into an entity: show its dependencies (uses) and dependents (used-by),
   grouped by type, navigable — selecting a neighbour moves there. Keep a back stack.
4. A detail pane. For an entity: name, type, description, status/phase. For a
   `data-model` reference: render the full schema description as the primary content,
   not truncated to a list row. This is the half of the ask that "see data models" names.
5. Fuzzy jump to any node by key, in-TUI.
6. Read-only.

Out of scope for this task — name them in the review's `omitted`, do not build them:

- Any graph mutation from the TUI (add, link, unlink, delete). Read-only, full stop.
- Cross-graph spec↔code navigation into `code-graph.json`.
- Replacing or deprecating any existing `viz` subcommand.
- Anything touching the web dashboard at `know/www/dashboard/`.

## Constraints

- Graph files are write-protected by `.claude/hooks/protect-graph-files.sh`. All graph
  access goes through `GraphManager` or the `know` CLI. Never `jq`/`sed`/`awk` a graph.
- Do NOT change the graph schema or the dependency rules.
- Run `know check validate` after any graph change. This task should need none.
- Increment the revision counter at the bottom of `know.py` if you modify know commands.
- Store scratch work in `.ai/tmp`, working files in `.ai/`.
- Every new file starts with a header comment block: name, one-line description,
  responsibilities.
- Tests go in `tests/`.

## Gate — stop at plan stage

Reach `pt stage <id> plan`, then STOP and report. Do not build until the lead
confirms. The plan must state: the command name and why, the Textual screen layout,
which `GraphManager` calls back each pane, and the keymap.

## Ship rule

Finish at the commit on your branch. Do NOT push. Do NOT open a PR. Do NOT merge.

## Review contract

Your close must carry three fields or it will be refused:

	changed		paths and commit ids that actually moved
	verify		1-3 standalone commands the human can run from the repo root
	omitted		what was asked for and not done — may say "nothing", may not be empty

Also write human review steps to `REVIEW.md` in the project root, in the fixed
RUN / LOOK AT / PASS / FAIL / THEN block shape. Run every check before committing it
and write PASS from what the program actually printed, in the turn you write it.
