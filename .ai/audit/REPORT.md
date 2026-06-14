# know-cli Codebase Audit — Findings Report

Date: 2026-06-12
Method: 10-subsystem parallel audit, every finding adversarially verified (reproduced via real CLI / file reads).
Raw data: `.ai/audit/findings-raw.json` (full evidence + verifier reasoning per finding).
Totals: 99 raw findings → **95 confirmed** (8 critical, 26 high, 23 medium, 38 low), 4 refuted as false positives.

The graph engine underneath is genuinely capable. The failures cluster at the two moments that matter
most for an AI-context tool: **the first command (`know init`)** and **the daily driver (slash commands +
the agent-facing query/trace surface)**. The promise — "structured context that outperforms spec.md" — is
undermined less by the core than by broken seams around it.

---

## Theme 1 — Agent-facing correctness (the trust layer) — CRITICAL

An AI agent treats this CLI's output as ground truth. These return confident, wrong answers.

- **CRITICAL `gen trace-matrix` is non-functional for every entity.** Inverted traversal direction
  (know.py:3884-3924). The flagship user→objective→feature→implementation matrix prints "(no chain)" for
  all 29 features. Correct logic already exists in `gen trace` (know.py:3746+). Effort: M.
- **HIGH Query commands accept typo'd/nonexistent entities, exit 0, emit plausible-but-false output.**
  `graph used-by feature:TYPO` → "not used by anything" (exit 0); `graph connect feature:TYPO` fabricates
  suggestions; `feature status feature:TYPO` → full "Planned: No" table. Only `get` validates. Root cause:
  graph.py:226-258 returns `[]` for missing == empty. Fix: shared existence guard (model: `get`,
  know.py:484-489) across graph uses/used-by/up/down, related, graph connect, feature status. Effort: M.
- **HIGH `gen trace` cross-graph keys off the DEPRECATED `product-component` ref**, so features that ARE
  code-linked report "no code" (know.py:3788-3835). Route through the `code-link` resolver used by
  `graph cross coverage` (correctly reports 11/29). Effort: M.
- **HIGH "find" returns nothing on small graphs.** IDF formula `log(N/(1+df))` goes zero/negative; an exact
  keyword match on a 1-2 entity graph scores 0.0 — fatal for early adoption. Fix: smoothed non-negative IDF
  `log((N+1)/(1+df))+1`. Effort: S. Compounded by default threshold 0.3 being too high (lower to ~0.05-0.1
  or rank top-N). Effort: S.

## Theme 2 — Crash bugs in live, wired commands

- **CRITICAL `self.graph.save()` does not exist** — GraphManager defines only `save_graph()` (graph.py:44).
  Callers use the wrong name: deprecation.py:67,86; op_manager.py:71,98,166; reference_tools.py:163,217;
  dependencies.py:376,397. Crashes `nodes deprecate/undeprecate`, `op start/done/reset`, `check clean --apply`
  with AttributeError (reproduced). One-line fix: add `save = save_graph` alias (mirrors existing
  `load = get_graph`, graph.py:40-42). Effort: S.
- **MEDIUM `viz dot`** dumps a raw dyld/Python traceback when system graphviz is missing. Effort: S.
- **MEDIUM `viz fzf`** hangs indefinitely with no TTY / empty input. Effort: S.
- **MEDIUM Remote LLM provider** crashes on any prompt with a newline; sends max_tokens/temperature as JSON
  strings (400 from Anthropic/OpenAI). (Dead path — see Theme 3 — but listed for completeness.) Effort: S.

## Theme 3 — Dead code (remove, or wire and own)

- **MEDIUM Entire `llm.py` + `llm-providers.json` + `llm-workflows.json` subsystem is dead** — imported by
  `src/__init__.py` and tested, but NO CLI command uses it. Its remote path could never have worked (crashes
  above). Decision needed: delete, or wire + fix. Note: user-facing `know gen *` is deterministic and offline
  (a real strength) — it does NOT use this. Effort to remove: S.
- **LOW `async_graph.py` is entirely dead** — never instantiated, no event loop, server.py is synchronous; it
  would also crash on the `save()` bug. Misleading weight. Effort to remove: S.
- **LOW Dead methods** in GraphManager (`find_path`, `set_meta`, CLI-unused `validate_dependencies`) and
  EntityManager mutators (`delete_entity`, `delete_workflow`), some harboring latent `depends_on_ordered` gaps.

