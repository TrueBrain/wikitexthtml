import pytest

from wikitexthtml import Page


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

        def file_get_link(self, url: str) -> str:
            return url

        def file_get_img(self, url: str, thumb: int = None) -> str:
            return url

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
