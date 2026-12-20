import pytest

from wikitexthtml import Page


def render(body, templates, **limits):
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def template_load(self, template: str) -> str:
            return templates[template]

        def template_exists(self, template: str) -> bool:
            return template in templates

    for name, value in limits.items():
        assert hasattr(Page, name)
        setattr(PageTest, name, value)

    return PageTest("Test").render()


def chain(length, body, last):
    """Create templates C0 .. C<length>, where NEXT in the body is the name of the next template."""
    templates = {f"C{i}": body.replace("NEXT", f"C{i + 1}") for i in range(length)}
    templates[f"C{length}"] = last
    return templates


def test_within_limits():
    page = render("{{A|x}} {{A|y}}", {"A": "[{{B|{{{1}}}}}]", "B": "<b>{{{1}}}</b>"})
    assert page.html == "<p>[<b>x</b>] [<b>y</b>]</p>"
    assert page.errors == []


@pytest.mark.parametrize(
    "body, templates, error",
    [
        ("{{A}}", {"A": "{{B}}{{B}}", "B": "{{A}}{{A}}"}, "5000 templates"),
        ("{{C0}}", chain(40, "{{NEXT}}{{NEXT}}", "x"), "5000 templates"),
        ("{{C0|xxxxxxxxxx}}", chain(40, "{{NEXT|{{{1}}}{{{1}}}}}", "{{{1}}}"), "5242880 characters"),
        ("{{A|" + "x" * 100000 + "}}", {"A": "{{{1}}}" * 1000}, "5242880 characters"),
        ("{{A|<nowiki>" + "x" * 100000 + "</nowiki>}}", {"A": "{{{1}}}" * 1000}, "5242880 characters"),
    ],
    ids=["mutual", "chain", "argument-doubling", "argument-repeat", "snippet-repeat"],
)
def test_default_limits_stop_exponential_growth(body, templates, error):
    page = render(body, templates)
    assert len(page.html) < 2 * Page.expansion_size_limit
    assert len([e for e in page.errors if f"more than {error}" in e]) == 1


def test_count_limit_boundary():
    assert render("{{A}}{{A}}", {"A": "x"}, template_count_limit=2).errors == []

    page = render("{{A}}{{A}}{{A}}", {"A": "x"}, template_count_limit=2)
    assert page.html == "<p>{{A}}xx</p>"
    assert page.errors == ["Page expands to more than 2 templates; the remaining templates are not expanded."]


def test_depth_limit_boundary():
    page = render("{{C0}}", chain(99, "{{NEXT}}", "x"))
    assert page.html == "<p>x</p>"
    assert page.errors == []

    page = render("{{C0}}", chain(1000, "{{NEXT}}", "x"))
    assert page.html == "<p>{{C100}}</p>"
    assert page.errors == ['Template "C100" is nested more than 100 levels deep (nesting depth limit reached).']


def test_substitution_limit():
    page = render("{{A|x}}", {"A": "{{{1}}}" * 3}, substitution_count_limit=2)
    assert page.html == "<p>{{A|x}}</p>"
    assert page.errors == ["Page expands to more than 2 template parameters; the remaining templates are not expanded."]


def test_template_limit_keeps_snippets():
    page = render("<nowiki>''keep''</nowiki> {{A}}", {"A": "x"}, template_count_limit=0)
    assert page.html == "<p>''keep'' {{A}}</p>"


def test_parameters_on_page_are_not_limited():
    page = render("{{{1|a}}}{{{2|b}}}", {}, substitution_count_limit=1, expansion_size_limit=1)
    assert page.html == "<p>ab</p>"
    assert page.errors == []


@pytest.mark.parametrize("body, html", [("{}", ""), ("a {} b", "<p>a  b</p>")], ids=["only-snippet", "with-text"])
def test_snippet_limit(body, html):
    page = render(body.format("<nowiki>xxxxx</nowiki>"), {}, expansion_size_limit=4)
    assert page.html.strip() == html
    assert len(page.errors) == 1
    assert "more than 4 characters in tables, tags, and preformatted blocks" in page.errors[0]


def test_limits_are_per_render():
    page = render("{{A}}", {"A": "x"}, template_count_limit=1)
    assert page.render().html == "<p>x</p>"
    assert page.errors == []
