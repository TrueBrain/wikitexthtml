import html
import pytest

from wikitexthtml import Page


class PageTest(Page):
    def __init__(self, body: str) -> None:
        super().__init__("Test")
        self.body = body

    def page_load(self, page: str) -> str:
        return self.body

    def page_exists(self, page: str) -> bool:
        return page == "A b"

    def template_load(self, template: str) -> str:
        return ""

    def template_exists(self, template: str) -> bool:
        return False

    def file_exists(self, file: str) -> bool:
        return file == "b.png"

    def clean_url(self, url: str) -> str:
        return url

    def clean_title(self, title: str) -> str:
        return title

    def file_get_link(self, url: str) -> str:
        return f"File/{url}"

    def file_get_img(self, url: str, thumb: int = None) -> str:
        return url


@pytest.mark.parametrize("heading", ["a <nowiki>b</nowiki>", "a <nowiki><b>c</b></nowiki>", "[[A <nowiki>b</nowiki>]]"])
def test_toc_links_to_heading(heading):
    html = PageTest(f"__TOC__\n== {heading} ==\n== {heading} ==").render().html
    toc, _, body = html.partition("</table>")

    links = [part.partition('"')[0] for part in toc.split('href="#')[1:]]
    ids = [part.partition('"')[0] for part in body.split('id="')[1:]]
    assert len(links) == 2
    assert links == ids
    assert "snippet" not in html


@pytest.mark.parametrize(
    "body, html",
    [
        ("{{urlencode:a <nowiki>b|<c></nowiki>}}", "<p>a%20b%7C%3Cc%3E</p>"),
        # Like MediaWiki, the content of nowiki doesn't change case.
        ("{{uc:a<nowiki>b</nowiki>c}}", "<p>AbC</p>"),
        ("{{lc:A<nowiki>B</nowiki>C}}", "<p>aBc</p>"),
        ("{{#ifexist:A <nowiki>b</nowiki>|yes|no}}", "<p>yes</p>"),
        ("[[A <nowiki>b</nowiki>]]", '<a href="/A%20b" title="A b">A b</a>'),
        ("[[A b#<nowiki>c</nowiki>]]", '<a href="/A%20b#c" title="A b#c">A b#c</a>'),
    ],
)
def test_snippet_resolved(body, html):
    page = PageTest(body).render()
    assert page.html == html
    assert page.errors == []


def test_file_options():
    page = PageTest("[[File:<nowiki>b</nowiki>.png|alt=<nowiki>x|y</nowiki>|50px|<nowiki>t|u</nowiki>]]").render()
    assert page.html == ('<a href="File/b.png" class="image" title="t|u"><img src="b.png" width="50" alt="x|y" /></a>')
    assert page.errors == []


def test_file_link():
    page = PageTest("[[File:b.png|link=https://example.com/<nowiki>a b]</nowiki>]]").render()
    assert 'href="https://example.com/a%20b%5D"' in page.html
    assert page.errors == []


def test_gallery():
    page = PageTest("<gallery>\nFile:<nowiki>b</nowiki>.png|x <nowiki>y|z</nowiki>|w\n</gallery>").render()
    assert '<a href="File/b.png">' in page.html
    assert '<img src="b.png"' in page.html
    assert '<div class="gallerytext">x y|z|w</div>' in page.html
    assert page.errors == []


@pytest.mark.parametrize("content", ["''b''", "[[b]]", "https://example.com", "{{b}}", "]]"])
@pytest.mark.parametrize("body", ["[[{}]]", "[[File:b.png|alt={}]]", "[[File:b.png|{}]]"])
def test_content_not_processed_as_wikitext(body, content):
    page = PageTest(body.format(f"<nowiki>{content}</nowiki>")).render()
    assert f'="{html.escape(content)}"' in page.html
    assert "<i>" not in page.html
    assert page.html.count("<a ") == 1


@pytest.mark.parametrize("body", ["[[{}]]", "[[A b#{}|c]]", "[[File:b.png|alt={}]]", "[[File:b.png|{}]]"])
def test_content_escaped_in_attribute(body):
    page = PageTest(body.format('<nowiki>" onclick="x</nowiki>')).render()
    assert "&quot; onclick=&quot;x" in page.html
    assert '" onclick="' not in page.html


def test_error():
    page = PageTest("[[c <nowiki>d</nowiki>]]{{e <nowiki>f</nowiki>}}").render()
    assert page.errors == [
        'Template "e f" does not exist.',
        'Linked page "c d" does not exist (wikilink "[[c d]]").',
    ]


def test_resolving_is_limited():
    class LimitedPage(PageTest):
        expansion_size_limit = 1000

    page = LimitedPage(
        "{{urlencode:<nowiki>" + "a" * 600 + "</nowiki>}}{{urlencode:<nowiki>" + "b" * 600 + "</nowiki>}}"
    )
    page.render()
    assert len(page.html) < 1000
    assert len(page.errors) == 1
