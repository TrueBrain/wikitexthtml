import re
import wikitextparser

from typing import (
    List,
    Tuple,
)

from ..prototype import WikiTextHtml

LIST_TYPES = {
    ";": ("dl", "dt"),
    ":": ("dl", "dd"),
    "*": ("ul", "li"),
    "#": ("ol", "li"),
}

LINE_PATTERN = re.compile(rb"([*#;:]+)([^\r\n]*)(?:\r\n|[\r\n]|\Z)")

# The list markers of a line, and the items on it. A line has a single item,
# except for "; term : definition", which has two.
Line = Tuple[str, List[str]]


def _split_lines(instance: WikiTextHtml, list: wikitextparser.WikiList) -> List[Line]:
    # In the shadow, templates, URLs, etc are masked out, as those can contain a
    # newline or ":" that is not part of the list.
    text = list.string
    shadow = bytes(list._list_shadow)

    lines = []
    for match in LINE_PATTERN.finditer(shadow):
        start, end = match.span(2)
        markers = text[match.start(1) : start]
        if len(markers) > instance.list_depth_limit:
            instance.add_limit_error(
                "list_depth_limit",
                f"Page has lists that are nested more than {instance.list_depth_limit} levels deep; "
                f"the remaining list markers are shown as text.",
            )
            markers = markers[: instance.list_depth_limit]
            start = match.start(1) + len(markers)

        split = shadow.find(b":", start, end) if markers[-1] == ";" else -1
        if split == -1:
            items = [text[start:end]]
        else:
            items = [text[start:split], text[split + 1 : end]]
        lines.append((markers, items))
    return lines


def _items_to_html(lines: List[Line], level: int) -> str:
    """Convert lines, that are all of the same list, to HTML."""
    content = ""
    current_list_tag = None

    def add_item(marker: str, item: str, children: List[Line]):
        nonlocal content, current_list_tag

        list_tag, item_tag = LIST_TYPES[marker]
        if current_list_tag != list_tag:
            if current_list_tag:
                content += f"</{current_list_tag}>"
            content += f"<{list_tag}>"
            current_list_tag = list_tag

        if item.count("\n") < 2:
            item = item.strip()
        elif item.endswith("\n"):
            item = item[:-1]

        content += f"<{item_tag}>\n"
        if item:
            content += f"{item}\n"
        content += _lists_to_html(children, level + 1)
        content += f"</{item_tag}>"

    def children_end(start: int) -> int:
        while start < len(lines) and len(lines[start][0]) > level:
            start += 1
        return start

    index = 0
    markers, items = lines[0]
    if len(markers) > level or not items[0]:
        # We skipped a level; add the missing level.
        index = children_end(0)
        add_item(markers[level - 1], "", lines[:index])

    while index < len(lines):
        markers, items = lines[index]
        end = children_end(index + 1)
        children = lines[index + 1 : end]

        if len(items) == 2:
            add_item(";", items[0], [])
            add_item(":", items[1], children)
        else:
            add_item(markers[-1], items[0], children)
        index = end

    return content + f"</{current_list_tag}>\n"


def _lists_to_html(lines: List[Line], level: int) -> str:
    """Convert lines, where a different type of marker starts a new list, to HTML."""
    content = ""
    start = 0
    for i in range(1, len(lines) + 1):
        # The items of a definition list can start with either ; or :.
        if i == len(lines) or LIST_TYPES[lines[i][0][level - 1]][0] != LIST_TYPES[lines[start][0][level - 1]][0]:
            content += _items_to_html(lines[start:i], level)
            start = i
    return content


def replace(instance: WikiTextHtml, wikitext: wikitextparser.WikiText):
    for list in reversed(wikitext.get_lists()):
        list.string = _lists_to_html(_split_lines(instance, list), 1)
