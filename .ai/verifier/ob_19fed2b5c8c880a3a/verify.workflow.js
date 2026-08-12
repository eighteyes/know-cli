export const meta = {
  name: 'verify-ob-19fed2b5c8c880a3a',
  description: 'Verifier for ob_19fed2b5c8c880a3a (know viz tui) — standing, bespoke, adversarial',
  phases: [
    { title: 'Standing',    detail: 'repo-level checks, gates the rest' },
    { title: 'Bespoke',     detail: 'the checks that prove the claim' },
    { title: 'Adversarial', detail: 'clean-context reviewer, refute-only' },
  ],
}

let a = args
if (typeof a === 'string') a = JSON.parse(a)
const BASE = (a && a.base) || 'c1fa64b'
const SPEC = (a && a.spec) || '.ai/plan/tui-navigator/tui-navigator-plan.md'
const ROOT = (a && a.root) || '/Users/god/projects/know-cli/.claude/worktrees/task-19fed2b5c8c880a3a'
const BRANCH = 'task/19fed2b5c8c880a3a'

const at = cmd => `cd ${JSON.stringify(ROOT)} && ${cmd}`

// Mirrors _find_venv_python in know/know: prefer the versioned interpreter.
// know/venv/bin/python3 is a broken symlink to system python on this machine.
const PY = '"$(ls venv/bin/python3.[0-9]* | tail -1)"'

const CLAIM =
  '`know viz tui` exists as a read-only Textual navigator that lists spec-graph nodes under ' +
  'the same type/level filter the rest of `viz` uses, drills through uses and used-by with a ' +
  'back stack, and renders a data-model reference\'s full payload in a detail pane.'

const RUBRIC = [
  'Look specifically for:',
  '(1) a `viz tui` command that registers but does not reuse `_resolve_viz_types`, so',
  '--from/--to/--type behave differently from the other viz subcommands;',
  '(2) a detail pane that truncates or summarises a data-model reference payload rather than',
  'rendering it in full, or that reads only `description` and drops the other reference fields',
  'this graph carries (commits, files, modules, classes, packages, status, file_path);',
  '(3) any write path to the graph — the feature is read-only, so any call that can mutate,',
  'save, or shell out to a mutating `know` command is a blocking finding;',
  '(4) tests that assert on internals rather than running the app, i.e. a tests/test_tui.py',
  'with no Textual pilot run, which would let the bespoke test check pass without the',
  'navigator actually working;',
  '(5) a change to BaseVisualizer.extract() that alters what existing visualizers emit — the',
  'spec permits only an additive `record` key and explicitly forbids adding depends_on_ordered',
  'to edge collection;',
  '(6) colour applied as a hex background rather than via theme.get_color(type)["rich_style"],',
  'which would break the requirement that a node look the same here as in `viz tree`.',
  'Do NOT report as findings: pre-existing `know check validate` orphan-reference warnings,',
  'the revision-counter bump in know.py, or the new textual line in requirements.txt — all',
  'three are expected by the spec.',
].join(' ')

const CHECK = {
  type: 'object',
  properties: {
    id:          { type: 'string' },
    exit_code:   { type: 'integer', description: 'the command exit code, verbatim' },
    output_tail: { type: 'string',  description: 'last 20 lines of combined output' },
    message:     { type: 'string',  description: 'one-line status for the human' },
  },
  required: ['id', 'exit_code', 'message'],
  additionalProperties: false,
}

const REVIEW = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          severity: { type: 'string', enum: ['minor', 'major', 'blocking'] },
          file:     { type: 'string' },
          claim:    { type: 'string', description: 'what is wrong, stated as a refutation' },
        },
        required: ['severity', 'claim'],
        additionalProperties: false,
      },
    },
    message: { type: 'string', description: 'one-line status for the human' },
  },
  required: ['findings', 'message'],
  additionalProperties: false,
}

const ALLOWED = [
  '^know/src/tui/',
  '^know/src/visualizers/base\\.py$',
  '^know/src/visualizers/theme\\.py$',
  '^know/know\\.py$',
  '^know/requirements\\.txt$',
  '^know/tests/test_tui\\.py$',
  '^\\.ai/',
  '^REVIEW\\.md$',
].join('|')

