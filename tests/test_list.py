import pytest

from wikitexthtml import Page


def render(body):
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

        def clean_url(self, url: str) -> str:
            return url

        def clean_title(self, title: str) -> str:
            return title

    page = PageTest("Test").render()
    assert page.errors == []
    return page.html.replace("\n", "").replace("<p>", "").replace("</p>", "")


@pytest.mark.parametrize(
    "body, html",
    [
        ("* a\n* b", "<ul><li>a</li><li>b</li></ul>"),
        ("* a\n# b", "<ul><li>a</li></ul><ol><li>b</li></ol>"),
        ("* a\n** b\n* c", "<ul><li>a<ul><li>b</li></ul></li><li>c</li></ul>"),
        ("* a\n*# b\n*: c", "<ul><li>a<ol><li>b</li></ol><dl><dd>c</dd></dl></li></ul>"),
        # Skipped levels.
        ("*** a", "<ul><li><ul><li><ul><li>a</li></ul></li></ul></li></ul>"),
        ("*** a\n** b", "<ul><li><ul><li><ul><li>a</li></ul></li><li>b</li></ul></li></ul>"),
        # Definition lists.
        ("; a : b", "<dl><dt>a</dt><dd>b</dd></dl>"),
        ("; a\n: b", "<dl><dt>a</dt><dd>b</dd></dl>"),
        ("; a : b\n:: c", "<dl><dt>a</dt><dd>b<dl><dd>c</dd></dl></dd></dl>"),
        (":; a : b", "<dl><dd><dl><dt>a</dt><dd>b</dd></dl></dd></dl>"),
        # A : and newline that is not part of the list.
        ("; {{{a:b}}} : c", "<dl><dt>{{{a:b}}}</dt><dd>c</dd></dl>"),
        ("* {{{a\n* b}}}\n* c", "<ul><li>{{{a* b}}}</li><li>c</li></ul>"),
        # These used to raise an exception.
        ("*:", "<ul><li><dl><dd></dd><dd></dd></dl></li></ul>"),
        ("#*#* a", "<ol><li><ul><li><ol><li><ul><li>a</li></ul></li></ol></li></ul></li></ol>"),
    ],
)
def test_list(body, html):
    assert render(body) == html


def test_link_in_definition_list():
    html = render("*; http://a.example/ : b")
    assert 'href="http://a.example/"' in html
    assert "<dd>b</dd>" in html
