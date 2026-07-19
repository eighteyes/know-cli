# user-monkey: know (new-user legibility)

subject: know CLI (/opt/homebrew/bin/know → know-cli/bin/know.js)
date: 2026-07-02
driver: bash, fresh sandbox dir (no prior .ai/), commands run verbatim as shown

## Surprises

### 1. Cold open is a 25-command wall with no "start here"
- What I tried: `know` in an empty directory
- What I expected: a short pointer — "no project here; run `know init` to get started"
- What happened: full usage dump (25 commands across 3 groups), exit code 2
- Why it surprised me: feedback — the blank state teaches nothing about order of operations; init is buried as one line among 25

### 2. No --version
- What I tried: `know --version`
- What I expected: version string
- What happened: `Error: No such option: --version`
- Why it surprised me: labeling — universal CLI contract

### 3. init's "Next steps" point at commands that don't exist in a shell
- What I tried: `know init`, then read "Next steps"
- What I expected: next steps I can type into my terminal
- What happened: "Use /know:add <feature-name>", "Use /know:list" — slash commands that only work inside Claude Code; no plain CLI next step (e.g. `know add feature ...`) is offered
- Why it surprised me: labeling — the CLI's own onboarding hands off to a different product surface without saying so

### 4. Blank state gives no guidance
- What I tried: `know list` right after init
- What I expected: "No entities yet — add your first with `know add feature <key> '{...}'`"
- What happened: `No entities found`, nothing else
- Why it surprised me: feedback — dead end at the exact moment a new user needs a next step

### 5. The help text's own example fails
- What I tried: `know add feature auth dashboard profile` (copied verbatim from `know add -h` Examples)
- What I expected: it works — it's the documented example
- What happened: three errors: `Missing required fields: description, name`
- Why it surprised me: labeling — the tool's own documentation is wrong, or the multi-key path has no usable default

### 6. add error doesn't show how to fix
- What I tried: `know add feature auth`
- What I expected: error plus the shape of a valid call
- What happened: `✗ Failed to add entity 'feature:auth': Missing required fields: name, description` — no example of the JSON payload
- Why it surprised me: feedback — the fix is one line away and withheld

### 7. add has no discoverable inverse
- What I tried: `know remove feature auth`; `know delete feature auth`
- What I expected: symmetric undo of `add`, or at least "did you mean `nodes delete`?"
- What happened: `Error: No such command 'remove'.` / `'delete'.` — the real command is `know nodes delete feature:auth`, findable only by scanning all 25 commands
- Why it surprised me: symmetry — add is top-level, its inverse is nested two levels deep under a noun ("nodes") the user hasn't met

### 8. Linking to a nonexistent node "warns" then succeeds; validate never mentions it again
- What I tried: `know link feature:auth action:signup` (action:signup does not exist), then `know check validate`
- What I expected: refusal, or a validate error about the dangling edge
- What happened: `Warning: target node not found ... ✓ Added dependency`, exit 0. Later `know check validate` reported other errors but never the dangling edge. `know viz tree` silently omits it.
- Why it surprised me: persistence/feedback — the graph now contains an edge to nothing, and no surface will ever tell me again

### 9. Wrong-direction link accepted silently, rejected only at validate
- What I tried: `know link action:login feature:auth`
- What I expected: rejection at link time (rules forbid action → feature), like the dangling-target case at least warned
- What happened: `✓ Added dependency` with no warning; `know check validate` later flags it (with a nice Fix: line)
- Why it surprised me: feedback consistency — one bad link warns, the other doesn't; both succeed

### 10. Freshly-initialized project fails its own validator
- What I tried: `know init` then (after adds) `know check validate`
- What I expected: a starter project validates clean; errors are mine
- What happened: `✗ meta has unknown key 'concerns' — allowed: ...` — an error present in the starter graph init itself wrote
- Why it surprised me: trust — the first validate a new user ever runs blames them for the tool's own template