## Theme 4 — Data-destruction risks

- **CRITICAL `gen code-graph` silently wipes live `code-link` + `graph-link` references on regen.**
  codemap_to_graph.py:90-96 preserves only `product-component` + `external-dep`. Live code-graph currently
  holds 6 code-link + 29 graph-link refs — exactly what gets destroyed. Fix: preserve all non-generated ref
  types. Effort: S.
- **HIGH Aspirational/planned entities are wiped on regen** — documented preservation not implemented. Effort: S.
- **CRITICAL `know init` creates no spec-graph** — fresh users finish init with nothing to work on (see Theme 7).

## Theme 5 — Validation incoherence (the graph contract leaks)

- **The project's OWN live spec-graph fails `know check validate`** (exit 1, dozens of errors).
- **HIGH `implementation` cross-link type is undocumented in rules** → `feature connect` / `/know:connect`
  produces a graph that fails validation. Register it in config/dependency-rules.json. Effort: S.
- **HIGH `link` (the primary write path) bypasses dependency-rule + ref-type validation.** Rules are advisory
  at write time; only an after-the-fact `check validate` enforces. Route link through DependencyManager. Effort: M.
- **HIGH Migration planner emits CLI commands that no longer exist** (`add reference`, `graph link/unlink`,
  `nodes remove`). Effort: M.
- **MEDIUM Cross-linking is a 4-way mess** (`product-component`/`graph-link`/`code-link`/`implementation`) where
  read path and write path disagree. Pick `code-link` as single source of truth + one-shot migration. Effort: M.
- **MEDIUM protect-graph-files.sh** has trivial bypasses (cp/mv/tee/python/truncate) yet blocks read-only `jq`.

## Theme 6 — Test rot + no CI (the quality gate is off)

- **CRITICAL 33 of 101 tests fail (68 pass), nobody watching.** Systematic drift: singular/plural rename,
  GraphManager API rename, CLI command-name refactor, pytest-incompatible fixtures. Effort to green: M.
- **CRITICAL No CI runs pytest** — only workflow is pages.yml (dashboard deploy). Add test.yml. Effort: S.
- **HIGH 19% total coverage**; know.py CLI layer 17%, generators.py (the "outperforms spec.md" engine) 3%, five
  managers + server.py at 0%. Effort: L.
- Real latent bugs surfaced by the suite: **two `topological_sort` impls return opposite orderings** (M);
  test_entities asserts on a tuple, masking that add actually failed validation (S).

## Theme 7 — Onboarding & distribution (fresh-user dead ends)

- **CRITICAL `know init` never installs the know-tool skill** — source dir absent AND not in npm `files`. Every
  npm user gets a warning, yet every slash template says "Activate the know-tool skill." Effort: M.
