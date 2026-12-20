import pytest

from wikitexthtml import Page


def render(body: str, enable_syntax_highlight: bool = False) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

        def template_load(self, template: str) -> str:
            return "{{{1|default}}}-{{{²|default}}}-{{{" + "9" * 5000 + "|default}}}"

        def template_exists(self, template: str) -> bool:
            return True

        def file_exists(self, file: str) -> bool:
            return True

        def file_get_link(self, url: str) -> str:
            return url

        def file_get_img(self, url: str, thumb: int = None) -> str:
            return url

    return PageTest("Test").render(enable_syntax_highlight=enable_syntax_highlight)


INVALID_NUMBERS = ["abc", "-5", "²", "9" * 5000]


@pytest.mark.parametrize("value", INVALID_NUMBERS)
def test_file_invalid_size(value):
    html = render("[[File:a.png]]").html

    for size in (f"{value}px", f"x{value}px"):
        page = render(f"[[File:a.png|{size}]]")
        assert len(page.errors) == 1
        assert page.html == html


def test_file_invalid_width_valid_height():
    page = render("[[File:a.png|²x50px]]")
    assert len(page.errors) == 1
    assert 'height="50"' in page.html
    assert " width=" not in page.html


def test_file_valid_size():
    page = render("[[File:a.png|100x50px]]")
    assert page.errors == []
    assert 'width="100" height="50"' in page.html

    assert ' width="100"' in render("[[File:a.png|100px]]").html
    assert ' height="50"' in render("[[File:a.png|x50px]]").html


def test_file_invalid_size_keeps_earlier_size():
    assert ' width="100"' in render("[[File:a.png|100px|shown in px]]").html


def test_parameter_invalid_number():
    assert render("{{a|b}}").html == "<p>b-default-default</p>"


def test_syntaxhighlight_invalid_start():
    body = '<syntaxhighlight lang="python" line start="{}">a</syntaxhighlight>'
    page = render(body.format("9" * 5000), enable_syntax_highlight=True)
    assert page.errors == ["Syntax highlighting: invalid line number to start at."]
    assert page.html == render(body.format("1"), enable_syntax_highlight=True).html
