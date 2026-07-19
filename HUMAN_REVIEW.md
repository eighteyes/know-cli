# Human Review

Manual verification steps for completed work. Not automated — run these by hand.

Pre-work for all sections (the `venv/bin/python3` symlink is broken; use python3.14 or the `know` launcher on PATH):

```bash
cd /Users/god/projects/know-cli/know
```
```bash
alias k='venv/bin/python3.14 know.py'
```

---

## `know task` command group — 2026-07-04

Session: `205b3ca7-cc79-4faa-9680-4e426c36882c`
Base commit: `f3cafee` (v0.3.0)
Scope: New `task` command group — add, list, finish, assign, rm. Validation extended to accept `meta.tasks`. Template updated.

### Pre-work

```bash
SCRATCH=$(mktemp -d) && cd "$SCRATCH" && know init .
```

### Checklist

- [ ] `know task add "Rotate the API key"` prints key `rotate-the-api-key` and status `pending`
- [ ] `know task add "Same desc" --key rotate-the-api-key` exits 1 with duplicate error
- [ ] `know task add "Draft changelog" --key draft-changelog --status in-progress` succeeds
- [ ] `know task list` shows tasks, no errors
- [ ] `know task finish rotate-the-api-key` marks complete; `know task list` hides it; `know task list --all` shows it with ✅
- [ ] `know check validate` passes after each mutation above
- [ ] Add a feature + requirement + horizon, then `know task list` shows the requirement under its horizon section
- [ ] `know task finish auth-login` (requirement key) delegates to req complete and exits 0
- [ ] `know task finish nonexistent` exits 1 with "not found" message
- [ ] `know task assign draft-changelog auth` (feature exists) creates `requirement:auth-draft-changelog` and removes task from `know task list`
- [ ] `know task assign draft-changelog missing-feature` exits 1 with "Feature not found"
- [ ] `know task rm <key> -y` removes task; `know task rm <key>` (interactive) prompts and aborts on `n`
- [ ] `know check validate` passes on both test project and real graph

---

## Fresh-user legibility fixes — 2026-07-02

Session: `7b6650e8-9b28-4eb6-8ef7-e2fb074bb333`
Base commit: `f3cafee` (v0.3.0)
Scope: 10 targeted legibility fixes — `--version`, help epilog, init next steps, empty list hint, add examples, add error+example, JSON get, did-you-mean, rule-violation warning, project.md status placeholder.

### Pre-work

```bash
SCRATCH=$(mktemp -d) && cd "$SCRATCH" && know init .
```

### Checklist

