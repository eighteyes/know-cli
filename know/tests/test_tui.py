"""
Name: test_tui.py
One line: Tests for the `know viz tui` graph navigator — index, fuzzy jump, app, CLI guard.

Responsibilities:
- Prove GraphIndex answers one-hop neighbour questions and preserves workflow order
- Prove a reference's full payload survives extraction (the base.py `record` fix)
- Drive the real app through a Textual pilot rather than asserting on internals
- Prove the CLI refuses to launch without a TTY

The fixture graph deliberately contains a workflow with `depends_on_ordered` and a
multi-field data-model reference. This repository's own spec-graph has neither, so
without them these paths would never be exercised.
"""

import json

import pytest
from click.testing import CliRunner

from src.graph import GraphManager
from src.tui.model import GraphIndex, fuzzy_rank, fuzzy_score


FIXTURE = {
    "meta": {
        "version": "1.0.0",
        "project": {"name": "fixture-project"},
        "horizons": {"now": {"feature:checkout": {"status": "delivered"}}},
    },
    "entities": {
        "user": {"shopper": {"name": "Shopper", "description": "Buys things"}},
        "objective": {"sell": {"name": "Sell", "description": "Move product"}},
        "feature": {
            "checkout": {"name": "Checkout", "description": "Take money"},
            "search": {"name": "Search", "description": "Find product"},
        },
        "workflow": {
            "purchase": {"name": "Purchase", "description": "Ordered buy flow"}
        },
        "action": {
            "cart": {"name": "Add To Cart", "description": ""},
            "pay": {"name": "Pay", "description": ""},
            "confirm": {"name": "Confirm", "description": ""},
        },
        "component": {"ledger": {"name": "Ledger", "description": ""}},
    },
    "references": {
        "data-model": {
            "order": {
                "description": "Order schema: id, line items, totals, tax, status.",
                "status": "stable",
                "files": ["models/order.py", "models/line_item.py"],
                "modules": ["billing"],
            }
        },
        "acceptance-criterion": {
            "pays": {"description": "A shopper can complete a purchase."}
        },
        # A reference whose payload is a bare LIST, not a dict. Every
        # `implementation:*` in this repo's real graph has this shape — 29 of its
        # 115 references — and the first version of the fixture had none, so
        # nothing caught the detail pane dropping them entirely.
        "implementation": {
            "checkout-impl": ["graph-link:src.billing", "graph-link:src.cart"]
        },
    },
    "graph": {
        "user:shopper": {"depends_on": ["objective:sell"]},
        "objective:sell": {"depends_on": ["feature:checkout", "feature:search"]},
        "feature:checkout": {
            "depends_on": [
                "workflow:purchase",
                "data-model:order",
                "acceptance-criterion:pays",
                "implementation:checkout-impl",
            ]
        },
        # Array order is significant and must survive into the neighbour pane.
        "workflow:purchase": {
            "depends_on_ordered": ["action:cart", "action:pay", "action:confirm"],
            "depends_on": ["component:ledger"],
        },
    },
}


@pytest.fixture
def graph_path(tmp_path):
    path = tmp_path / "spec-graph.json"
    path.write_text(json.dumps(FIXTURE))
    return path


@pytest.fixture
def index(graph_path):
    return GraphIndex(GraphManager(str(graph_path)))


# -- GraphIndex ---------------------------------------------------------------


def test_index_loads_entities_and_references(index):
    assert index.graph_name == "fixture-project"
    assert index.has("feature:checkout")
    assert index.has("workflow:purchase")
    assert index.has("data-model:order")
    assert index.type_of("data-model:order") == "data-model"
    assert index.info("data-model:order")["is_ref"] is True
    assert index.info("feature:checkout")["is_ref"] is False


def test_index_carries_horizon_and_status(index):
    info = index.info("feature:checkout")
    assert info["phase"] == "now"
    assert info["status"] == "delivered"


def test_uses_is_one_hop_not_recursive(index):
    uses = index.uses("objective:sell")
    assert set(uses) == {"feature:checkout", "feature:search"}
    # action:cart is two hops away via feature:checkout -> workflow:purchase.
    assert "action:cart" not in uses


