import pytest

from wikitexthtml import Page
from wikitexthtml.render.postprocesses.balance_tags import HTMLParser


def balance(body: str) -> str:
    return HTMLParser(None).feed(body).result


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

    return PageTest("Test").render()


@pytest.mark.parametrize(
    "body, expected",
    [
        ("</div></div>x", "<p>x</p>"),
        ("<div>x", "<div><p>x</p></div>"),
        ("<div />x", "<div /></div><p>x</p>"),
        ('<a href="/x">x', '<a href="/x">x</a>'),
        ("<li><div><li></li></div></li>x", "<li><div><li></li><p>x</p>"),
        ("<table><div><table></table></div></table>x", "<table><div><table></table><p>x</p>"),
    ],
)
def test_page_stays_in_container(body, expected):
    assert render(body).html == expected


@pytest.mark.parametrize(
    "body",
    [
        "x < y &amp; z &#65;",
        '<p>x<br />y<img src="x"></p><hr>',
        "<ul><li>x<ul><li>y</li></ul></li><li>z</li></ul>",
        "<ul><li>x<li>y</ul>",
        "<dl><dt>x</dt><dd>y<dl><dd>z</dd></dl></dd></dl>",
        "<table><caption>x</caption><tbody><tr><th>x</th><td>y</td></tr></tbody></table>",
        "<table><tr><td>x<td>y<tr><td><table><tr><td>z</td></tr></table></td></tr></table>",
        "<div><h2>x</h2><blockquote><p>y</p></blockquote></div>",
        # Browsers continue the bold in the second paragraph.
        "<p><b>x</p><p>y</b></p>",
        "<b><i>x</b>y</i>",
    ],
)
def test_unchanged(body):
    assert balance(body) == body


@pytest.mark.parametrize(
    "body, expected",
    [
        # Closing tags that close nothing.
        ("x</li></td></table></b>", "x"),
        # Except for these, which browsers show as an empty paragraph and a <br>.
        ("x</p>", "x<p></p>"),
        ("x</br>", "x<br />"),
        ("<ul></li></ul>", "<ul></ul>"),
        ("<a>x<a>y</a></a>", "<a>x<a>y</a>"),
        # What is outside a cell can't be closed from inside it.
        ("<b><div><table><tr><td></div></b></td></tr></table>", "<b><div><table><tr><td></td></tr></table></div></b>"),
        ("<table><tr><td></caption></td></tr></table>", "<table><tr><td></td></tr></table>"),
        ("<table><caption></td></tr></caption></table>", "<table><caption></caption></table>"),
        # Elements that browsers already closed.
        ("<p><div>x</div></p>", "<p><div>x</div><p></p>"),
        ("<dt><div><dd>x</dd></div></dt>", "<dt><div><dd>x</dd>"),
        ("<table><tr><div><td>x</td></div></tr></table>", "<table><tr><div><td>x</td></tr></table>"),
        ("<h1><big><h2>x</h2></h1>", "<h1><big></h1><h2>x</h2></big>"),
        # Closing a heading closes any heading.
        ("<h1>x</h2></h1>", "<h1>x</h2>"),
        # Parts of a table, without a table.
        ("<tr><td>x</td></tr>", "x"),
    ],
)
def test_remove_tag(body, expected):
    assert balance(body) == expected


@pytest.mark.parametrize(
    "body, expected",
    [
        ("<div><b>x<ul><li><i>y", "<div><b>x<ul><li><i>y</i></li></ul></b></div>"),
        ("<b><b><i>x", "<b><b><i>x</i></b></b>"),
        # Directly in a table, this does not close the bold.
        ("<b><table></b></table>", "<b><table></b></table></b>"),
        # Browsers only close a part of an inline tag with this much in it.
        ("<b>" + "<div>" * 7 + "</b>" + "</div>" * 7, "<b>" + "<div>" * 7 + "</b>" + "</div>" * 7),
        ("<b>" + "<div>" * 8 + "</b>" + "</div>" * 8, "<b>" + "<div>" * 8 + "</b>" + "</div>" * 8 + "</b>"),
        # Browsers only continue three of the same tag; the others are in the way of closing the last.
        ("<b>" * 4 + "<div>" + "</b>" * 4 + "<b></div>", "<b>" * 4 + "<div>" + "</b>" * 4 + "<b></div>" + "</b>" * 5),
        ("<a>" + "<div>" * 8 + "<a></a>" + "</div>" * 8, "<a>" + "<div>" * 8 + "<a></a>" + "</div>" * 8 + "</a>"),
        ("<table><td>x", "<table><td>x</td></tr></tbody></table>"),
        ("<b><table><tr><td><i>x", "<b><table><tr><td><i>x</i></td></tr></tbody></table></b>"),
    ],
)
def test_close_tag(body, expected):
    assert balance(body) == expected
