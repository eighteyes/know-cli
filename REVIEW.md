# Human review steps

Each check starts cold at a shell prompt in the repository root. Nothing carries over
from the previous check.

---

## know viz tui — read-only graph navigator with data-model detail pane

Completed 2026-08-10 · branch `task/19fed2b5c8c880a3a` · commit `2acffec`
· session `0b944e75-4c07-4e96-88cb-264bbef2f8c3`

These steps need a real terminal. The navigator refuses to start without one, so
running them through a pipe or from an agent session will not exercise it.

- [ ] The navigator opens with three panes and one node per line

      RUN
          ./know/know viz tui --refs

      LOOK AT
          The whole screen, at a terminal 80 columns wide or wider.

      PASS
          A header line reading `know   acceptance-criterion:args-injection-acceptance`
          — the node-count statistics are deliberately absent, because this
          startup id is 45 characters and the id takes precedence over them at 80
          columns. Below it, a NODES rail on the left, DETAIL top-right,
          NEIGHBOURS bottom-right, and a bottom line starting `NODES  jk`. Every
          row in the NODES rail is a single line, long names ending in `…`, e.g.
          `acceptan… bidirectional-gr…`, and the selected row carries `▌`.

      FAIL
          A node name spilling onto a second line, so one node occupies two rows.
          That is the wrap bug, and it makes the rail unreadable rather than merely
          ugly.

      THEN
          Press `q` to quit. The shell prompt returns with no leftover screen.

- [ ] A data-model reference renders its full schema, not a truncated row

      RUN
          ./know/know viz tui --refs

      LOOK AT
          Press `/`, type `parsed`, press Enter. Then read the DETAIL pane.

      PASS
          The header ends `data-model:parsed-graph`, and DETAIL shows
          `data-model:parsed-graph`, the word `REFERENCE`, then the description
          wrapped across several lines beginning `Typed entity map keyed by full ID
          (e.g. feature:foo).` A scrollbar mark is visible against the DETAIL pane's
          right edge, because this record is taller than nine rows.

      FAIL
          The description appearing as one clipped line ending in `…`, or the pane
          showing only the node id with `no description`. Either means the reference
          payload is being dropped before it reaches the pane.

      THEN
          Press `q`.

- [ ] The rest of an over-long record is reachable, not lost

      RUN
          ./know/know viz tui --refs --entity data-model:parsed-graph

      LOOK AT
          At 80x24 this record does not fit in the DETAIL pane. Press Tab once —
          DETAIL takes the heavy accented border — then press `G`. Read the last
          two text lines inside DETAIL.

      PASS
          After `G`, DETAIL ends `from validation. Source:` / `spec-graph.json.` —
          the tail that was below the fold before scrolling. The bottom line of the
          screen reads `DETAIL  jk ⏎ ⌫ ⇥ …`, naming the focused pane.

      FAIL
          Tab skipping straight from NODES to NEIGHBOURS, or `G` doing nothing while
          DETAIL is focused. Either means the pane's overflow is unreachable by
          keyboard, which in a keyboard-only app means the content is simply lost.
          `Source: spec-graph.json.` never becoming visible is the same failure.

      THEN
          Press `q`.

- [ ] Drilling into a reference works with NO flags, not only with `--refs`

      RUN
          ./know/know viz tui --entity feature:workflow-branch-entity

      LOOK AT
          No `--refs` here, so references are absent from the NODES rail — this is
          the default invocation. Press Tab twice to reach NEIGHBOURS, then `j`
          twice, then Enter. Read the header and the DETAIL pane.

      PASS
          The header reads `know · know-cli · 64/179 nodes` followed by
          `configuration:workflow-config`, and DETAIL shows
          `configuration:workflow-config`, `REFERENCE`, and its description
          beginning `Dependency rules configuration for workflow entity type`. The
          NODES rail still lists features, which is correct — the reference is not
          in the filter view.

      FAIL
          DETAIL still showing `feature:workflow-branch-entity` while the header
          names the reference. That is the two panes disagreeing about where you
          are, and it made every drill into a reference useless under default
          flags while the test suite stayed green.

      THEN
          Press `q`.

