# know-cli

Opinionated graph knowledgebase for product-driven software development. Maps user intent (spec-graph) to implementation (code-graph) via cross-graph references; query and mutate via a single Python CLI.

## Purpose

LLM agents and developers need structured project context they can query without re-reading source on every turn. `know` stores intent and implementation as two interlinked DAGs and exposes them through a single binary.

**User**: `user:developer`
**Objectives**: `objective:enhance-graph-model`, `objective:improve-command-workflows`

## Tech Stack

Single-file Python CLI (`know.py`) with `src/` modules.

- Language: Python 3.10+
- CLI framework: `external-dep:click`
- Terminal UI: `external-dep:rich`
- Graph algorithms: `external-dep:networkx`
- Visualizers: `external-dep:graphviz`, `external-dep:pyvis`, `external-dep:iterfzf`
- Config: `external-dep:yaml`
- Tests: `external-dep:pytest`

## Architecture

Two graphs, one CLI.

```
spec-graph                                 code-graph
project → user → objective → feature       module ↔ class ↔ function
                          ↘ workflow → action → component → operation
        ↑                                                 ↓
        └─── implementation: ref      graph-link: ref ────┘
```

Read rules: `.ai/know/config/dependency-rules.json`, `.ai/know/config/code-dependency-rules.json`.

**Module map** (`src/`):
- Graph engine: `module:src.graph`, `module:src.async_graph`, `module:src.cache`, `module:src.entities`, `module:src.dependencies`
- Validation: `module:src.validation`, `module:src.gap_analysis`, `module:src.coverage`
- Lifecycle: `module:src.feature_tracker`, `module:src.requirements`, `module:src.op_manager`, `module:src.deprecation`, `module:src.contract_manager`, `module:src.workflow`
- Generation: `module:src.generators`, `module:src.codemap_to_graph`, `module:src.diff`
- Search/cross: `module:src.semantic_search`, `module:src.impact_analyzer`, `module:src.reference_tools`, `module:src.migration`
- Build/serve: `module:src.build_executor`, `module:src.server`, `module:src.llm`
- Visualizers: `module:src.visualizers.{tree,dot,mermaid,d3,d3_tree,html,fzf,base,theme}`

## Horizons

`I Foundation` → `II Spec System` → `III v0.2.x Polish`. See `meta.horizons_metadata`.

29 features tracked. Run `know horizons list` for current status.

## Conventions

- Conventional commits (`feat`, `fix`, `chore`, `docs`, `refactor`)
- Feature commits should include `[feature:<key>]` in the message to flip the reviewed status in `horizons list`
- Graph files (`*-graph.json`) are write-protected by `.claude/hooks/protect-graph-files.sh` — mutate via `know` CLI only
- Slash commands live in `know/templates/commands/*.md` and are installed by `know init`

## Important Constraints

- DAGs only — `know graph check cycles` enforces no circular deps
- One graph file per CLI invocation (use `-g` to point at code-graph)
- Reference dependencies live only in the `graph` section, never as nested entity attributes
- Entities require at least one downstream dep (entity or reference) to validate

## Querying

```
know horizons list                       # features by horizon with status
know list -t feature                     # all features
know graph uses feature:<key>            # what a feature depends on
know graph used-by module:<key>          # which features touch a module
know feature status <key>                # planned/implemented/reviewed flags
know graph check structure               # fast schema validation
know graph check full                    # full validation (rules + gaps)
know -g .ai/know/code-graph.json graph check stats
```

For interactive exploration, run `know serve` (spec-dashboard) or use the `know-tool` skill.

---

*Derived from spec-graph.json and code-graph.json. Regenerate with `/know:prepare`.*