### 11. Inconsistent type-prefix rules across commands
- What I tried: `know get auth` (fails: "Invalid path 'auth'. Use format: type:key") vs `know feature status auth` (works fine)
- What I expected: one convention
- What happened: some commands demand `type:key`, others accept bare keys
- Why it surprised me: labeling — the same identifier is valid in one command and a format error in another

### 12. `know get` prints a Python dict, not JSON
- What I tried: `know get feature:auth`
- What happened: `{'name': 'Auth', 'description': 'User authentication'}` — single quotes, not parseable as JSON
- Why it surprised me: labeling — every input to this tool is JSON; the output of its read command isn't

### 13. "Feature not yet planned" with no path to plan it
- What I tried: `know feature status feature:auth`
- What I expected: status plus how to advance it
- What happened: `Feature not yet planned` — no command or pointer for what "planned" means or how to get there
- Why it surprised me: feedback — a lifecycle with named states and no visible transitions

### 14. No "did you mean" on typos
- What I tried: `know serach auth`
- What happened: `Error: No such command 'serach'.` — no suggestion
- Why it surprised me: feedback — 25 commands and no fuzzy help

### 15. `know check` is 14 near-synonyms
- What I tried: `know check -h` looking for "the one that checks my graph"
- What happened: validate, full, health, structure, semantics, syntax, completeness, stats... with timing hints (~ms/~50ms/~200ms) as the main differentiator
- Why it surprised me: labeling — a new user cannot tell validate/full/health apart; no default `know check`

### 16. Un-initialized directory: commands silently work and create files
- What I tried: in a dir with no .ai/: `know list` then `know add feature x '{...}'`
- What I expected: "Not a know project — run `know init`"
- What happened: `No entities found` (exit 0), then add succeeded and silently created `.ai/know/spec-graph.json` in the current directory
- Why it surprised me: persistence — running from the wrong cwd forks your graph into a random directory with zero signal

### 17. project.md template asserts "Status: ✓ Validated and linked"
- What I tried: read `.ai/know/project.md` after init
- What happened: Graph Summary section pre-filled with a green checkmark claim that is false for the placeholder graph
- Why it surprised me: labeling — a template claiming a verified state

## Good patterns observed (replicate these)
- `know gen code-graph` failure prints the exact two commands to run instead
- `know check validate` invalid-dependency error includes `Fix: know unlink ...`
- `know add widget foo` points at `know gen rules describe entities`

## Code-cause mapping (after the walk)

| # | Surprise | Cause (file:line) |
|---|---|---|
| 1 | cold-open command wall | know/know.py:164 — SectionedGroup, Click default no-command behavior; docstring/epilog at know.py:171 |
| 2 | no --version | know/know.py:164 — no `@click.version_option` |
| 3 | init next-steps → slash commands | know/know.py:6685-6686 |
| 4 | blank-state dead end | know/know.py:615 |
| 5 | help example fails | know/know.py:222 (examples) + know/src/entities.py:86-89 (required-field validation) |
| 6 | add error withholds fix | know/src/entities.py:89 |
| 7 | no discoverable inverse of add | know/know.py:1186 (`nodes delete`); no top-level alias |
| 8 | dangling link warns-then-succeeds; validate silent | know/src/entities.py:279; no dangling-edge check in `check validate` |
| 9 | wrong-direction link silent | know/src/entities.py:270-299 — no rule check in add_dependency |
| 10 | fresh init fails validate | know/know.py:6575 ('concerns' in starter meta) vs know/config/dependency-rules.json:310 (allowlist lacks it) |
| 11 | inconsistent type-prefix rules | know/know.py:4292-4294 (feature status auto-prefixes) vs know/know.py:497 (get requires type:key) |
| 12 | get prints Python dict | know/know.py:510 — `rprint(e)` on raw dict |
| 13 | "not yet planned", no path | know/know.py:4430 |
| 14 | no did-you-mean on typo | know/know.py:36-64 — suggest_did_you_mean exists, not wired to unknown commands |
| 15 | check = 14 near-synonyms | know/know.py:2244-2821 |
| 16 | silent graph creation, no init guard | know/src/cache.py:91-92 — _load() returns default graph on missing file |
| 17 | template claims validated | know/templates/project.md:58 |