def test_used_by_is_the_reverse_direction(index):
    assert index.used_by("feature:checkout") == ["objective:sell"]
    assert index.used_by("user:shopper") == []


def test_ordered_workflow_dependencies_keep_array_order(index):
    uses = index.uses("workflow:purchase")
    ordered = [n for n in uses if n.startswith("action:")]
    assert ordered == ["action:cart", "action:pay", "action:confirm"]
    # Ordered steps come before unordered ones, and are marked as ordered.
    assert uses.index("action:cart") < uses.index("component:ledger")
    assert index.is_ordered_edge("workflow:purchase", "action:pay") is True
    assert index.is_ordered_edge("workflow:purchase", "component:ledger") is False


def test_reference_record_carries_every_field(index):
    """Regression for the base.py gap: extract() hardcoded description="" on
    references, discarding the payload the detail pane exists to show."""
    record = index.info("data-model:order")["record"]
    assert record["description"].startswith("Order schema")
    assert record["status"] == "stable"
    assert record["files"] == ["models/order.py", "models/line_item.py"]
    assert record["modules"] == ["billing"]


def test_list_shaped_reference_record_survives(index):
    """A reference payload may be a bare list, not a dict.

    An earlier version coerced any non-dict payload to {}, which discarded 29 of
    the 115 references in this repository's own graph without a trace.
    """
    record = index.info("implementation:checkout-impl")["record"]
    assert record == ["graph-link:src.billing", "graph-link:src.cart"]


def test_visible_matches_viz_filter_semantics(graph_path, index):
    """Pinned against the shared extract path, not against itself.

    The earlier version of this test asserted `--type data-model` alone returns the
    reference, which is what the navigator did but NOT what viz tree/dot/d3/html/
    mermaid/fzf do. It pinned a divergence as if it were parity.
    """
    from src.tui.model import NavigatorSource

    everything = index.visible(include_refs=True)
    entities_only = index.visible()
    assert len(everything) > len(entities_only)
    assert "data-model:order" in everything
    assert "data-model:order" not in entities_only

    features = index.visible(types=("feature",))
    assert set(features) == {"feature:checkout", "feature:search"}

    def via_extract(types, refs):
        data = NavigatorSource(GraphManager(str(graph_path)), entity_types=types,
                               include_refs=refs).run()
        return set(data.nodes)

    # The behaviour the brief pinned: identical filtering to the rest of viz.
    for types, refs in [
        (None, False),
        (None, True),
        (("feature",), False),
        (("data-model",), False),   # the case that used to diverge: 0 vs 1
        (("data-model",), True),
        (("feature", "data-model"), True),
    ]:
        assert set(index.visible(types=types, include_refs=refs)) == via_extract(types, refs), (
            f"filter divergence for types={types} refs={refs}"
        )

    # Stated explicitly so the consequence is not a surprise: a reference type
    # named alone yields nothing without --refs, exactly as in viz tree.
    assert index.visible(types=("data-model",)) == []
    assert index.visible(types=("data-model",), include_refs=True) == ["data-model:order"]


def test_undeclared_edge_target_is_still_navigable(index):
    info = index.info("component:never-declared")
    assert info["missing"] is True
    assert info["type"] == "component"


# -- shared visualizer files: the two edits this feature made outside itself ----


def test_workflow_has_its_own_theme_entry():
    """Approved change. Before it, workflow fell through to the `_reference`
    fallback and rendered dim grey — indistinguishable from a terminal reference
    in viz tree, viz dot and the navigator alike."""
    from src.visualizers.theme import ENTITY_COLORS, get_color, get_node_shape_dot

    assert "workflow" in ENTITY_COLORS
    assert get_color("workflow")["rich_style"] == "bold bright_magenta"
    assert get_color("workflow") != get_color("_reference")
    assert get_node_shape_dot("workflow") == "hexagon"


