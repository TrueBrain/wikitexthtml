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
        ("a<![if x]>b", "<p>a&lt;![if x]&gt;b</p>"),
        ("a<![foo[ x ]]>b", "<p>a&lt;![foo[ x ]]&gt;b</p>"),
        ("a<![CDATA[ x ]]><b>b</b>", "<p>a&lt;![CDATA[ x ]]&gt;<b>b</b></p>"),
        ("a<![>b", "<p>a&lt;![&gt;b</p>"),
        ("a<![foo", "<p>a&lt;![foo</p>"),
        ("a<![if <script>x</script>]>b", "<p>a&lt;![if &lt;script&gt;x&lt;/script&gt;]&gt;b</p>"),
        ("a<!doctype html>b", "<p>ab</p>"),
    ],
)
def test_declaration(body, html):
    assert render(body).html == html
