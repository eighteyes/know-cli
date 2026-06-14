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
