# user-monkey: do all CLI options actually do something?

Date: 2026-05-28 (initial), 2026-05-29 (verification clean)
Status: **all 9 gaps closed and re-verified** — see verification script at .ai/tmp/monkey-verify.sh

Subject: `know` CLI — every flag / subcommand exercised cold from a fresh `know init` project.

Setup (repeatable):

```
mkdir /tmp/monkey-test && cd /tmp/monkey-test
know init -p .
know add feature auth '{"name":"Auth","description":"login"}'
know add component login-form '{"name":"Login","description":"form"}'
know link feature:auth component:login-form
```

## Gaps found

### 1. `know init .` — help lies about positional arg

What I tried: `know init .` (per the help text examples)
What I expected: init the current directory
What happened: `Error: Got unexpected extra argument (.)`
Why it surprised me: The help text shows `Examples: know init . / know init /path/to/project`. The actual signature only accepts `-p/--project-dir`. The examples are wrong, or the positional was removed. Labeling contract.

Repro: `know init .`

### 2. `know search --field description` returns matches in other fields

What I tried: `know search "auth" --field description`
What I expected: only results where the match is in the `description` field
What happened: returned `feature:auth` with `field: id, match: feature:auth`
Why it surprised me: The flag is named `--field` and the help says "Specific field to search". It's not filtering; it's still returning id-field matches. Filter contract.

Repro:
```
know add feature auth '{"name":"Auth","description":"login"}'
know search "auth" --field description
```

### 3. `know graph uses workflow:w1` returns "uses nothing" after linking 4 ordered actions

What I tried:
```
know link workflow:w1 action:a1 action:a2
know link workflow:w1 action:a3 --position 0 --auto-create
know link workflow:w1 action:a4 --after action:a1 --auto-create
know graph uses workflow:w1
```
What I expected: list the 4 actions
What happened: `workflow:w1 uses nothing`
Why it surprised me: `link` clearly persisted them (raw graph confirms `depends_on_ordered: [...]`). `graph uses` only reads `depends_on`, not `depends_on_ordered`. Symmetry contract: workflows are first-class in `link`, invisible in `uses`.

### 4. `know graph down workflow:w1` lists deps as "used by"

What I tried: `know graph down workflow:w1` (alias for `used-by`)
What I expected: things that depend on w1 (should be empty)
What happened: `workflow:w1 is used by (recursively): action:a1, a2, a3, a4`
Why it surprised me: Those are what w1 uses, not what uses w1. Direction inverted — likely the same `depends_on_ordered` blind spot but reading it as the inverse edge. Direction contract violated.

### 5. `link` to a non-existent workflow silently creates a phantom entity

What I tried:
```
know link workflow:w1 action:a1 action:a2   # never ran `know add workflow w1`
know get workflow:w1
```
What I expected: either link fails ("entity workflow:w1 not found"), or get returns the just-created workflow
What happened: link succeeds; `get workflow:w1` says `Entity 'workflow:w1' not found`. The workflow exists only in the `graph` section, not `entities`.
Why it surprised me: Two surprises in one — (a) link doesn't validate the source entity exists, (b) get can't see what link wrote. The `--auto-create` flag implies missing entities normally aren't created, but here the *source* (workflow) is silently invented with no data.

### 6. `know feature impact component:login-form` reports 0 affected features

What I tried: `know feature impact component:login-form` after `know link feature:auth component:login-form`
What I expected: feature:auth listed as impacted (direct dependent)
What happened: `Total affected features: 0`
Why it surprised me: A direct edge in the graph doesn't surface in impact analysis. Either the traversal is wrong or it's only checking some other relation kind.

### 7. `know check` is documented but doesn't exist

What I tried: `know check validate` (per CLAUDE.md `know-instructions` block injected by `know init`)
What I expected: validate the graph
What happened: `Error: No such command 'check'.`
Why it surprised me: The injected instructions tell future-me and future-Claude to run `know check validate` / `know check ref-types` / `know check stats`. The actual commands are `know graph check ...` and `know gen rules describe`. Documentation/code drift in the very file `init` writes.

### 8. `know add <type> a1 '{json}' a2 '{json}'` interprets JSON as keys

What I tried: `know add action a1 '{"name":"A1"}' a2 '{"name":"A2"}'`
What I expected: add two actions a1 and a2 with their data
What happened: tried to add 4 entities — `action:a1`, `action:{"name":"A1"}`, `action:a2`, `action:{"name":"A2"}` — all failed
Why it surprised me: The help says "For a single item, trailing JSON is treated as inline data (backward compat). For multiple items, all share the same data (from --json-file or empty)." That's documented but actively user-hostile: the natural multi-add pattern is broken and the error message ("Missing required fields: description") doesn't hint that the JSON was misparsed as a key.

### 9. `know req add feature:auth "user can login"` requires `--name` flag

What I tried: `know req add feature:auth "user can login"`
What I expected: add a requirement with that text as the description
What happened: `Error: Missing option '--name' / '-n'`
Why it surprised me: The positional second arg is the requirement key, not its description/name. Natural use forces a flag. Labeling/affordance issue, not a missing function — but inconsistent with `know add`, which takes JSON inline.

## Verdict on the original question

Every flag I tested at least *parsed*. Flags that exist but don't fully do their job:

  - `search --field` (doesn't filter)
  - `graph uses` / `graph used-by` / `down` / `up` (don't read `depends_on_ordered`)
  - `feature impact` (doesn't traverse the obvious direct edge)

Commands documented in CLAUDE.md that don't exist:
  - `know check` (and its subcommands `validate`, `stats`, `ref-types`) — the real path is `know graph check ...` and `know gen rules describe`

Commands that succeed but produce phantom state:
  - `know link` on a missing source entity (writes to `graph` section, leaves `entities` empty)

## Re-running this test

```
cd /tmp && trash monkey-test 2>/dev/null; mkdir monkey-test && cd monkey-test
know init -p .
know add feature auth '{"name":"Auth","description":"login"}'
know add component login-form '{"name":"Login","description":"form"}'
know link feature:auth component:login-form

# Gap 2
know search "auth" --field description    # expect: no `field: id` matches

# Gap 3 & 4 & 5
know link workflow:w1 action:a1 action:a2 --auto-create
know graph uses workflow:w1               # expect: action:a1, action:a2
know graph down workflow:w1               # expect: (empty)
know get workflow:w1                      # expect: found

# Gap 6
know feature impact component:login-form  # expect: feature:auth listed

# Gap 7
know check validate                       # expect: works, OR CLAUDE.md updated to graph check

# Gap 1
know init .                               # expect: accepts positional, OR help fixed
```
