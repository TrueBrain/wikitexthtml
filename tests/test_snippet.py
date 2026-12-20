import pytest

from wikitexthtml import Page


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

        def template_missing(self, template: str) -> str:
            return ""

        def template_exists(self, template: str) -> bool:
            return False

    return PageTest("Test").render()


@pytest.mark.parametrize(
    "body",
    [
        "{{__snippet}}",
        "{{__snippet|post}}",
        "{{__snippet|post|abc}}",
        "{{__snippet|post|999}}",
        "{{__snip<!-- -->pet|post|999}}",
        "{{__snip<noinclude>pet</noinclude>|post|999}}",
        "{{__snip{{{x|pet}}}|post|999}}",
        "{{__{{lc:SNIPPET}}|post|999}}",
    ],
)
def test_snippet_marker_is_unknown_template(body):
    page = render(body)
    assert page.html == ""
    assert page.errors == ['Template "__snippet" does not exist.']


def test_snippet_marker_in_nowiki():
    assert render("<nowiki>{{__snippet|post|0}}</nowiki>").html == "<p>{{__snippet|post|0}}</p>"


def test_snippet_marker_cannot_reference_other_snippet():
    assert render("<nowiki>a</nowiki>{{__snippet|post|0}}").html == "<p>a</p>"


def test_snippet_nested_in_table():
    assert "<b>[[a]]</b>" in render("{|\n| '''<nowiki>[[a]]</nowiki>'''\n|}").html