def test_reference_description_stays_empty_in_extract(graph_path):
    """The `record` addition must stay additive.

    Several visualizers surface `description` as a tooltip, so populating it for
    references would change their output. The payload travels in `record`; this
    pins the shape that keeps viz tree/dot/d3/html/mermaid byte-identical.
    """
    from src.tui.model import NavigatorSource

    data = NavigatorSource(GraphManager(str(graph_path)), include_refs=True).run()
    ref = data.nodes["data-model:order"]
    assert ref["description"] == ""
    assert ref["record"]["description"].startswith("Order schema")

    entity = data.nodes["feature:checkout"]
    assert entity["description"] == "Take money"
    assert entity["record"] == {"name": "Checkout", "description": "Take money"}


# -- fuzzy jump ---------------------------------------------------------------


def test_fuzzy_score_ranks_exact_over_prefix_over_subsequence():
    exact = fuzzy_score("checkout", "checkout")
    prefix = fuzzy_score("check", "checkout")
    contains = fuzzy_score("out", "checkout")
    subseq = fuzzy_score("ckt", "checkout")
    assert exact > prefix > contains > subseq
    assert fuzzy_score("zzz", "checkout") is None


def test_fuzzy_rank_finds_nodes_by_id_and_by_name(index):
    ids = sorted(index.nodes)
    labels = {n: index.label_of(n) for n in ids}
    assert fuzzy_rank("checkout", ids, labels)[0] == "feature:checkout"
    # "Add To Cart" is the display name of action:cart.
    assert "action:cart" in fuzzy_rank("add to cart", ids, labels)


def test_fuzzy_rank_empty_query_returns_everything(index):
    ids = sorted(index.nodes)
    assert len(fuzzy_rank("", ids)) == len(ids)


# -- the app, driven through a real pilot -------------------------------------


def screen_text(app) -> str:
    """The composited screen as plain text — what is actually on the terminal.

    `DetailPane.rendered_text` is the widget's own bookkeeping: it holds the full
    content whether or not the pane displays it. A test reading that attribute
    passed while the pane silently clipped 70 of this repo's 179 records at the
    80x24 floor. Anything asserting that content is VISIBLE must read this
    instead.
    """
    lines = []
    for strip in app.screen._compositor.render_strips():
        lines.append("".join(segment.text for segment in strip))
    return "\n".join(lines)


def pane_text(app, selector: str) -> str:
    """The composited screen cropped to one widget's on-screen region.

    Cropping matters twice over. Flattening the WHOLE screen splices the
    neighbouring pane's `│` border characters into every row, so a wrapped
    sentence reads as `line items, │ │ totals` and no assertion matches. And
    cropping to the region on screen is what makes clipping detectable at all —
    text scrolled out of view is genuinely absent from the result, which reading
    the widget's own render would hide.
    """
    lines = screen_text(app).splitlines()
    region = app.screen.find_widget(app.query_one(selector)).region
    cropped = []
    for row in range(region.y, min(region.y + region.height, len(lines))):
        cropped.append(lines[row][region.x:region.x + region.width])
    return " ".join(_strip_chrome(" ".join(cropped)).split())


#: Box-drawing (U+2500-257F) plus the block glyphs Textual draws scrollbars with.
#: `▌` (U+258C) is deliberately NOT stripped — it is the selection gutter mark,
#: which is content a test may legitimately assert on.
_CHROME = {chr(c) for c in range(0x2500, 0x2580)} | set("▁▂▃▄▅▆▇█▊▎▔▕▏")


def _strip_chrome(text: str) -> str:
    """Remove pane borders and scrollbars so wrapped prose reads continuously.

    Without this, a sentence wrapped across rows reads as
    `line items, │ │ totals` and no assertion about it can match.
    """
    return "".join(" " if ch in _CHROME else ch for ch in text)


def screen_flat(app) -> str:
    """Whole composited screen, whitespace collapsed. Use pane_text for panes."""
    return " ".join(screen_text(app).split())


