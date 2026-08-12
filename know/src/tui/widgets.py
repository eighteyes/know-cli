"""
Name: widgets.py
One line: The four panes and three overlays of the know graph navigator.

Responsibilities:
- Render node rows in the shared visualizer theme colours, not in local colours
- Render an entity's or a reference's full record in the detail pane
- Render a node's one-hop neighbourhood as a navigable, grouped list
- Provide the fuzzy-jump, type-filter and help overlays
"""

from typing import Any, Callable, Dict, List, Optional, Sequence

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, OptionList, SelectionList, Static
from textual.widgets.option_list import Option
from textual.widgets.selection_list import Selection

from ..visualizers.theme import get_color
from .model import GraphIndex, fuzzy_rank

# Width of the type column in a list row. Types are ellipsized to keep the name
# column aligned; the rail is 34 cells at the 80-column floor.
TYPE_W = 9


def _ellipsize(text: str, width: int) -> str:
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def row_budget(widget, fallback: int) -> int:
    """Cells a single row may actually occupy in `widget`.

    `content_size.width` does NOT deduct the vertical scrollbar — measured at 30 on
    a pane whose rows render into 28 — so rows sized from it wrap by exactly the
    scrollbar width. The gutter is reserved unconditionally rather than only when
    the scrollbar is visible, so the rows do not reflow the moment a list becomes
    long enough to scroll.
    """
    width = widget.content_size.width
    if width <= 0:
        width = fallback
    return max(8, width - (widget.scrollbar_size_vertical or 2))


def style_for(index: GraphIndex, node_id: str) -> str:
    """The Rich style for a node, from the shared visualizer theme.

    Colour is taken from theme.py rather than defined here so that a node reads the
    same in `viz tree`, `viz dot` and the navigator. These are ANSI style names, so
    they inherit the user's terminal palette and degrade correctly under NO_COLOR.
    """
    return get_color(index.type_of(node_id))["rich_style"]


def row_text(index: GraphIndex, node_id: str, marker: str = " ",
             width: Optional[int] = None) -> Text:
    """One list row: gutter marker, dim type column, themed name.

    One row must be exactly one line. Textual's OptionList has no wrap control and
    renders a prompt at pane width, so Rich's `no_wrap`/`overflow` do not survive
    the conversion — measured, long feature names spilled onto a second line and the
    rail became unscannable. The row is therefore budgeted here: pass the pane's
    content width and the name is ellipsized to what is left after the marker and
    the type column.
    """
    info = index.info(node_id)
    text = Text(no_wrap=True, overflow="ellipsis")
    text.append(marker)
    text.append(_ellipsize(info.get("type", ""), TYPE_W) + " ", style="dim")

    name = info.get("name", node_id)
    if width is not None:
        budget = max(4, width - len(marker) - TYPE_W - 1)
        if len(name) > budget:
            name = name[: budget - 1] + "…"
    text.append(name, style=style_for(index, node_id))

    if info.get("missing") and width is None:
        text.append("  (not declared)", style="dim italic")
    return text


SELECTED = "▌"
UNSELECTED = " "

#: Sentinel for "this pane has never been painted", distinct from "painted, and
#: the subject is None". Without it an empty filter view never gets a first paint.
UNPAINTED = object()


class MarkedList(OptionList):
    """An OptionList that draws a `▌` in the gutter of the highlighted row.

    Selection must not depend on the background tint alone. Textual does honour
    NO_COLOR — it swaps in a monochrome theme — but a monochrome highlight is a
    grey block, which is exactly the "thin tint" the design pass rules out as a
    sole focus signal. The gutter glyph is a second, achromatic channel.

    Only the two affected rows are rebuilt per cursor move, so this costs nothing
    on a long list.
    """

    #: Row budget used for the options currently loaded, so the app can tell
    #: whether a resize actually needs a rebuild.
    row_width: int = 0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # One prompt-builder per option index; None for non-selectable rows.
        self._builders: List[Optional[Callable[[str], Text]]] = []
        self._marked: Optional[int] = None

    def _reset_marks(self, builders: Sequence[Optional[Callable[[str], Text]]]) -> None:
        self._builders = list(builders)
        self._marked = None

    def _draw_mark(self, position: Optional[int], marker: str) -> None:
        if position is None or not (0 <= position < len(self._builders)):
            return
        builder = self._builders[position]
        if builder is None:
            return
        try:
            self.replace_option_prompt_at_index(position, builder(marker))
        except Exception:
            # A rebuild racing a reload is not worth crashing the app over; the
            # next cursor move repaints it.
            pass

    def watch_highlighted(self, current) -> None:
        # OptionList's own watcher takes the new value only; match its arity or
        # Textual calls this with the wrong argument count and the app dies on
        # the first cursor move.
        parent_watch = getattr(super(), "watch_highlighted", None)
        if parent_watch is not None:
            parent_watch(current)
        if self._marked == current:
            return
        self._draw_mark(self._marked, UNSELECTED)
        self._draw_mark(current, SELECTED)
        self._marked = current


