"""
Name: app.py
One line: The know graph navigator — a read-only, keyboard-driven Textual app.

Responsibilities:
- Compose the node rail, detail pane and neighbour pane, and keep them in step
- Own navigation: focus cycling, the back stack, and jumping to a node
- Own the live filters (entity type, references) and the three overlays
- Refuse to mutate the graph under any keystroke
"""

from pathlib import Path
from typing import List, Optional, Sequence

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Static

from .model import GraphIndex
from .widgets import (
    DetailPane,
    HelpOverlay,
    JumpOverlay,
    NeighbourPane,
    NodeList,
    TypeFilterOverlay,
)


class NavigatorApp(App):
    """Read-only navigator over a know graph.

    Stance is operator dashboard: dense, three panes, no decorative whitespace.
    Blocked at an 80x24 floor; below 80 columns the right column is hidden and the
    node rail takes the full width, with the current node named in the header so
    nothing disappears silently.
    """

    CSS_PATH = str(Path(__file__).with_name("navigator.tcss"))
    TITLE = "know navigator"

    BINDINGS = [
        Binding("q", "quit", "quit", show=True),
        Binding("escape", "quit", "quit", show=False),
        Binding("tab", "cycle_focus", "focus", show=False, priority=True),
        # NOT priority. A priority binding on the App is checked before the focused
        # widget, so `enter` never reached the jump overlay's Input and the overlay
        # could not be submitted — the next keystroke was typed into the query
        # instead. Enter arrives here via OptionList's own select -> OptionSelected.
        Binding("enter", "enter_node", "open", show=False),
        Binding("backspace", "go_back", "back", show=False),
        Binding("slash", "jump", "jump", show=False),
        Binding("t", "filter_types", "types", show=False),
        Binding("r", "toggle_refs", "refs", show=False),
        Binding("question_mark", "help", "help", show=False),
        Binding("g", "go_top", "top", show=False),
        Binding("G", "go_bottom", "bottom", show=False),
        Binding("j", "cursor_down", "down", show=False),
        Binding("k", "cursor_up", "up", show=False),
    ]

    def __init__(self, graph_manager, entity_types: Optional[Sequence[str]] = None,
                 include_refs: bool = False, start: Optional[str] = None):
        super().__init__()
        self.index = GraphIndex(graph_manager)
        self.active_types: Optional[List[str]] = list(entity_types) if entity_types else None
        self.include_refs = include_refs
        self.start = start
        self.back_stack: List[str] = []
        self.current: Optional[str] = None
        # Re-entrancy guard for synchronous repaints.
        self._syncing = False
        # The node DETAIL must show until the user actually moves a cursor.
        #
        # Repainting a pane sets its cursor, which POSTS OptionHighlighted — a
        # message delivered after goto() has returned, so a re-entrancy guard
        # cannot catch it. Those late events made the neighbour pane's first row
        # the subject, and DETAIL showed the wrong node on every drill into
        # something absent from the rail. The pin outranks them and is cleared
        # by a genuine cursor keypress.
        self._pinned_subject: Optional[str] = None

    # -- composition ----------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Static(id="header")
        with Horizontal(id="body"):
            yield NodeList(id="nodes")
            with Vertical(id="right"):
                # DetailPane is a Static, which is NOT a scrollable container —
                # `overflow-y: auto` on it does nothing. At the 80x24 floor the
                # pane is 42x9 and 70 of this repo's 179 nodes overflow it,
                # including the data-model the feature exists to show, with no
                # scrollbar and no way to reach the rest. The scroll container is
                # what makes the pane's content actually readable.
                with VerticalScroll(id="detail-scroll"):
                    yield DetailPane(id="detail")
                yield NeighbourPane(id="neighbours")
        yield Static(id="keymap")

    def on_mount(self) -> None:
        nodes = self.query_one("#nodes", NodeList)
        nodes.border_title = "NODES"
        # The title belongs to whatever draws the border, which is now the scroll
        # container rather than the Static inside it.
        self.query_one("#detail-scroll").border_title = "DETAIL"
        self.query_one("#neighbours", NeighbourPane).border_title = "NEIGHBOURS"

        self.reload_list(select=self.start)
        if self.start and self.index.has(self.start):
            self.current = self.start
            # Pin it, exactly as goto() does. Without this, NodeList.load posts an
            # OptionHighlighted that lands after mount and overwrites current with
            # the rail's first row, so `--entity` was silently discarded whenever
            # the requested node was not in the rail — every reference without
            # --refs, and anything outside an active type filter.
            self._pinned_subject = self.start
        nodes.focus()
        self.sync(subject=self.current)

    def on_descendant_focus(self, event) -> None:
        """Repaint the keymap when focus actually lands.

        `action_cycle_focus` calls `focus()` and then `sync()`, but focus has not
        settled by the time sync reads `self.focused`, so the keymap kept naming
        the pane you had just left. Driving it off the focus event removes the
        ordering assumption entirely.
        """
        self.paint_keymap()

    def on_resize(self, event) -> None:
        """Drop the right column below the 80-column floor rather than squeeze it.

        The header keeps naming the current node, so nothing disappears without a
        trace — reflow, never silent truncation.

        Rows carry a width budget baked in at load time, so a resize that changes
        that budget needs a rebuild or the names stay ellipsized to the old width.
        Rebuild only when the budget actually moved; cursors are restored by index.
        """
        self.query_one("#body").set_class(event.size.width < 80, "narrow")
        self.paint_keymap()
        self.paint_header(self.current)
        self.call_after_refresh(self._rebuild_for_width)

    def _rebuild_for_width(self) -> None:
        nodes = self.query_one("#nodes", NodeList)
        if nodes.content_width() != nodes.row_width:
            keep = nodes.highlighted
            nodes.load(self.index, self.visible_ids(), select=self.current)
            if keep is not None and nodes.option_count:
                nodes.highlighted = min(keep, nodes.option_count - 1)

        neighbours = self.query_one("#neighbours", NeighbourPane)
        if neighbours.anchor and neighbours.content_width() != neighbours.row_width:
            keep = neighbours.highlighted
            neighbours.load(self.index, neighbours.anchor)
            if keep is not None and neighbours.option_count:
                neighbours.highlighted = min(keep, neighbours.option_count - 1)

    # -- state ----------------------------------------------------------------

    def visible_ids(self) -> List[str]:
        return self.index.visible(self.active_types, self.include_refs)

    def reload_list(self, select: Optional[str] = None) -> None:
        ids = self.visible_ids()
        self.query_one("#nodes", NodeList).load(self.index, ids, select=select)
        if select and select in ids:
            self.current = select
        elif ids:
            self.current = self.query_one("#nodes", NodeList).current

    def sync(self, subject: Optional[str] = None) -> None:
        """Repaint the detail and neighbour panes.

        `subject` forces what DETAIL shows. goto() passes it explicitly, because
        the node you navigated to is not always the node the rail is highlighting:
        with `--refs` off, a reference is absent from the rail entirely, so the
        rail's cursor stays on the previous node. Deriving the subject from the
        rail alone left DETAIL painting the old node on every drill into a
        reference — the default invocation's central path.
        """
        if self._syncing:
            return
        self._syncing = True
        try:
            self._sync(subject)
        finally:
            self._syncing = False

    def _sync(self, subject: Optional[str]) -> None:
        neighbours = self.query_one("#neighbours", NeighbourPane)

        # Reload the neighbour pane ONLY when the anchor node changes. Rebuilding
        # it on every keystroke clears its options and drops the cursor, which
        # makes the pane impossible to navigate — the first version did exactly
        # that and `j` appeared to do nothing.
        anchor = self.current
        if anchor and getattr(neighbours, "anchor", None) != anchor:
            neighbours.load(self.index, anchor)

        if subject is None:
            subject = self._pinned_subject
        if subject is None:
            focused = self.focused
            if isinstance(focused, NeighbourPane) and focused.current:
                # Browsing the neighbour list previews the row under the cursor.
                subject = focused.current
            elif isinstance(focused, NodeList) and focused.current:
                subject = focused.current
            else:
                subject = self.current

        detail = self.query_one("#detail", DetailPane)
        if detail.subject != subject:
            detail.show(self.index, subject)
            # A new record starts at its top; otherwise the previous node's scroll
            # offset silently hides the beginning of this one.
            self.query_one("#detail-scroll").scroll_home(animate=False)
        self.paint_header(anchor or subject)
        self.paint_keymap()

    def paint_header(self, anchor: Optional[str]) -> None:
        """Header line. The current node id outranks the counts.

        Below the 80-column floor the DETAIL pane is gone, so this line is the only
        thing naming where you are — and the full form does not fit: at 60 columns
        the id was pushed off the right edge, which is the exact loss narrow mode
        exists to prevent. Narrow therefore drops the stats, not the id.
        """
        stats = f" · {self.index.graph_name or 'graph'}"
        stats += f" · {len(self.visible_ids())}/{len(self.index.nodes)} nodes"
        if self.active_types:
            stats += f" · filter {len(self.active_types)} types"
        if self.include_refs:
            stats += " · refs"

        identity = f"   {anchor}" if anchor else ""

        # The id wins. It is measured against the real width and the stats are
        # dropped whenever both will not fit — narrow terminals, but also an 80
        # column terminal with a long node id, where the id was being ellipsized
        # off the right edge and the header silently stopped saying where you
        # were. Losing the id is the one thing this line must never do.
        # Measure against the HEADER WIDGET's usable cells, not the screen's.
        # #header carries `padding: 0 1`, so two columns never render text — and
        # Rich's no_wrap/ellipsis does not survive Static.update's conversion to
        # Textual Content, so an id that overflows by one or two cells does not
        # ellipsize, it wraps onto an invisible second row of a height:1 widget
        # and disappears entirely. Measured: 7 of 179 ids vanished at 80 columns.
        header = self.query_one("#header", Static)
        width = header.content_size.width or (self.size.width - 2)
        text = Text(no_wrap=True, overflow="ellipsis")

        if len("know") + len(stats) + len(identity) <= width:
            text.append("know", style="bold")
            text.append(stats, style="dim")
            text.append(identity)
        elif len("know") + len(identity) <= width:
            text.append("know", style="bold")
            text.append(identity)
        elif anchor:
            # Not even the brand fits beside the id. The whole line goes to the
            # id, ellipsized by Text if it is still too long — a truncated id
            # still tells you where you are; no id at all does not.
            text.append(anchor)
        else:
            text.append("know", style="bold")

        header.update(text)

    #: The keymap line is the only discoverability surface that is always on
    #: screen, so it must never be the thing that gets truncated. The long form
    #: does not fit beside the pane name at the 80-column floor — measured, it
    #: lost "quit" off the right edge — so it is swapped for a short form below
    #: 100 columns rather than clipped.
    KEYMAP_FULL = "  jk nav  ⏎ open  ⌫ back  ⇥ focus  / jump  t types  r refs  ? help  q quit"
    KEYMAP_SHORT = "  jk ⏎ ⌫ ⇥  / jump  t types  r refs  ? help  q quit"

    def focused_pane_name(self) -> str:
        if isinstance(self.focused, NeighbourPane):
            return "NEIGHBOURS"
        scroll = self.query_one("#detail-scroll")
        if self.focused is scroll or (
            self.focused is not None and scroll in getattr(self.focused, "ancestors", [])
        ):
            return "DETAIL"
        return "NODES"

    def paint_keymap(self) -> None:
        where = self.focused_pane_name()
        text = Text(no_wrap=True, overflow="ellipsis")
        text.append(where, style="bold")
        wide = self.size.width >= 100
        text.append(self.KEYMAP_FULL if wide else self.KEYMAP_SHORT, style="dim")
        self.query_one("#keymap", Static).update(text)

    # -- navigation -----------------------------------------------------------

    def goto(self, node_id: Optional[str], push: bool = True) -> None:
        if not node_id or not self.index.has(node_id):
            if not node_id:
                return
        if push and self.current and self.current != node_id:
            self.back_stack.append(self.current)
        self.current = node_id

        ids = self.visible_ids()
        if node_id in ids:
            self.query_one("#nodes", NodeList).load(self.index, ids, select=node_id)
            self.query_one("#nodes", NodeList).focus()
        # If the target is NOT in the rail — every reference when --refs is off,
        # and anything outside an active type filter — focus stays where it is.
        # Moving it to a rail whose cursor sits on a different node would both
        # look wrong and make the rail's stale selection authoritative.

        self._pinned_subject = node_id
        self.sync(subject=node_id)

    def action_enter_node(self) -> None:
        focused = self.focused
        if isinstance(focused, NeighbourPane):
            target = focused.current
        else:
            target = self.query_one("#nodes", NodeList).current
        if target:
            self.goto(target)

    def action_go_back(self) -> None:
        if self.back_stack:
            self.goto(self.back_stack.pop(), push=False)

    #: Tab order. DETAIL is in the cycle because it scrolls: in a keyboard-only
    #: app, a pane whose content overflows and which nothing can focus is content
    #: the user cannot reach.
    FOCUS_ORDER = ("#nodes", "#detail-scroll", "#neighbours")

    def action_cycle_focus(self) -> None:
        # Tab stays a priority binding so it cannot be swallowed by a pane, which
        # means it must decline to act while an overlay owns the screen.
        if len(self.screen_stack) > 1:
            return

        current = 0
        for position, selector in enumerate(self.FOCUS_ORDER):
            node = self.query_one(selector)
            if node is self.focused or node in getattr(self.focused, "ancestors", []):
                current = position
                break
        self.query_one(self.FOCUS_ORDER[(current + 1) % len(self.FOCUS_ORDER)]).focus()
        self.sync()

    def action_cursor_down(self) -> None:
        self._cursor("action_cursor_down")

    def action_cursor_up(self) -> None:
        self._cursor("action_cursor_up")

    def action_go_top(self) -> None:
        self._cursor("action_first")

    def action_go_bottom(self) -> None:
        self._cursor("action_last")

    #: OptionList cursor action -> the equivalent on a scroll container.
    _SCROLL_EQUIVALENT = {
        "action_cursor_down": "action_scroll_down",
        "action_cursor_up": "action_scroll_up",
        "action_first": "action_scroll_home",
        "action_last": "action_scroll_end",
    }

    def _cursor(self, action: str) -> None:
        # A real cursor keypress is the user choosing what to look at, so it
        # releases the pin goto() set.
        self._pinned_subject = None
        target = self.focused
        scroll = self.query_one("#detail-scroll")
        if target is scroll or (target is not None and scroll in getattr(target, "ancestors", [])):
            # j/k scroll the detail pane when it has focus, so the same keys mean
            # the same thing in every pane.
            getattr(scroll, self._SCROLL_EQUIVALENT[action])()
            return
        if not isinstance(target, (NodeList, NeighbourPane)):
            target = self.query_one("#nodes", NodeList)
        getattr(target, action)()
        self.sync()

    def on_option_list_option_highlighted(self, event) -> None:
        if self._pinned_subject is not None:
            # A late event from a programmatic repaint, not the user moving the
            # cursor. The pin is authoritative — otherwise this overwrites
            # `current` with the rail's row and the navigated-to node is lost,
            # which is the same defect in a second place.
            self.sync(subject=self._pinned_subject)
            return
        if isinstance(event.option_list, NodeList):
            self.current = event.option_list.current
        self.sync()

    def on_option_list_option_selected(self, event) -> None:
        self.action_enter_node()

    # -- filters and overlays -------------------------------------------------

    def action_toggle_refs(self) -> None:
        self.include_refs = not self.include_refs
        self.reload_list(select=self.current)
        self.sync()

    def action_filter_types(self) -> None:
        active = self.active_types or self.index.all_types()

        def applied(chosen):
            if chosen is None:
                return
            self.active_types = list(chosen) if chosen else None
            self.reload_list(select=self.current)
            self.sync()

        self.push_screen(TypeFilterOverlay(self.index.all_types(), active), applied)

    def action_jump(self) -> None:
        def jumped(node_id):
            if node_id:
                self.goto(node_id)

        self.push_screen(JumpOverlay(self.index, sorted(self.index.nodes)), jumped)

    def action_help(self) -> None:
        self.push_screen(HelpOverlay())
