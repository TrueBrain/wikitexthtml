from .helper import ChainHTMLParser

VOID_TAGS = ("br", "hr", "img")
# Tags that never close anything but themselves. If not closed, browsers
# continue most of these after the element they were opened in.
INLINE_TAGS = (
    "a",
    "b",
    "big",
    "code",
    "em",
    "font",
    "i",
    "s",
    "small",
    "span",
    "strike",
    "strong",
    "sub",
    "sup",
    "tt",
    "u",
)
HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
CELL_TAGS = ("caption", "td", "th")
# Browsers give up closing an inline tag after this many elements inside it.
INLINE_CLOSE_LIMIT = 8
# Browsers only continue this many of the same inline tag in other elements.
INLINE_SAME_LIMIT = 3
# The parts of a table, and what they can be in. Everything that is open in
# there is closed when the part starts.
TABLE_PART_PARENTS = {
    "caption": ("table",),
    "tbody": ("table",),
    "tr": ("table", "tbody"),
    "td": ("table", "tbody", "tr"),
    "th": ("table", "tbody", "tr"),
}


class HTMLParser(ChainHTMLParser):
    """
    Remove closing tags that close nothing, and close what is still open.

    Otherwise a page can close the element an application puts it in, or
    continue in what comes after it.

    It is not enough that every opening tag has a closing tag: browsers also
    close elements on their own. For example, a <li> closes the previous <li>
    and any <div> in there, after which the </div> closes something else. So
    this keeps track of what is open in the same way as browsers do. See
    https://html.spec.whatwg.org/multipage/parsing.html#parsing-main-inhtml
    """

    def __init__(self, instance) -> None:
        super().__init__(instance)
        self._parts: list[str] = []
        # Used to see which of two elements was opened first.
        self._opened = 0

        # The elements that are open, except for inline tags.
        self._stack: list[tuple[str, int]] = []
        # For every tag, where it is in the stack. This avoids searching the
        # stack, as that is slow when a lot is open.
        self._positions: dict[str, list[int]] = {}

        # The inline tags that can still be open, and when they were opened.
        # Browsers keep these separately too, with a new list for every cell of
        # a table. When in doubt a tag stays in here, as closing it once too
        # often does nothing.
        self._inline: list[dict[str, list[int]]] = [{}]
        # The inline tags that went over INLINE_SAME_LIMIT.
        self._crowded: set[str] = set()

    def _last(self, *tags: str) -> int:
        """Get the position in the stack of the last of these tags; -1 if there is none."""
        return max((self._positions[tag][-1] for tag in tags if self._positions.get(tag)), default=-1)

    def _push(self, tag: str) -> None:
        self._opened += 1
        self._positions.setdefault(tag, []).append(len(self._stack))
        self._stack.append((tag, self._opened))
        if tag in CELL_TAGS:
            self._inline.append({})

    def _pop_until(self, size: int) -> None:
        while len(self._stack) > size:
            tag, _ = self._stack.pop()
            self._positions[tag].pop()
            if tag in CELL_TAGS:
                self._inline.pop()

    def _is_fully_closed(self, tag: str, opened: int) -> bool:
        """Check if a single closing tag is sure to close the inline tag that was opened at this moment."""
        # With too many of the same tag, the closing tag can be for one that is
        # not continued, and those can't be closed from inside another element.
        limit = 1 if tag in self._crowded else INLINE_CLOSE_LIMIT
        return len(self._stack) < limit or self._stack[-limit][1] < opened

    def _open_inline(self, tag: str) -> None:
        opened = self._inline[-1].setdefault(tag, [])
        if tag == "a" and opened and self._is_fully_closed(tag, opened[-1]):
            # Links can't be nested; a new one closes the previous.
            opened.pop()
        self._opened += 1
        opened.append(self._opened)
        if len(opened) > INLINE_SAME_LIMIT:
            self._crowded.add(tag)

    def _close_inline(self, tag: str) -> bool:
        opened = self._inline[-1].get(tag)
        if not opened:
            return False

        # Directly in a table, browsers mostly don't close what was opened
        # before the table.
        table = self._last("table")
        is_before_table = table > self._last(*CELL_TAGS) and opened[-1] < self._stack[table][1]

        if not is_before_table and self._is_fully_closed(tag, opened[-1]):
            opened.pop()
        return True

    def _open_table_part(self, tag: str) -> bool:
        if self._last("table") == -1:
            return False

        self._pop_until(self._last(*TABLE_PART_PARENTS[tag]) + 1)

        # Browsers add the parts that are missing.
        if tag in ("tr", "td", "th") and self._stack[-1][0] == "table":
            self._push("tbody")
        if tag in ("td", "th") and self._stack[-1][0] == "tbody":
            self._push("tr")
        self._push(tag)
        return True

    def _open_block(self, tag: str) -> None:
        if tag == "table" and self._last("table") > self._last(*CELL_TAGS):
            # Directly in a table; this closes the outer table.
            self._pop_until(self._last("table"))

        if tag in ("li", "dd", "dt"):
            items = ("li",) if tag == "li" else ("dd", "dt")
            others = [other for other in self._positions if other not in ("div", "p", *items)]
            if self._last(*items) > self._last(*others):
                self._pop_until(self._last(*items))

        if self._last("p") > self._last("table", *CELL_TAGS):
            self._pop_until(self._last("p"))

        if tag in HEADING_TAGS and self._stack and self._stack[-1][0] in HEADING_TAGS:
            # Whether browsers close the previous heading depends on the inline
            # tags in there. Close it ourselves, so it always is.
            self._parts.append(self.get_endtag_text(self._stack[-1][0]))
            self._pop_until(len(self._stack) - 1)

        if tag not in VOID_TAGS:
            self._push(tag)

    def _open(self, tag: str) -> bool:
        """Returns False if browsers ignore this opening tag."""
        if tag in TABLE_PART_PARENTS:
            return self._open_table_part(tag)

        if tag in INLINE_TAGS:
            self._open_inline(tag)
        elif tag not in ("br", "img"):
            self._open_block(tag)
        return True

    def _close(self, tag: str) -> bool:
        """Returns False if there is nothing in the page this closing tag closes."""
        if tag in INLINE_TAGS:
            return self._close_inline(tag)

        # A closing tag can't close what is outside of these.
        if tag == "table":
            limits = ()
        elif tag == "caption":
            limits = ("table", "td", "th")
        elif tag in TABLE_PART_PARENTS:
            limits = ("table", "caption")
        elif tag == "li":
            limits = ("table", "ol", "ul", *CELL_TAGS)
        else:
            limits = ("table", *CELL_TAGS)

        # The closing tag of a heading closes any heading.
        position = self._last(*(HEADING_TAGS if tag in HEADING_TAGS else (tag,)))
        if position <= self._last(*limits):
            return False

        self._pop_until(position)
        return True

    def _add_ref(self, value):
        self._parts.append(value)

    def handle_starttag(self, tag, attrs):
        if self._open(tag):
            self._parts.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        # Browsers ignore the / in "<div />", so it has to be closed.
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self._close(tag):
            self._parts.append(self.get_endtag_text(tag))
        elif tag == "p":
            # Browsers show this as an empty paragraph, which adds whitespace.
            self._parts.append("<p></p>")
        elif tag == "br":
            # Browsers show this as a <br>.
            self._parts.append("<br />")

    def handle_data(self, data):
        self._parts.append(data)

    def _get_open_inline(self) -> list[tuple[int, str]]:
        """Get the inline tags that are open in the current cell, in the order they were opened."""
        return sorted((opened, tag) for tag, values in self._inline[-1].items() for opened in values)

    def handle_eof(self):
        inline = self._get_open_inline()
        while self._stack:
            tag, opened = self._stack[-1]
            while inline and inline[-1][0] > opened:
                self._parts.append(self.get_endtag_text(inline.pop()[1]))
            self._parts.append(self.get_endtag_text(tag))
            self._pop_until(len(self._stack) - 1)
            if tag in CELL_TAGS:
                inline = self._get_open_inline()
        for _, tag in reversed(inline):
            self._parts.append(self.get_endtag_text(tag))

        self._result = "".join(self._parts)