class NodeList(MarkedList):
    """The left rail: every node in the current filter view."""

    def content_width(self, fallback: int = 30) -> int:
        """Cells available to a row. Falls back before the first layout pass."""
        return row_budget(self, fallback)

    def load(self, index: GraphIndex, node_ids: Sequence[str],
             select: Optional[str] = None) -> None:
        self.clear_options()
        self.row_width = self.content_width()
        width = self.row_width
        builders = [
            (lambda marker, nid=nid: row_text(index, nid, marker, width))
            for nid in node_ids
        ]
        self._reset_marks(builders)
        self.add_options(
            [Option(builders[i](UNSELECTED), id=nid)
             for i, nid in enumerate(node_ids)]
        )
        if node_ids:
            target = 0
            if select and select in node_ids:
                target = list(node_ids).index(select)
            self.highlighted = target

    @property
    def current(self) -> Optional[str]:
        if self.highlighted is None:
            return None
        try:
            return self.get_option_at_index(self.highlighted).id
        except Exception:
            return None


class NeighbourPane(MarkedList):
    """The lower-right pane: one-hop uses and used-by, grouped and navigable.

    Option ids are direction-prefixed (`u:` / `d:`) because the same node can in
    principle appear on both sides, and OptionList ids must be unique.
    """

    #: Node this pane is currently showing the neighbourhood of. The app compares
    #: against it so the pane is rebuilt only when the anchor moves.
    anchor: Optional[str] = None

    def content_width(self, fallback: int = 44) -> int:
        return row_budget(self, fallback)

    def load(self, index: GraphIndex, node_id: str) -> None:
        self.clear_options()
        self.anchor = node_id
        self.row_width = self.content_width()
        options: List[Option] = []
        builders: List[Optional[Callable[[str], Text]]] = []

        def section(label: str, count: int) -> None:
            options.append(Option(self._header(label, count), disabled=True))
            builders.append(None)

        def nothing() -> None:
            options.append(Option(Text("   nothing", style="dim"), disabled=True))
            builders.append(None)

        uses = index.uses(node_id)
        section("USES ▸", len(uses))
        if uses:
            self._group(index, node_id, uses, "u", options, builders)
        else:
            nothing()

        used_by = index.used_by(node_id)
        section("USED-BY ◂", len(used_by))
        if used_by:
            self._group(index, node_id, used_by, "d", options, builders)
        else:
            nothing()

        self._reset_marks(builders)
        self.add_options(options)

        # Land the cursor on the first real neighbour, not on a section header.
        # Without this the pane opens with no highlight and the first `j` is spent
        # acquiring one.
        for idx, option in enumerate(options):
            if not option.disabled:
                self.highlighted = idx
                break

    @staticmethod
    def _header(label: str, count: int) -> Text:
        text = Text()
        text.append(label, style="bold")
        text.append(f"  {count}", style="dim")
        return text

    def _group(self, index: GraphIndex, origin: str, node_ids: Sequence[str],
               prefix: str, options: List[Option],
               builders: List[Optional[Callable[[str], Text]]]) -> None:
        """Append one option per neighbour, with a rebuildable prompt.

        The builder is kept so the gutter mark can be redrawn on a cursor move
        without rebuilding the whole pane.
        """
        for position, nid in enumerate(node_ids, start=1):
            ordered = prefix == "u" and index.is_ordered_edge(origin, nid)

            def build(marker: str, nid=nid, ordered=ordered, position=position) -> Text:
                text = Text(no_wrap=True, overflow="ellipsis")
                text.append(marker)
                used = len(marker) + 1
                text.append(" ")
                if ordered:
                    # Workflow step: array order is meaningful, so show position.
                    step = f"{position}. "
                    text.append(step, style="bold")
                    used += len(step)
                text.append_text(
                    row_text(index, nid, width=max(8, self.row_width - used))
                )
                return text

            options.append(Option(build(UNSELECTED), id=f"{prefix}:{nid}"))
            builders.append(build)

    @property
    def current(self) -> Optional[str]:
        if self.highlighted is None:
            return None
        try:
            raw = self.get_option_at_index(self.highlighted).id
        except Exception:
            return None
        if not raw or ":" not in raw:
            return None
        return raw.split(":", 1)[1]