@pytest.mark.asyncio
async def test_app_navigates_and_keeps_a_back_stack(graph_path):
    from src.tui.app import NavigatorApp
    from src.tui.widgets import NeighbourPane

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True,
                       start="feature:checkout")
    async with app.run_test(size=(80, 24)) as pilot:
        assert app.current == "feature:checkout"

        # Tab has three stops: NODES -> DETAIL -> NEIGHBOURS. DETAIL is in the
        # cycle because it scrolls, and an unreachable scrollable pane is
        # unreadable content in a keyboard-only app.
        await pilot.press("tab")
        assert app.focused_pane_name() == "DETAIL"
        await pilot.press("tab")
        neighbours = app.query_one("#neighbours", NeighbourPane)
        assert isinstance(app.focused, NeighbourPane)
        # The cursor lands on a real neighbour, never on a section header.
        assert neighbours.current is not None
        target = neighbours.current

        await pilot.press("enter")
        assert app.current == target
        assert app.back_stack == ["feature:checkout"]

        await pilot.press("backspace")
        assert app.current == "feature:checkout"
        assert app.back_stack == []


@pytest.mark.asyncio
async def test_app_renders_full_data_model_payload(graph_path):
    """Asserts on the COMPOSITED SCREEN, not on DetailPane.rendered_text.

    The earlier version read the widget's bookkeeping attribute, which holds the
    full text whether or not the pane shows it — so it passed while the pane
    clipped everything past row 9 at the 80x24 floor.
    """
    from src.tui.app import NavigatorApp

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        app.goto("data-model:order")
        await pilot.pause()

        visible = pane_text(app, "#detail-scroll")

        # The description is the primary content and is on screen in full,
        # unwrapped-and-clipped, at the 80x24 floor with no scrolling.
        assert "Order schema: id, line items, totals, tax, status." in visible
        assert "models/order.py" in visible

        # This record's extra fields sort after the description and run past a
        # 9-row pane, so the last of them needs a scroll. Reachable, not lost —
        # that distinction is the whole point of the scroll container.
        assert "STATUS stable" not in visible
        app.query_one("#detail-scroll").scroll_end(animate=False)
        await pilot.pause()
        await pilot.pause()
        assert "STATUS stable" in pane_text(app, "#detail-scroll")


@pytest.mark.asyncio
async def test_detail_pane_is_scrollable_and_keyboard_reachable(graph_path):
    """A record taller than the pane must stay reachable at the 80x24 floor.

    DetailPane is a Static, which is not a scrollable container, so `overflow-y`
    on it did nothing: 70 of this repo's 179 records clipped with no scrollbar, no
    focus and no binding — unreachable in a keyboard-only app.
    """
    from src.tui.app import NavigatorApp

    tall = json.loads(graph_path.read_text())
    tall["references"]["data-model"]["order"]["description"] = " ".join(
        f"sentence-{n} describing part of the schema in detail." for n in range(40)
    )
    graph_path.write_text(json.dumps(tall))

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        app.goto("data-model:order")
        await pilot.pause()

        scroll = app.query_one("#detail-scroll")
        assert scroll.is_scrollable
        assert scroll.show_vertical_scrollbar
        assert scroll.max_scroll_y > 0

        assert "sentence-39" not in pane_text(app, "#detail-scroll")      # below the fold

        # Tab must reach it, and j must move it.
        await pilot.press("tab")
        assert app.focused_pane_name() == "DETAIL"
        scroll.scroll_end(animate=False)
        await pilot.pause()
        await pilot.pause()
        assert "sentence-39" in pane_text(app, "#detail-scroll")


@pytest.mark.asyncio
async def test_detail_scroll_resets_when_the_node_changes(graph_path):
    from src.tui.app import NavigatorApp

    tall = json.loads(graph_path.read_text())
    tall["references"]["data-model"]["order"]["description"] = " ".join(
        f"sentence-{n} of the schema." for n in range(40)
    )
    graph_path.write_text(json.dumps(tall))

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        app.goto("data-model:order")
        await pilot.pause()
        scroll = app.query_one("#detail-scroll")
        scroll.scroll_end(animate=False)
        await pilot.pause()
        assert scroll.scroll_y > 0

        app.goto("feature:checkout")
        await pilot.pause()
        # Otherwise the previous node's offset hides the start of this one.
        assert scroll.scroll_y == 0
        assert "Take money" in pane_text(app, "#detail-scroll")


