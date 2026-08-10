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


@pytest.mark.asyncio
async def test_app_navigates_and_keeps_a_back_stack(graph_path):
    from src.tui.app import NavigatorApp
    from src.tui.widgets import NeighbourPane

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True,
                       start="feature:checkout")
    async with app.run_test(size=(80, 24)) as pilot:
        assert app.current == "feature:checkout"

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
    from src.tui.app import NavigatorApp
    from src.tui.widgets import DetailPane

    app = NavigatorApp(GraphManager(str(graph_path)), include_refs=True)
    async with app.run_test(size=(80, 24)) as pilot:
        app.goto("data-model:order")
        await pilot.pause()
        shown = app.query_one("#detail", DetailPane).rendered_text

        # The whole description, not a truncated list row.
        assert "Order schema: id, line items, totals, tax, status." in shown
        # And the fields beyond `description`, which references really do carry.
        assert "STATUS" in shown and "stable" in shown
        assert "models/order.py" in shown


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