class DetailPane(Static):
    """The upper-right pane: the focused node's full record.

    For a `data-model` reference this is the point of the whole feature — the
    description is rendered in full as the primary content, wrapped to the pane,
    not truncated to a list row.
    """

    #: Plain text of the content last handed to update(). This is BOOKKEEPING, not
    #: evidence: it holds the full text whether or not the pane actually displays
    #: it, so a test asserting on it cannot see clipping. Tests that claim the
    #: payload is visible must read the composited screen instead.
    rendered_text: str = ""

    #: Node currently displayed, so the app can avoid needless repaints and know
    #: when to reset the scroll offset. It starts at UNPAINTED rather than None so
    #: that an EMPTY filter view still gets its first paint: the app's repaint
    #: guard compares subject against the requested node, and with None on both
    #: sides `show(index, None)` was never called, leaving a blank pane with no
    #: explanation instead of "no selection".
    subject: Any = UNPAINTED

    def _paint(self, text: Text) -> None:
        self.rendered_text = text.plain
        self.update(text)

    def show(self, index: GraphIndex, node_id: Optional[str]) -> None:
        self.subject = node_id
        if not node_id:
            self._paint(Text("no selection", style="dim"))
            return

        info = index.info(node_id)
        record: Any = info.get("record")
        text = Text()

        text.append(node_id + "\n", style=style_for(index, node_id))
        kind = "REFERENCE" if info.get("is_ref") else "ENTITY"
        text.append(kind, style="dim")
        if info.get("missing"):
            text.append("   not declared in this graph", style="dim italic")
        text.append("\n\n")

        name = info.get("name", "")
        if name and name != node_id.partition(":")[2]:
            text.append(name + "\n\n", style="bold")

        if isinstance(record, dict):
            # Primary content: the description blob, in full.
            description = record.get("description") or info.get("description") or ""
            if description:
                text.append(description + "\n", style="")
            else:
                text.append("no description\n", style="dim")

            # Everything else the record carries. Reference payloads are not
            # uniform — this graph's references also use commits, files, modules,
            # classes, packages, status and file_path — so render what is present.
            extras = [(k, v) for k, v in sorted(record.items())
                      if k not in ("description", "name")]
            if extras:
                text.append("\n")
                for key, value in extras:
                    text.append(f"{key.upper()}  ", style="dim")
                    text.append(self._flatten(value) + "\n")

        elif isinstance(record, list):
            # A reference may be a bare list — every `implementation:*` in this
            # repo's graph is one. Render the items; they are usually node ids.
            if record:
                plural = "entry" if len(record) == 1 else "entries"
                text.append(f"{len(record)} {plural}\n\n", style="dim")
                for item in record:
                    text.append("  " + self._flatten(item) + "\n")
            else:
                text.append("empty list\n", style="dim")

        elif record not in (None, ""):
            text.append(str(record) + "\n")

        else:
            description = info.get("description") or ""
            text.append(description + "\n" if description
                        else "no description\n", style="" if description else "dim")

        phase, status = info.get("phase", ""), info.get("status", "")
        if phase or status:
            text.append("\n")
            if phase:
                text.append("HORIZON  ", style="dim")
                text.append(phase + "  ")
            if status:
                text.append("STATUS  ", style="dim")
                text.append(status)
            text.append("\n")

        self._paint(text)

    @staticmethod
    def _flatten(value: Any) -> str:
        if isinstance(value, list):
            return ", ".join(str(v) for v in value) if value else "—"
        if isinstance(value, dict):
            return ", ".join(f"{k}={v}" for k, v in value.items()) if value else "—"
        return str(value)


