import html
import pytest
import re

from wikitexthtml import Page


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

        def clean_url(self, url: str) -> str:
            return url

        def clean_title(self, title: str) -> str:
            return title

        def file_exists(self, file: str) -> bool:
            return True

        def file_get_link(self, url: str) -> str:
            return url

        def file_get_img(self, url: str, thumb: int = None) -> str:
            return url

    return PageTest("Test").render()


LINK_B = '<a href="/B" title="B">B</a>'
IMAGE = '<a href="x.png" class="image" title="x.png"><img src="x.png" alt="x.png" /></a>'


@pytest.mark.parametrize(
    "body, expected",
    [
        ("[[A|see [[B]] now]]", f"[[A|see {LINK_B} now]]"),
        ("[[A|[[B]] [[B]]]]", f"[[A|{LINK_B} {LINK_B}]]"),
        ("[[A|1 [[A|2 [[B]]]]]]", f"[[A|1 [[A|2 {LINK_B}]]]]"),
        ("[[A|[[File:x.png]]]]", f"[[A|{IMAGE}]]"),
        # The namespace doesn't exist, but as it isn't a link, that is no error.
        ("[[Unknown:A|[[B]]]]", f"[[Unknown:A|{LINK_B}]]"),
    ],
)
def test_link_in_link(body, expected):
    page = render(body)
    assert html.unescape(page.html) == f"<p>{expected}</p>"
    assert page.errors == []


def test_links_next_to_each_other():
    assert render("x [[B]][[B]]").html == f"<p>x {LINK_B}{LINK_B}</p>"


@pytest.mark.parametrize("namespace", ["File", "file"])
def test_link_in_file_caption(namespace):
    page = render(f"[[{namespace}:x.png|thumb|see [[B]]]]")
    assert f"see {LINK_B}" in page.html
    assert "[[" not in page.html


def test_link_in_link_in_file_caption():
    page = render("[[File:x.png|thumb|[[A|see [[B]]]]]]")
    assert f"[[A|see {LINK_B}]]" in html.unescape(page.html)
    assert page.errors == []


def test_external_link_in_link_in_link():
    page = render("[[A|[http://example.com text] [[B]]]]")
    assert 'href="http://example.com"' in page.html
    assert f"</a> {LINK_B}]]" in html.unescape(page.html)


@pytest.mark.parametrize(
    "target, expected",
    [
        ("/a.example/b", "/a.example/b"),
        ("//a.example/b", "/a.example/b"),
        (":/a.example/b", "/a.example/b"),
        ("/\\a.example/b", "/%5Ca.example/b"),
        ("/", "/"),
        ("a/b", "/a/b"),
    ],
)
@pytest.mark.parametrize("body", ["[[{}|x]]", "[[File:x.png|link={}]]", "[[File:x.png|thumb|link={}|x]]"])
def test_link_stays_on_site(body, target, expected):
    page = render(body.format(target))
    links = re.findall(r'href="([^"]*)"', page.html)
    assert links and set(links) == {expected}


@pytest.mark.parametrize(
    "link, expected",
    [
        ("Main Page", "/Main%20Page"),
        ("https://example.com/Manual.PDF", "https://example.com/Manual.PDF"),
        ("HTTPS://example.com/Manual.PDF", "HTTPS://example.com/Manual.PDF"),
    ],
)
def test_file_link_keeps_case(link, expected):
    page = render(f"[[File:x.png|link={link}]]")
    assert f'href="{expected}"' in page.html
    assert f'alt="{link}"' in page.html
    assert page.errors == []


def test_file_alt_keeps_case():
    page = render("[[File:x.png|Alt=Big Ben in London]]")
    assert 'alt="Big Ben in London"' in page.html
    assert page.errors == []