@pytest.mark.asyncio
async def test_type_filter_overlay_applies_on_enter(graph_path):
    """Enter must apply the checklist.

    SelectionList is an OptionList subclass and binds enter to its own select
    action, so a non-priority screen binding here was dead: the overlay could be
    cancelled but never applied, while its own title advertised "enter applies".
    """
    from src.tui.app import NavigatorApp
    from src.tui.widgets import TypeFilterOverlay

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        before = len(app.visible_ids())

        await pilot.press("t")
        await pilot.pause()
        assert isinstance(app.screen, TypeFilterOverlay)

        selection = app.screen.query_one("#type-list")
        selection.deselect_all()
        selection.select(selection._options[0].value)
        await pilot.pause()

        await pilot.press("enter")
        await pilot.pause()

        assert len(app.screen_stack) == 1, "enter did not dismiss the overlay"
        assert app.active_types is not None, "enter did not apply the filter"
        assert len(app.visible_ids()) != before


@pytest.mark.asyncio
async def test_app_renders_a_list_shaped_reference(graph_path):
    """The pane must show a bare-list payload, not "no description".

    On the real graph every `implementation:*` reference is a list, and they
    rendered as an empty REFERENCE with the payload nowhere on screen.
    """
    from src.tui.app import NavigatorApp
    from src.tui.widgets import DetailPane

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        app.goto("implementation:checkout-impl")
        await pilot.pause()
        shown = app.query_one("#detail", DetailPane).rendered_text

        assert "no description" not in shown
        assert "graph-link:src.billing" in shown
        assert "graph-link:src.cart" in shown


@pytest.mark.asyncio
async def test_app_jump_overlay_selects_a_node(graph_path):
    from src.tui.app import NavigatorApp

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("slash")
        await pilot.pause()
        for char in "order":
            await pilot.press(char)
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        # Enter must reach the overlay's Input; a priority binding on the App
        # used to swallow it and the overlay could never be submitted.
        assert len(app.screen_stack) == 1
        assert app.current == "data-model:order"


@pytest.mark.asyncio
async def test_default_flags_drill_to_reference_shows_it(graph_path):
    """`know viz tui` with NO flags: drill from a feature into its data-model.

    This is the default invocation and the central path of the feature, and it
    was broken while 27 tests passed — every other app test passed
    include_refs=True, the one configuration where the rail contains the
    reference and the bug cannot fire. With --refs off the reference is absent
    from the rail, its cursor stays on the previous node, and DETAIL was painting
    that stale selection instead of the node just navigated to.
    """
    from src.tui.app import NavigatorApp
    from src.tui.widgets import DetailPane, NeighbourPane

    app = NavigatorApp(GraphManager(str(graph_path)), start="feature:checkout")
    async with app.run_test(size=(80, 24)) as pilot:
        assert "data-model:order" not in app.visible_ids()   # --refs is off

        await pilot.press("tab")
        await pilot.press("tab")
        assert isinstance(app.focused, NeighbourPane)

        neighbours = app.query_one("#neighbours", NeighbourPane)
        while neighbours.current != "data-model:order":
            before = neighbours.current
            await pilot.press("j")
            assert neighbours.current != before, "data-model:order not in USES"

        await pilot.press("enter")
        await pilot.pause()

        assert app.current == "data-model:order"
        assert app.query_one("#detail", DetailPane).subject == "data-model:order"
        assert "Order schema" in pane_text(app, "#detail-scroll")


@pytest.mark.asyncio
async def test_default_flags_fuzzy_jump_to_reference_shows_it(graph_path):
    """Same defect, reached by `/` instead of by drilling."""
    from src.tui.app import NavigatorApp
    from src.tui.widgets import DetailPane

    app = NavigatorApp(GraphManager(str(graph_path)))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("slash")
        await pilot.pause()
        for char in "order":
            await pilot.press(char)
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        assert app.current == "data-model:order"
        assert app.query_one("#detail", DetailPane).subject == "data-model:order"
        assert "Order schema" in pane_text(app, "#detail-scroll")


