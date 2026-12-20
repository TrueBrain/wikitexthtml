import pytest

from typing import Optional

from wikitexthtml import Page
from wikitexthtml.exceptions import InvalidTemplate


class PageTest(Page):
    templates_on_disk = {"A": "[{{{1}}}]", "Outer": "({{Missing}})"}

    def __init__(self, body: str) -> None:
        super().__init__("Test")
        self._body = body

    def page_load(self, page: str) -> str:
        return self._body

    def template_exists(self, template: str) -> bool:
        if ".." in template:
            raise InvalidTemplate(f'Template name "{template}" is invalid.')
        return template in self.templates_on_disk

    def template_load(self, template: str) -> str:
        return self.templates_on_disk[template]


class PageMissingTest(PageTest):
    def template_missing(self, template: str) -> Optional[str]:
        assert ".." not in template
        return f"<b>{template}</b>{{{{{{1|}}}}}}"


ERROR = 'Template "Missing" does not exist.'


@pytest.mark.parametrize(
    "body, default, custom",
    [
        ("{{Missing}}", "{{Missing}}", "<b>Missing</b>"),
        ("{{Missing|x}}", "{{Missing|x}}", "<b>Missing</b>x"),
        ("{{Missing|{{A|x}}}}", "{{Missing|{{A|x}}}}", "<b>Missing</b>[x]"),
        ("{{A|{{Missing}}}}", "[{{Missing}}]", "[<b>Missing</b>]"),
        ("{{Outer}}", "({{Missing}})", "(<b>Missing</b>)"),
    ],
)
def test_missing_template(body, default, custom):
    for cls, expected in ((PageTest, default), (PageMissingTest, custom)):
        page = cls(f"x {body}").render()
        assert page.html == f"<p>x {expected}</p>"
        assert page.errors == [ERROR]
        assert "Missing" in page.templates


@pytest.mark.parametrize("cls", [PageTest, PageMissingTest])
def test_invalid_template(cls):
    page = cls("{{../../etc/passwd}}").render()
    assert page.html == "<p>{{../../etc/passwd}}</p>"
    assert page.errors == ['Template name "../../etc/passwd" is invalid (template "{{../../etc/passwd}}").']
    assert page.templates == set()
