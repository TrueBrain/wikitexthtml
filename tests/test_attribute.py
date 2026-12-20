import pytest

from wikitexthtml import Page


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

    return PageTest("Test").render()


@pytest.mark.parametrize(
    "tag, result",
    [
        ("<td width>", "<td>"),
        ('<td width="">', "<td>"),
        ("<td width=5>", '<td style="width: 5px;">'),
        ("<td width height=5>", '<td style="height: 5px;">'),
        ("<td style width=5>", '<td style="width: 5px;">'),
        ("<td style='color: red' width>", '<td style="color: red">'),
        ("<td nowrap>", '<td style="white-space: nowrap;">'),
        ("<br clear>", "<br />"),
        ("<br clear=all>", '<br style="clear: both;" />'),
    ],
)
def test_attribute_without_value(tag, result):
    # Outside a table, a <td> has no meaning and is removed.
    assert result in render(f"<table><tr>{tag}b</table>").html