class JumpOverlay(ModalScreen):
    """Fuzzy jump to any node by key or name.

    Not iterfzf: that spawns the external fzf binary and takes the terminal, which
    cannot happen inside a running alt-screen app. The scorer lives in model.py.
    """

    BINDINGS = [("escape", "dismiss_overlay", "close")]

    def __init__(self, index: GraphIndex, node_ids: Sequence[str]):
        super().__init__()
        self.index = index
        self.node_ids = list(node_ids)
        self.labels = {nid: index.label_of(nid) for nid in self.node_ids}

    def compose(self) -> ComposeResult:
        with Vertical(id="jump-box"):
            yield Static(Text("JUMP TO NODE", style="bold"), id="jump-title")
            yield Input(placeholder="type to filter…", id="jump-input")
            yield OptionList(id="jump-results")

    def on_mount(self) -> None:
        self._refresh("")
        self.query_one("#jump-input", Input).focus()

    def _refresh(self, query: str) -> None:
        results = self.query_one("#jump-results", OptionList)
        results.clear_options()
        matches = fuzzy_rank(query, self.node_ids, self.labels, limit=200)
        results.add_options(
            [Option(row_text(self.index, nid), id=nid) for nid in matches]
        )
        if matches:
            results.highlighted = 0

    def on_input_changed(self, event: Input.Changed) -> None:
        self._refresh(event.value)

    def on_input_submitted(self) -> None:
        results = self.query_one("#jump-results", OptionList)
        if results.highlighted is not None:
            try:
                self.dismiss(results.get_option_at_index(results.highlighted).id)
                return
            except Exception:
                pass
        self.dismiss(None)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)

    def action_dismiss_overlay(self) -> None:
        self.dismiss(None)

    def key_down(self) -> None:
        self.query_one("#jump-results", OptionList).action_cursor_down()

    def key_up(self) -> None:
        self.query_one("#jump-results", OptionList).action_cursor_up()


class TypeFilterOverlay(ModalScreen):
    """Live entity-type checklist.

    A `--from`/`--to` level range resolves to a set of entity types, so it seeds
    this checklist rather than getting a control of its own. One filter mechanism,
    not two that can disagree.
    """

    BINDINGS = [
        Binding("escape", "dismiss_overlay", "close"),
        # PRIORITY, unlike the jump overlay's enter. SelectionList is an OptionList
        # subclass and binds enter to its own select action, consuming the key
        # before a screen binding is consulted — so a plain binding here was dead
        # and the checklist could only ever be cancelled, never applied. Priority
        # is safe here precisely because this overlay contains no text input.
        Binding("enter", "apply", "apply", priority=True),
    ]

    def __init__(self, all_types: Sequence[str], active: Sequence[str]):
        super().__init__()
        self.all_types = list(all_types)
        self.active = set(active)

    def compose(self) -> ComposeResult:
        with Vertical(id="type-box"):
            yield Static(
                Text("FILTER BY TYPE", style="bold")
                + Text("   space toggles, enter applies, esc cancels", style="dim"),
                id="type-title",
            )
            yield SelectionList(
                *[
                    Selection(Text(t, style=get_color(t)["rich_style"]), t, t in self.active)
                    for t in self.all_types
                ],
                id="type-list",
            )

    def on_mount(self) -> None:
        self.query_one("#type-list", SelectionList).focus()

    def action_apply(self) -> None:
        self.dismiss(list(self.query_one("#type-list", SelectionList).selected))

    def action_dismiss_overlay(self) -> None:
        self.dismiss(None)


class HelpOverlay(ModalScreen):
    """The full keymap. Reachable by keyboard, dismissed by keyboard."""

    BINDINGS = [
        ("escape", "dismiss_overlay", "close"),
        ("question_mark", "dismiss_overlay", "close"),
        ("q", "dismiss_overlay", "close"),
    ]

    ROWS = [
        ("j / down", "next row"),
        ("k / up", "previous row"),
        ("g / G", "top / bottom"),
        ("tab", "move focus: NODES → NEIGHBOURS"),
        ("enter", "go to the selected node"),
        ("backspace", "back"),
        ("/", "fuzzy jump to any node"),
        ("t", "filter by entity type"),
        ("r", "show / hide reference nodes"),
        ("?", "this help"),
        ("esc", "close an overlay, or quit"),
        ("q", "quit"),
    ]

    def compose(self) -> ComposeResult:
        text = Text()
        text.append("KEYS\n\n", style="bold")
        for key, what in self.ROWS:
            text.append("  " + key.ljust(12), style="bold")
            text.append(what + "\n")
        text.append("\nRead-only. The navigator never writes to the graph.\n", style="dim")
        with Vertical(id="help-box"):
            yield Static(text, id="help-body")

    def action_dismiss_overlay(self) -> None:
        self.dismiss(None)