- [ ] `--entity` opens on the node you asked for, even outside the rail

      RUN
          ./know/know viz tui --entity data-model:parsed-graph

      LOOK AT
          No `--refs`, so this reference is deliberately NOT in the NODES rail.
          Read the header and DETAIL without pressing anything.

      PASS
          The header reads `know · know-cli · 64/179 nodes   data-model:parsed-graph`
          and DETAIL shows `data-model:parsed-graph`, `REFERENCE`, and the
          description beginning `Typed entity map keyed by full ID`. The rail lists
          entities starting `▌action    Add Entity` — correct, since the reference
          is not in this filter view.

      FAIL
          DETAIL showing `action:add-entity` or any other node, with the header
          naming it too. That is `--entity` being accepted and then silently
          discarded, landing you somewhere unrelated with no error.

      THEN
          Press `q`.

- [ ] The type-filter checklist can actually be applied

      RUN
          ./know/know viz tui --type feature

      LOOK AT
          The header reads
          `know · know-cli · 29/179 nodes · filter 1 types   feature:args-injection`.
          Press `t`, then Space to tick the highlighted type, then Enter. Read the
          header again.

      PASS
          The overlay closes and the header reads
          `know · know-cli · 40/179 nodes · filter 2 types   feature:args-injection`
          — one more type ticked, eleven more nodes in the rail.

      FAIL
          The overlay staying open after Enter, or closing with the header still
          reading `29/179 nodes · filter 1 types`. The overlay's own title says
          "enter applies", so a dead Enter leaves Esc-cancel as the only exit and
          the checklist can never do anything.

          `--type feature` is used here rather than `--refs` on purpose: it starts
          on a short node id, so the counts stay in the header where you can read
          them. With a long id the header drops the statistics to keep the id,
          and there is nothing numeric left to compare.

      THEN
          Press `q`.

- [ ] A list-shaped reference shows its entries, not "no description"

      RUN
          ./know/know viz tui --refs

      LOOK AT
          Press `/`, type `dashboard-impl`, press Enter. Then read the DETAIL pane.
          Every `implementation:*` reference in this graph is a bare JSON list
          rather than an object — 29 of the 115 references here.

      PASS
          DETAIL reads `implementation:spec-dashboard-impl`, then `REFERENCE`, then
          `1 entry`, then an indented `graph-link:src.server`.

      FAIL
          `no description` under `REFERENCE`, with no entry listed. That was the
          original behaviour: a quarter of this graph's references rendered empty
          because a non-object payload was being discarded during extraction.

      THEN
          Press `q`.

- [ ] Drilling into a neighbour moves there, and backspace returns

      RUN
          ./know/know viz tui --entity feature:spec-dashboard --refs

      LOOK AT
          Press Tab twice — focus steps NODES, DETAIL, NEIGHBOURS, and NEIGHBOURS
          takes the heavy accented border. Press `j` twice, then Enter. Read the
          header. Then press Backspace and read the header again.

      PASS
          After Enter the header reads
          `know   acceptance-criterion:dashboard-validation` and DETAIL shows that
          node. The node-count statistics disappear from the header here — that is
          deliberate: this id is long enough that both will not fit in 80 columns,
          and the id takes precedence. After Backspace the header returns to
          `know · know-cli · 179/179 nodes · refs   feature:spec-dashboard`.

      FAIL
          After Enter, a header reading `know · know-cli · 179/179 nodes · refs`
          with no node id after it — the id ellipsized off the right edge, so the
          header stops saying where you are exactly when you have moved. Also
          failing: `j` in the NEIGHBOURS pane moving nothing, or the highlight
          sitting on the `USES ▸` header row rather than on a node.

      THEN
          Press `q`.

- [ ] The navigator never writes to the graph

      RUN
          shasum -a256 .ai/know/spec-graph.json

      LOOK AT
          Note the hash. Then run `./know/know viz tui --refs`, press
          `j j j`, Tab, Enter, `r`, `q`. Then run the shasum command again.

      PASS
          The two hashes are identical. On this tree that is
          `4e3587b1933d7f2097221e66f5828fd9ba750209beb4e1f6fec34fe80e0ee317`, though
          only equality between the two runs matters.

      FAIL
          Any difference. The navigator is specified read-only and has no mutation
          path; a changed hash means one exists.

- [ ] It refuses to run without a terminal, instead of emitting escape codes

      RUN
          ./know/know viz tui | cat

      LOOK AT
          The output, and the exit code via `echo $?` on the next line.

      PASS
          Two lines — `✗ 'viz tui' needs an interactive terminal.` and a dim hint
          suggesting `know viz tree` — and nothing else. No bracket sequences, no
          box-drawing characters.

      FAIL
          Escape sequences or partial box-drawing in the piped output, or the
          command hanging and needing Ctrl-C.