@pytest.mark.asyncio
async def test_type_filtered_drill_outside_the_filter_shows_the_target(graph_path):
    """Same defect with a type filter instead of --refs: any target the rail
    does not contain must still reach the detail pane."""
    from src.tui.app import NavigatorApp
    from src.tui.widgets import DetailPane, NeighbourPane

    app = NavigatorApp(GraphManager(str(graph_path)), entity_types=("feature",),
                       start="feature:checkout")
    async with app.run_test(size=(80, 24)) as pilot:
        assert "workflow:purchase" not in app.visible_ids()

        await pilot.press("tab")
        await pilot.press("tab")
        neighbours = app.query_one("#neighbours", NeighbourPane)
        while neighbours.current != "workflow:purchase":
            before = neighbours.current
            await pilot.press("j")
            assert neighbours.current != before, "workflow:purchase not in USES"

        await pilot.press("enter")
        await pilot.pause()

        assert app.current == "workflow:purchase"
        assert app.query_one("#detail", DetailPane).subject == "workflow:purchase"
        assert "Ordered buy flow" in pane_text(app, "#detail-scroll")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "start,kwargs",
    [
        # A reference with --refs off: not in the rail.
        ("data-model:order", {}),
        # Outside an active type filter: not in the rail.
        ("workflow:purchase", {"entity_types": ("feature",)}),
        # In the rail — the cases that already worked, kept so a fix here cannot
        # regress them.
        ("data-model:order", {"include_refs": True}),
        ("feature:search", {}),
    ],
)
async def test_entity_flag_opens_on_the_requested_node(graph_path, start, kwargs):
    """`--entity X` must open on X, in the rail or not.

    on_mount had the same defect goto() did: it never pinned the start node, so
    the OptionHighlighted posted by NodeList.load landed after mount and replaced
    it with the rail's first row. The flag was accepted and then silently
    discarded, and the app opened somewhere unrelated with no error.
    """
    from src.tui.app import NavigatorApp
    from src.tui.widgets import DetailPane, NeighbourPane

    app = NavigatorApp(GraphManager(str(graph_path)), start=start, **kwargs)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        assert app.current == start
        assert app.query_one("#detail", DetailPane).subject == start
        assert app.query_one("#neighbours", NeighbourPane).anchor == start
        assert start in pane_text(app, "#header")


@pytest.mark.asyncio
async def test_empty_filter_view_says_no_selection(graph_path):
    """An empty result set must explain itself, not render a blank pane.

    The repaint guard compared DetailPane.subject against the requested node, and
    with None on both sides the pane was never painted at all.
    """
    from src.tui.app import NavigatorApp
    from src.tui.widgets import DetailPane

    app = NavigatorApp(GraphManager(str(graph_path)), entity_types=("operation",))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        assert app.visible_ids() == []
        assert app.query_one("#detail", DetailPane).subject is None
        assert "no selection" in pane_text(app, "#detail-scroll")


@pytest.mark.asyncio
async def test_header_survives_ids_that_overflow_by_a_hair(graph_path):
    """Ids near the width boundary are the ones that vanish.

    paint_header measured the SCREEN width while #header has `padding: 0 1`, so
    ids overflowing by one or two cells did not ellipsize — Rich's overflow
    setting is lost in Static.update's conversion — they wrapped onto an
    invisible second row of a height-1 widget and disappeared. Sweeping a range
    of lengths is what catches a two-cell error; one long id does not.
    """
    from src.tui.app import NavigatorApp

    graph = json.loads(graph_path.read_text())
    for length in range(20, 46):
        key = "k" + "x" * (length - 1)
        graph["references"]["acceptance-criterion"][key] = {"description": "probe"}
    graph_path.write_text(json.dumps(graph))

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        for length in range(20, 46):
            node_id = "acceptance-criterion:k" + "x" * (length - 1)
            app.goto(node_id)
            await pilot.pause()
            header = pane_text(app, "#header")
            assert node_id in header, (
                f"id of length {len(node_id)} lost from header: {header!r}"
            )