- [ ] `know --version` prints `know, version 0.3.0`
- [ ] `know -h` shows Getting Started block with `know init .`, `know add feature`, `know check validate`
- [ ] `know init .` next-steps list shows plain CLI commands first; slash commands last with "(inside Claude Code)" qualifier
- [ ] `know list` on empty graph shows "No entities found" + Hint line
- [ ] `know add -h` examples do not include broken multi-key inline-JSON form
- [ ] `know add feature zzz` (no data) prints error + one-line example using actual type/key
- [ ] `know add feature auth '{"name":"Auth","description":"User authentication"}'` then `know get feature:auth | tail -n +3 | python3 -m json.tool` exits 0
- [ ] `know serach x` → "Did you mean 'search'?"
- [ ] `know add action login '{"name":"L","description":"d"}' && know link action:login feature:auth` prints rule-violation warning AND still adds the link (`know graph used-by feature:auth` should show `action:login`)
- [ ] [know/templates/project.md](file:///Users/god/projects/know-cli/know/templates/project.md) line 58: Status field shows `[run \`know check validate\`]` not `✓ Validated and linked`

### Test suite

```bash
/Users/god/projects/know-cli/know/venv/bin/python3.14 -m pytest /Users/god/projects/know-cli/know/tests/ -q
```
Expected: 88 passed

---

## Codebase audit + fixes — 2026-06-12

Session: `abc5ce94-7581-461c-86d9-34713c693ee0`
Base commit: `836dbe2` (changes uncommitted at review time)
Scope: delete dead LLM subsystem; quick-win + trust + quality-gate + onboarding passes.
Full findings: `.ai/audit/REPORT.md` and `.ai/audit/findings-raw.json`.

### Delete LLM subsystem

- [ ] LLM files are gone:
```bash
ls know/src/llm.py know/config/llm-providers.json know/config/llm-workflows.json know/tests/test_llm.py 2>&1
```
- [ ] Package still imports cleanly (29 exports, no LLM):
```bash
venv/bin/python3.14 -c "import src; print(len(src.__all__), 'LLM' not in ''.join(src.__all__))"
```

### Quality gate — tests green + CI

- [ ] Full suite passes (was 31 failed / 57 passed):
```bash
venv/bin/python3.14 -m pytest tests/ -q
```
- [ ] Standalone regression checks pass:
```bash
venv/bin/python3.14 tests/run_bug_fix_tests.py
```
- [ ] CI workflow exists and runs pytest:
```bash
cat ../.github/workflows/test.yml
```

### Real code bugs fixed (verify behavior)

- [ ] `graph build-order` works on the live graph (was returning empty — broken in prod):
```bash
venv/bin/python3.14 know.py graph build-order
```
- [ ] Build order is dependencies-first (objectives/users appear before features):
```bash
venv/bin/python3.14 know.py graph build-order | head -5
```
- [ ] `nodes deprecate` no longer crashes with AttributeError (run in a temp copy):
```bash
D=$(mktemp -d); cp -r "$(pwd)" "$D/k"; (cd "$D/k" && venv/bin/python3.14 know.py init . >/dev/null 2>&1 && venv/bin/python3.14 know.py add feature t '{"name":"T","description":"d"}' >/dev/null 2>&1 && venv/bin/python3.14 know.py nodes deprecate feature:t --reason x); trash "$D"
```

### Trust layer (agent-facing correctness)

- [ ] `gen trace-matrix` produces real chains (was "(no chain)" for every entity):
```bash
venv/bin/python3.14 know.py gen trace-matrix
```
- [ ] Typo'd entity is rejected (exit 1) instead of a confident wrong answer:
```bash
venv/bin/python3.14 know.py graph used-by feature:DOES_NOT_EXIST; echo "exit=$?"
```
- [ ] Real entity still works (exit 0):
```bash
venv/bin/python3.14 know.py graph used-by feature:graph-management; echo "exit=$?"
```
- [ ] `feature status` rejects a phantom feature:
```bash
venv/bin/python3.14 know.py feature status feature:DOES_NOT_EXIST; echo "exit=$?"
```

### Quick wins

- [ ] Help shows `know`, not `know.py`:
```bash
venv/bin/python3.14 know.py --help | head -1
```
- [ ] `find` returns best-effort matches rather than empty:
```bash
venv/bin/python3.14 know.py find graph
```
- [ ] `viz dot` errors cleanly when the system graphviz binary is missing (no raw traceback) — only meaningful if `dot` is absent:
```bash
venv/bin/python3.14 know.py viz dot -o /tmp/g 2>&1 | tail -2
```

### Onboarding — init is honest

- [ ] Fresh `init` installs the skill AND creates a valid starter graph:
```bash
D=$(mktemp -d); (cd "$D" && /Users/god/projects/know-cli/know/venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py init . && ls .claude/skills/know-tool/SKILL.md && cat .ai/know/spec-graph.json | head -12); trash "$D"
```

### Template + doc drift

- [ ] No broken command tokens remain in templates:
```bash
rg -n "graph\.json validate|know graph link|list-type" templates/commands/ || echo "clean"
```
- [ ] Templates and installed `.claude` copies are in sync (sample):
```bash
diff -q templates/commands/plan.md ../.claude/commands/know/plan.md && echo "in sync"
```
- [ ] CLAUDE.md `graph up`/`down` semantics corrected:
```bash
rg -n "graph up|graph down" ../CLAUDE.md
```

---

## Tier-2 fixes — 2026-07-04

Session: `7b6650e8-9b28-4eb6-8ef7-e2fb074bb333`
Base commit: uncommitted work on top of `f3cafee`
Scope: 6 targeted changes — concerns→risks, dangling-edge validate, init guard, top-level delete, bare check→validate, bare-key resolver.

### Pre-work

```bash
cd /Users/god/projects/know-cli/know
alias k='venv/bin/python3.14 know.py'
SCRATCH=$(mktemp -d)
```

### a. concerns → risks (meta key rename)

- [ ] Fresh init then validate shows no errors about meta keys:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py init . && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py check validate 2>&1 | grep -E 'concerns|risks|Error|passed'
```

### b. Init guard on uninitialized dir

- [ ] `know add feature` in an un-initialized dir fails with init-guard error, no `.ai/` created:
```bash
cd "$(mktemp -d)" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py add feature x '{"name":"X","description":"d"}' 2>&1; echo "exit=$?"; ls .ai 2>&1
```

- [ ] `know init .` still works:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py init . 2>&1 | tail -3
```

### c. Dangling-edge detection in validate

- [ ] After `know link feature:auth action:ghost`, `know check validate` reports dangling edge Error with rule reference and fix line:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py add feature auth '{"name":"A","description":"d"}' >/dev/null && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py link feature:auth action:ghost && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py check validate 2>&1 | grep -A 3 'Dangling'
```

### d. Top-level `know delete`

- [ ] `know delete feature:auth` works and prints confirmed deletion:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py delete feature:auth 2>&1
```

- [ ] `know -h` shows `delete` in Graph section:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py -h 2>&1 | grep -A 20 'Graph:'
```

### e. Bare `know check` runs validate

- [ ] `know check` with no subcommand runs validate (not help):
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py check 2>&1 | grep -E 'passed|Error'
```

- [ ] `know check -h` still shows subcommand list:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py check -h 2>&1 | grep 'validate'
```

### f. Bare-key resolver

- [ ] `know get auth` resolves to `feature:auth` (prints "→ resolved"):
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py add feature auth '{"name":"A","description":"d"}' >/dev/null && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py get auth 2>&1 | head -3
```

- [ ] `know get zzz` errors with format hint, exit 1:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py get zzz 2>&1; echo "exit=$?"
```

- [ ] Ambiguous bare key errors with candidates:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py add component auth '{"name":"Auth comp","description":"d"}' >/dev/null && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py get auth 2>&1; echo "exit=$?"
```

### g. Bare-key link

- [ ] `know link auth login` with bare keys resolves both sides:
```bash
cd "$SCRATCH" && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py add action login '{"name":"Login","description":"d"}' >/dev/null && venv/bin/python3.14 /Users/god/projects/know-cli/know/know.py link auth login 2>&1
```

### Test suite

```bash
/Users/god/projects/know-cli/know/venv/bin/python3.14 -m pytest /Users/god/projects/know-cli/know/tests/ -q
```
Expected: 88 passed

---

## Known-remaining (NOT fixed — need a decision)

These are surfaced, not addressed, because they require maintainer rulings:

- [ ] **Graph modeling — feature→reference dependency rule.** `know check validate` still reports
  23 `feature → component` / `feature → operation` skip-level errors. The dependency rules say a
  feature may depend only on action/workflow; the live graph has features depending directly on
  components/operations (mostly `feature:spec-dashboard`). Decide: relax the rules, or re-model the
  graph so those refs hang off actions. (The `feature → implementation` errors WERE fixed by
  registering the ref type in both package and local config.)
```bash
venv/bin/python3.14 know.py check validate 2>&1 | rg "Invalid dependency" | head
```
- [ ] **Cross-link consolidation.** Two parallel mechanisms still coexist: `feature connect` writes
  `implementation`/`graph-link`; `graph cross connect` + `/know:connect` write `code-link`. Audit
  recommends consolidating to `code-link`. Schema decision — deferred.
- [ ] **Distribution / Windows.** `package.json` declares `os: win32` but `bin/know.js` spawns bash.
  Decide: drop win32 support, or make the Node shim run Python directly. (Not in the approved scope.)