- [ ] Below 80 columns the layout drops the right column but keeps your position

      RUN
          tmux new-session -d -s narrowcheck -x 60 -y 20 -c "$PWD" && tmux send-keys -t narrowcheck "./know/know viz tui --type feature" Enter && sleep 10 && tmux capture-pane -t narrowcheck -p | head -3

      LOOK AT
          The first line of the captured output.

      PASS
          `know  feature:args-injection` — the node id is present and the
          node-count statistics have been dropped to make room for it. Below it,
          the NODES rail spans the full 60 columns and no DETAIL pane is drawn.

      FAIL
          A first line reading `know · know-cli · 29/179 nodes · filter 1 types`
          with the node id cut off the right edge. Narrow mode exists to preserve
          the one thing that line would then be losing.

      THEN
          tmux kill-session -t narrowcheck

- [ ] Colour is off under NO_COLOR and the layout still reads

      RUN
          tmux new-session -d -s colourcheck -x 80 -y 24 -c "$PWD" && tmux send-keys -t colourcheck "NO_COLOR=1 LANG=C ./know/know viz tui --type feature" Enter && sleep 10 && tmux capture-pane -t colourcheck -p | head -6

      LOOK AT
          The captured rows.

      PASS
          The header reads
          `know · know-cli · 29/179 nodes · filter 1 types   feature:args-injection`
          and the rail lists features one per line, e.g.
          `feature   $ARGUMENTS in Sl…`. The box-drawing borders are intact.
          The selected row carries a `▌` in its gutter — here
          `┃ ▌feature   $ARGUMENTS in Sl…` — so selection stays legible with no
          colour to rely on. A `grep -c '▌'` over the capture returns 2: one for
          the selected row in each of the two list panes.

      FAIL
          Missing borders, rows collapsing into each other, or no `▌` anywhere,
          which would leave selection signalled only by a grey tint.

      THEN
          tmux kill-session -t colourcheck

- [ ] Workflow entities are no longer rendered as if they were references

      RUN
          ./know/know viz tui --type workflow

      LOOK AT
          This repository's own graph contains no workflow entities, so the rail
          will be empty — that is expected and is not the check. The check is the
          colour change this task made to the shared theme, which is visible in any
          graph that does have workflows.

      PASS
          The command starts. The header reads
          `know · know-cli · 0/179 nodes · filter 1 types`, the NODES rail is empty,
          and DETAIL reads `no selection`. In a graph that does contain workflows, a
          workflow row renders bold magenta rather than dim grey, and `viz dot`
          draws it as a hexagon instead of a box.

      FAIL
          The command erroring rather than showing an empty list.

      THEN
          Press `q`.

### Decisions needing you

- **`--depth` is not implemented, and `-e/--entity` means something different
  here.** In `viz tree` the flags mean "focus a subgraph" and "limit traversal
  depth"; in `viz tui`, `--entity` means "start the cursor here" and there is no
  `--depth`, because navigation is one hop at a time and a depth limit has nothing
  to bound. Same flag name, different semantics, and one flag from the family
  missing. Say if you would rather `--depth` seeded a bounded neighbourhood view.

- **`--type data-model` alone shows nothing; it needs `--refs` as well.** This
  matches `viz tree --type data-model`, which also shows nothing, because the
  shared extraction gates references on `--refs` before applying the type filter.
  The navigator originally did the friendlier thing and showed the references —
  that was a divergence from the rest of `viz`, and the brief pinned parity, so it
  was removed. The friendlier behaviour would be a change to
  `BaseVisualizer.extract()` affecting every visualizer at once.

- **`--from`/`--to` has no separate in-TUI control.** A level range resolves to a
  set of entity types, so it seeds the `t` checklist instead of getting a second
  control that could disagree with it. If you want the range adjustable live, as a
  range rather than as types, that is a follow-up.

- **The NEIGHBOURS pane ignores the type filter.** The NODES rail respects
  `--type`/`--from`/`--to`; the neighbour pane always shows the complete one-hop
  neighbourhood. The reasoning is that hiding a real dependency behind a list filter
  misreports the graph, and that `--type feature` plus a data-model detail pane
  cannot both work otherwise. Say if you would rather it filtered.

- **`know check validate` fails on `main`**, with 23 invalid dependencies predating
  this task — for example `component:chat-panel → component:graph-parser`, where
  `component` may only depend on `operation`. This task neither caused nor fixed
  them, and the verifier pins the count rather than requiring zero. Worth its own
  obligation.