- **CRITICAL `know init` creates no starting graph.** Install→first-use lands at a dead end.
- **HIGH `npm install -g know-cli` is half-broken cross-platform:** postinstall wrong package name
  (@lb-project/know vs know-cli), POSIX-only venv paths, exits 0 on failure; bare `python3` triggers macOS
  xcode-select stub → broken venv; **os:win32 declared but bin/know.js spawns bash** (can't run on Windows).
- **MEDIUM npm tarball ships maintainer's `.ai/`, `.spec-graph.lock`, `.claude/` settings** — not a clean slate;
  while the actual plugin/skill content is NOT shipped. Three manifests disagree on version.

## Theme 8 — Docs / template drift (agents follow broken instructions)

- **HIGH Slash command templates invoke nonexistent CLI commands** — `know validate` (real: `check validate`),
  `know graph link` (real: top-level `link`). 20+ occurrences across schema/fill-out/build/plan; propagated to
  installed `.claude/commands/`. plan.md alone has 6 broken `validate` calls. Bulk-fix + re-`init`. Effort: M.
- prepare.md `know stats`/`graph check ref-usage` (don't exist), connect.md/fill-out.md `know coverage` (doesn't
  exist), feature-effort-estimator template stale. Effort: S each.
- **HIGH CLAUDE.md documents `graph up`/`down` with INVERTED semantics** (CLAUDE.md:126-127). Effort: S.
- CLAUDE.md mandates `npm run validate-graph` — no such script exists. README claims init installs a skill — it
  doesn't. README architecture section misstates line/file counts. `know init` never copies `templates/agents/`.
- **HIGH `interface` is taught as an entity in templates but is a reference in rules** — silent semantic mismatch
  in the core plan flow. Reconcile once. Effort: M.
- **HIGH `gen feature-spec` leaks raw Python dict reprs into generated markdown** (generators.py:1102) — the
  flagship "spec that outperforms spec.md" output looks broken. Effort: S.

## Theme 9 — Product journey friction

- **MEDIUM plan→add→build front-loads enormous ceremony** (35+ QA questions, 8 parallel agents, 7 phases) before
  any code, with no lightweight on-ramp. New users bounce before reaching value. Recommend a `know quickstart` /
  minimal path.
- "Semantic search" is a misnomer — it's lexical TF-IDF with embedding code as a permanent TODO returning None
  (semantic_search.py:204-205), contradicting the stated acceptance criterion. Either implement or rename. (HIGH)

---

## Refuted (4) — verifier disproved the premise; do NOT act on these
1. "GraphCache aliasing couples diff correctness" — disproved by deep-copy experiment; diff re-reads from disk.
2. "127 dangling warnings mask breakage" — all 127 are legitimately terminal reference/leaf nodes; escalating
   to errors would fail CI on a healthy graph.
3. "run_bug_fix_tests.py is the sole orphaned safety net" — test_bug_fixes.py is a pytest-collected superset.
4. "Batch add silently creates junk entities" — already guarded (know.py:216-226); malformed input exits 1,
   persists nothing.

## Suggested sequencing
1. **Quick-win bug pass (all S, low risk):** save() alias, code-graph ref preservation, prog-name "know.py"→"know",
   IDF + threshold fix, viz dot/fzf guards, register `implementation` ref type, gen feature-spec dict-repr.
2. **Trust pass (M):** trace-matrix direction, phantom-entity guard, gen trace code-link resolver.
3. **Quality gate:** add CI test.yml, then triage 33 failing tests to green.
4. **Onboarding pass:** make `know init` honest (skill + starting graph), bulk-fix template command names + re-init.
5. **Distribution pass:** postinstall package name + failure handling; Windows decision.
6. **Decisions needing owner sign-off:** delete vs wire the LLM subsystem; cross-link single-source-of-truth
   migration (graph schema — requires approval); embeddings vs rename "semantic"; lightweight on-ramp.

---

## Implementation status — 2026-06-12 (session abc5ce94)

DONE (verified; manual checklist in `/HUMAN_REVIEW.md`):
- **Deleted dead LLM subsystem** (llm.py, llm-providers.json, llm-workflows.json, test_llm.py) per owner ruling.
- **Quick-win pass:** save() alias; code-graph regen preserves all cross-link refs; prog-name know.py→know;
  search IDF smoothed + find threshold 0.3→0.1 with best-effort fallback; viz dot render guard + viz fzf TTY guard;
  registered `implementation`/`graph-link` ref types (package AND live local config); gen feature-spec dict-repr leak
  fixed; cache default meta.phases→meta.horizons.
- **Trust pass:** gen trace-matrix inverted topology fixed (0→all chains); phantom-entity guard on
  graph uses/used-by/connect + feature status; gen trace now reads live `code-link` (both directions).
- **Quality gate:** test suite 31-fail → **88 pass / 0 fail**; added `.github/workflows/test.yml` CI.
  Three REAL code bugs fixed at root: GraphManager.topological_sort (reverse order), DependencyManager.topological_sort
  (returned [] whenever a node had a reference dep → `graph build-order` was broken in prod), GraphManager.validate_dependencies
  (flagged every node orphaned). No assertions weakened.
- **Onboarding:** `know init` now installs a real know-tool skill (new `templates/skills/know-tool/SKILL.md`) AND
  creates a valid starter spec-graph; template command-drift swept (11 files) + synced to `.claude/`;
  CLAUDE.md up/down inversion + npm-validate-graph fixed; README LLM-Workflow heading + line counts; postinstall pkg name.

NOT DONE — needs owner ruling (see /HUMAN_REVIEW.md "Known-remaining"):
- feature→component/operation skip-level dependency-rule vs graph re-modeling (23 live validate errors remain).
- cross-link consolidation to a single mechanism (schema decision).
- Windows distribution (os:win32 vs bash shim).
- embeddings vs rename "semantic search"; lightweight plan→build on-ramp.