const STANDING = [
  { id: 'build',  cmd: at('./know/know --version') },
  { id: 'tests',  cmd: at(`cd know && ${PY} -m pytest tests/ -q`) },
  { id: 'bugfix', cmd: at(`cd know && ${PY} tests/run_bug_fix_tests.py`) },
  // `know check validate` is NOT a standing check: it exits 1 on the pre-work tree
  // with 23 pre-existing invalid dependencies. It is pinned below instead, so this
  // task is held to "did not make the graph worse" rather than to a bar the repo
  // does not currently meet. See plan.md notes.
  {
    id: 'graph-no-worse',
    cmd: at(
      `./know/know check validate 2>&1 | grep -c 'Invalid dependency' > /tmp/kv-now.txt; ` +
      `n=$(cat /tmp/kv-now.txt); echo "invalid-dependency count: $n (baseline 23)"; ` +
      `test "$n" -le 23`
    ),
  },
  {
    id: 'policy',
    cmd: at(
      `git diff --name-only ${BASE}..HEAD | grep -vE ${JSON.stringify(ALLOWED)} && exit 1 || echo policy-ok`
    ),
  },
  {
    id: 'root',
    cmd: at(
      `test "$(git rev-parse --show-toplevel)" = ${JSON.stringify(ROOT)} && ` +
      `test "$(git rev-parse --abbrev-ref HEAD)" = ${JSON.stringify(BRANCH)} && echo root-ok`
    ),
  },
]

const BESPOKE = [
  { id: 'b1', cmd: at('./know/know viz tui --help') },
  { id: 'b2', cmd: at(`cd know && ${PY} -m pytest tests/test_tui.py -q`) },
]

function run(c, title) {
  return agent(
    `Run exactly this command once:\n\n    ${c.cmd}\n\n` +
    `Do NOT fix anything, do NOT retry, do NOT run any other command, do NOT edit any file. ` +
    `A non-zero exit is a valid, expected result — report it, never repair it. ` +
    `Report id "${c.id}", the integer exit code, and the last 20 lines of combined output. ` +
    `Structured output only.`,
    { label: `${title}:${c.id}`, phase: title, schema: CHECK, agentType: 'runner', effort: 'low' }
  )
}

async function runAll(checks, title) {
  const out = await parallel(checks.map(c => () => run(c, title)))
  const results = out.filter(Boolean)
  const missing = checks.filter((c, i) => !out[i]).map(c => c.id)
  results.forEach(r => log(`${title}:${r.id} exit=${r.exit_code} — ${r.message}`))
  missing.forEach(id => log(`${title}:${id} DID NOT RUN`))
  return { results, missing, failed: results.filter(r => r.exit_code !== 0).map(r => r.id) }
}

function stats(standing, bespoke, adversarial) {
  return {
    standing_run: standing ? standing.results.length : 0,
    standing_expected: STANDING.length,
    bespoke_run: bespoke ? bespoke.results.length : 0,
    bespoke_expected: BESPOKE.length,
    adversarial_run: adversarial ? 1 : 0,
    base: BASE,
    root: ROOT,
  }
}

phase('Standing')
const standing = await runAll(STANDING, 'Standing')
if (standing.missing.length || standing.failed.length) {
  log(`halting: standing not clean (failed: ${standing.failed}, missing: ${standing.missing})`)
  return {
    halted: 'standing', standing, bespoke: null, adversarial: null,
    stats: stats(standing, null, null),
  }
}

const [bespoke, adversarial] = await parallel([
  () => { phase('Bespoke'); return runAll(BESPOKE, 'Bespoke') },
  () => agent(
    `Read the spec at ${SPEC} (relative to ${ROOT}) and the diff produced by ` +
    `\`cd ${JSON.stringify(ROOT)} && git diff ${BASE}..HEAD\`. ` +
    `Those two are your ONLY inputs — do not read session transcripts, build logs, ` +
    `or the verifier plan, and do not ask for them. ` +
    `Your task is to REFUTE this claim about the diff: "${CLAIM}" ${RUBRIC} ` +
    `Report only what you can point to in the diff; return an empty findings array if ` +
    `the claim survives. Structured output only.`,
    { label: 'adversarial', phase: 'Adversarial', schema: REVIEW, model: 'opus' }
  ),
])

return {
  halted: null,
  standing,
  bespoke,
  adversarial,
  stats: stats(standing, bespoke, adversarial),
}
