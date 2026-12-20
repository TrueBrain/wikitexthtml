import wikitextparser

from typing import (
    List,
    Union,
)

from ..prototype import WikiTextHtml


def _unique_reversed(
    nodes: List[Union[wikitextparser.Bold, wikitextparser.Italic]],
) -> List[Union[wikitextparser.Bold, wikitextparser.Italic]]:
    # For a template inside a wikilink, wikitextparser returns what is in there
    # twice: once for the template, and once for the wikilink. The latter can
    # run past the end of the template, so use the shortest.
    unique = {}
    for node in nodes:
        start, end = node.span
        if start not in unique or end < unique[start].span[1]:
            unique[start] = node
    return [unique[start] for start in sorted(unique, reverse=True)]


def replace(instance: WikiTextHtml, wikitext: wikitextparser.WikiText):
    for bold in _unique_reversed(wikitext.get_bolds(recursive=True)):
        # Replace the closing tag with a placeholder, of the exact same length
        # as the original text ('''). This makes sure the italic tags are still
        # in the same place. For the same reason, don't strip the text.
        bold.string = f"<b>{bold.text}<B>"

    for italic in _unique_reversed(wikitext.get_italics(recursive=True)):
        italic.string = f"<i>{italic.text.strip()}</i>"

    # Replace the placeholders with the closing tags.
    wikitext.string = wikitext.string.replace("<B>", "</b>")
