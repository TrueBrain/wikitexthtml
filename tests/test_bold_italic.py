import pytest

from wikitexthtml import Page


def test_bold_and_italic():
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return "''i'' - '''b''' - '''''ib'''''"

        def page_exists(self, page: str) -> bool:
            return True

    assert PageTest("Test").render().html == "<p><i>i</i> - <b>b</b> - <i><b>ib</b></i></p>"


def test_overlapping_bold_and_italic():
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return "''a''' ''b'' zz'''c''"

        def page_exists(self, page: str) -> bool:
            return True

    assert PageTest("Test").render().html == "<i>a<b></i>b<i>zz</b>c</i>"


def render(body: str) -> str:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

    return PageTest("Test").render().html


@pytest.mark.parametrize(
    "body, expected",
    [
        # These start with a space, so the template is not expanded.
        (" x [[A|{{T|''b''}}]]", "<pre>x [[A|{{T|<i>b</i>}}]]</pre>"),
        (" x [[A|{{T|'''b'''}}]]", "<pre>x [[A|{{T|<b>b</b>}}]]</pre>"),
        (" x [[A|{{T|''b'' ''c''}}]]", "<pre>x [[A|{{T|<i>b</i> <i>c</i>}}]]</pre>"),
        # Without an end, the two that are found don't end in the same place.
        (" x [[A|{{T|''b}}]]", "<pre>x [[A|{{T|<i>b</i>}}]]</pre>"),
    ],
)
def test_template_in_link(body, expected):
    assert render(body) == expected


@pytest.mark.parametrize(
    "body, expected",
    [
        ("'''   ''x''", "<b>   <i>x</i></b>"),
        ("'''   '']]''", "<b>   <i>]]</i></b>"),
        ("a'''  ''x''  ''' ''y''", "<p>a<b>  <i>x</i>  </b> <i>y</i></p>"),
        ("''''''a'''", "<p>'<i><b>a</b></i></p>"),
    ],
)
def test_italic_after_bold_with_spaces(body, expected):
    assert render(body) == expected


def test_bold_keeps_spaces():
    assert render("'''Note: '''text") == "<p><b>Note: </b>text</p>"
