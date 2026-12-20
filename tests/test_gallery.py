import pytest

from wikitexthtml import Page
from wikitexthtml.exceptions import InvalidWikiLink


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

        def file_exists(self, file: str) -> bool:
            if ".." in file:
                raise InvalidWikiLink(f'File name "{file}" is invalid.')
            return file != "missing.png"

        def file_get_link(self, url: str) -> str:
            assert ".." not in url
            return f"/File/{url}"

        def file_get_img(self, url: str, thumb: int = None) -> str:
            assert ".." not in url and url != "missing.png"
            return f"/uploads/{url}"

    return PageTest("Test").render()


def gallery(attrs: str) -> Page:
    return render(f"<gallery{attrs}>\nFile:a.png|Title\n</gallery>")


@pytest.mark.parametrize("attr", ["widths", "heights", "perrow"])
@pytest.mark.parametrize("value", ["", "abc", "-5", "1.5", "²"])
def test_gallery_invalid_number(attr, value):
    page = gallery(f' {attr}="{value}"')
    assert len(page.errors) == 1
    assert page.html == gallery("").html


def test_gallery_very_long_number():
    # Whether this is accepted depends on the Python version.
    gallery(' widths="' + "9" * 5000 + '"')


def test_gallery_valid_number():
    page = gallery(' widths="200px" heights="100" perrow="2"')
    assert page.errors == []
    assert "max-width: 200px; max-height: 100px;" in page.html
    assert '<ul class="gallery" style="max-width: 486px;">' in page.html


@pytest.mark.parametrize("name", ["a.png", " a.png ", "<nowiki>a.png</nowiki>"])
def test_gallery_file(name):
    page = render(f"<gallery>\nFile:{name}|Title\n</gallery>")
    assert page.errors == []
    assert '<a href="/File/a.png">' in page.html
    assert '<img src="/uploads/a.png"' in page.html


@pytest.mark.parametrize("name", ["missing.png", "<nowiki>missing.png</nowiki>"])
def test_gallery_missing_file(name):
    page = render(f"<gallery>\nFile:{name}|Title\n</gallery>")
    assert page.errors == ['Upload "File:missing.png" does not exist (gallery entry "File:missing.png").']
    assert '<a href="/File/missing.png" class="new">File:missing.png</a>' in page.html
    assert "Title" in page.html
    assert "<img" not in page.html


def test_gallery_invalid_file():
    page = render("<gallery>\nFile:../../a.png|Bad\nFile:b.png|Good\n</gallery>")
    assert page.errors == ['File name "../../a.png" is invalid (gallery entry "File:../../a.png").']
    assert page.html.count("<li") == 1
    assert "Good" in page.html