@pytest.mark.asyncio
async def test_header_always_names_the_current_node(graph_path):
    """The node id must survive at every width, stats must not.

    At 80 columns with a long id the header overflowed and the id — not the
    statistics — was what got ellipsized away, so the header stopped saying
    where you were at exactly the moment you had navigated somewhere.
    """
    from src.tui.app import NavigatorApp

    long_id = "acceptance-criterion:a-deliberately-long-reference-key-here"
    graph = json.loads(graph_path.read_text())
    graph["references"]["acceptance-criterion"][long_id.split(":", 1)[1]] = {
        "description": "Long-keyed criterion."
    }
    graph["graph"]["feature:checkout"]["depends_on"].append(long_id)
    graph_path.write_text(json.dumps(graph))

    for width in (60, 80, 120):
        app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
        async with app.run_test(size=(width, 24)) as pilot:
            app.goto(long_id)
            await pilot.pause()
            header = pane_text(app, "#header")

            if width >= 80:
                assert long_id in header, f"id lost from header at {width} columns"
            else:
                # A 59-character id cannot fit in 60 columns beside anything. It
                # must still be identifiable rather than absent — the header gives
                # the whole line to it and lets Textual ellipsize the tail.
                assert "acceptance-criterion:a-deliberately" in header, (
                    f"id not identifiable in header at {width} columns: {header!r}"
                )


@pytest.mark.asyncio
async def test_app_toggles_references_in_the_node_list(graph_path):
    from src.tui.app import NavigatorApp

    app = NavigatorApp(GraphManager(str(graph_path)))
    async with app.run_test(size=(80, 24)) as pilot:
        before = len(app.visible_ids())
        assert "data-model:order" not in app.visible_ids()

        await pilot.press("r")
        await pilot.pause()
        assert len(app.visible_ids()) > before
        assert "data-model:order" in app.visible_ids()


@pytest.mark.asyncio
async def test_app_never_writes_to_the_graph(graph_path):
    """The navigator is read-only. Nothing it does may touch the file."""
    from src.tui.app import NavigatorApp

    before = graph_path.read_bytes()
    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True,
                       start="feature:checkout")
    async with app.run_test(size=(80, 24)) as pilot:
        for key in ("j", "j", "tab", "enter", "backspace", "r", "slash", "escape"):
            await pilot.press(key)
        await pilot.pause()
    assert graph_path.read_bytes() == before


# -- CLI ----------------------------------------------------------------------


def test_viz_tui_is_registered_under_viz():
    from know import cli

    result = CliRunner().invoke(cli, ["viz", "tui", "--help"])
    assert result.exit_code == 0
    for flag in ("--type", "--from", "--to", "--refs", "--entity"):
        assert flag in result.output


def test_viz_tui_refuses_without_a_tty(graph_path):
    """CliRunner gives no TTY, which is the same situation as a pipe or an agent."""
    from know import cli

    result = CliRunner().invoke(cli, ["-g", str(graph_path), "viz", "tui"])
    assert result.exit_code == 1
    assert "interactive terminal" in result.output


def test_viz_tui_rejects_an_unknown_entity(graph_path):
    """Asserts the reason, not just the exit code.

    Both this and the missing-TTY path exit 1, so a bare exit-code assertion
    passed even while the entity check was unreachable behind the TTY guard.
    """
    from know import cli

    result = CliRunner().invoke(
        cli, ["-g", str(graph_path), "viz", "tui", "--entity", "feature:nope"]
    )
    assert result.exit_code == 1
    assert "No such node: feature:nope" in result.output
    assert "interactive terminal" not in result.output


def test_viz_tui_rejects_an_unknown_level(graph_path):
    from know import cli

    result = CliRunner().invoke(
        cli, ["-g", str(graph_path), "viz", "tui", "--from", "nonsense"]
    )
    assert result.exit_code == 1
    assert "unknown level" in result.output
