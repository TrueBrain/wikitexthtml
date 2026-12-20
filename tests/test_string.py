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
    "body, html",
    [
        ("{{ucfirst:}}", ""),
        ("{{ucfirst:a}}", "<p>A</p>"),
        ("{{ucfirst:abc}}", "<p>Abc</p>"),
        ("{{lcfirst:}}", ""),
        ("{{lcfirst:A}}", "<p>a</p>"),
        ("{{lcfirst:ABC}}", "<p>aBC</p>"),
    ],
)
def test_first(body, html):
    assert render(body).html == html
