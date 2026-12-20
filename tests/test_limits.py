import html
import pytest
import re

from typing import Optional

from wikitexthtml import Page


def render(body, templates, **limits):
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def template_load(self, template: str) -> str:
            return templates[template]

        def template_exists(self, template: str) -> bool:
            return template in templates

        def page_exists(self, page: str) -> bool:
            return True

        def file_exists(self, file: str) -> bool:
            return True

        def clean_url(self, url: str) -> str:
            return url

        def clean_title(self, title: str) -> str:
            return title

        def file_get_link(self, url: str) -> str:
            return url

        def file_get_img(self, url: str, thumb: Optional[int] = None) -> str:
            return url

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


NESTING_ERROR = (
    "Page has templates, parameters, or links that are nested more than {} levels deep; those are shown as text."
)
LIST_ERROR = "Page has lists that are nested more than {} levels deep; the remaining list markers are shown as text."


def test_nesting_depth_limit_boundary():
    body = "{{#if:1|{{#if:1|x}}}}"
    page = render(body, {}, nesting_depth_limit=2)
    assert page.html == "<p>x</p>"
    assert page.errors == []

    page = render(body, {}, nesting_depth_limit=1)
    assert html.unescape(page.html) == "<p>{{#if:1|x}}</p>"
    assert page.errors == [NESTING_ERROR.format(1)]


@pytest.mark.parametrize(
    "opening, closing",
    [
        ("{{A|", "}}"),
        ("{{#if:1|", "}}"),
        ("{{{a|", "}}}"),
        ("[[File:a.png|thumb|", "]]"),
        ("{{A|[[a|", "]]}}"),
        # Here the first closing bracket doesn't count.
        ("{{A|[[a|}}]]", "}}"),
        ("{{A|<ref>}}</ref>", "}}"),
        ("[[File:a.png|<b ]]>", "]]"),
        # The templates result in something that is nested.
        ("{{OPEN}}", "{{CLOSE}}"),
    ],
)
def test_nesting_depth_limit(opening, closing):
    page = render(opening * 300 + "x" + closing * 300, {"A": "{{{1}}}", "OPEN": "{{#if:1|", "CLOSE": "}}"})
    assert page.errors.count(NESTING_ERROR.format(50)) == 1


def test_nesting_depth_limit_in_template():
    templates = {"A": "{{B|{{B|{{{1}}}}}}}", "B": "{{{1}}}"}

    page = render("{{A|{{B|x}}}}", templates, nesting_depth_limit=3)
    assert page.html == "<p>x</p>"
    assert page.errors == []

    # Neither the page nor the template reach the limit, but together they do.
    page = render("{{A|{{B|{{B|x}}}}}}", templates, nesting_depth_limit=3)
    assert html.unescape(page.html) == "<p>{{B|x}}</p>"
    assert page.errors == [NESTING_ERROR.format(3)]


def test_nesting_depth_limit_ignores_siblings():
    page = render("{{A|[[a]]}} <ref name=a />{{#if:1|<ref name=a />}} " * 200, {"A": "{{{1}}}"})
    assert page.errors == []


def test_nesting_depth_limit_keeps_snippets():
    page = render("{{#if:1|{{#if:1|<nowiki>{{b}}</nowiki>}}}}", {}, nesting_depth_limit=1)
    assert html.unescape(page.html) == "<p>{{#if:1|{{b}}}}</p>"
    assert page.errors == [NESTING_ERROR.format(1)]


@pytest.mark.parametrize(
    "body",
    [
        "<nowiki>" + "{{#if:1|" * 300 + "x" + "}}" * 300 + "</nowiki>",
        "<pre>" + "{{#if:1|" * 300 + "x" + "}}" * 300 + "</pre>",
        "<nowiki>{{#if:1|</nowiki>" * 300 + "x" + "<nowiki>}}</nowiki>" * 300,
    ],
    ids=["nowiki", "pre", "separate"],
)
def test_nested_text_in_snippet_is_not_an_error(body):
    page = render(body, {})
    assert "{{#if:1|" * 300 + "x" + "}}" * 300 in html.unescape(page.html)
    assert page.errors == []


@pytest.mark.parametrize("marker", ["*", "#", ":", ";"])
def test_list_depth_limit(marker):
    page = render(marker * 100 + " x", {})
    assert len(re.findall("<(?:li|dd|dt)>", page.html)) == 100
    assert page.errors == []

    page = render(marker * 2000 + " x\n" + marker * 2000 + " y", {})
    assert len(re.findall("<(?:li|dd|dt)>", page.html)) == 101
    assert marker * 1900 + " x" in page.html
    assert page.errors == [LIST_ERROR.format(100)]


def test_image_title_has_no_html():
    page = render("[[File:a.png|see [[b]] <nowiki><i></nowiki> 1 < 2]]", {})
    assert 'title="see b &lt;i&gt; 1 &lt; 2"' in page.html


def test_nested_images_do_not_grow_exponentially():
    page = render("[[File:a.png|" * 40 + "x" + "]]" * 40, {})
    assert len(page.html) < 10000
    assert page.errors == []


def test_error_size_limit():
    page = render("[[File:a.png" + "|a" * 20000 + "]]", {})
    assert len(page.errors) == 1001
    assert all(len(error) <= 500 for error in page.errors)
    assert page.errors[0].startswith('Image "File:a.png" has option "a" and "a"; either one of them is not a valid')
    assert " [...] " in page.errors[0]
    assert page.errors[0].endswith('|a|a]]").')


def test_error_size_limit_boundary():
    error = 'Namespace "a" is an unknown namespace (wikilink "[[A:B]]").'
    assert render("[[A:B]]", {}, error_size_limit=len(error)).errors == [error]

    page = render("[[A:B]]", {}, error_size_limit=len(error) - 1)
    assert page.errors == ['Namespace "a" is an unknown namespace (w [...] "[[A:B]]").']
    assert len(page.errors[0]) == len(error) - 1


def test_error_count_limit_boundary():
    errors = ['Namespace "a" is an unknown namespace (wikilink "[[A:B]]").'] * 2
    assert render("[[A:B]]" * 2, {}, error_count_limit=2).errors == errors

    page = render("[[A:B]]" * 4, {}, error_count_limit=2)
    assert page.errors == errors + ["Page has more than 2 errors; the remaining errors are not shown."]


def test_limit_errors_ignore_error_count_limit():
    page = render("{{A}}{{A}}", {"A": "x"}, error_count_limit=0, template_count_limit=1)
    assert page.errors == ["Page expands to more than 1 templates; the remaining templates are not expanded."]

    page = render("<nowiki>xxxxx</nowiki>", {}, error_count_limit=0, expansion_size_limit=4)
    assert len(page.errors) == 1
    assert "more than 4 characters in tables, tags, and preformatted blocks" in page.errors[0]


def test_errors_do_not_remove_snippets():
    body = "<nowiki>keep</nowiki> [[File:a.png|<nowiki>" + "y" * 100 + "</nowiki>" + "|a" * 50 + "]]"
    page = render(body, {}, expansion_size_limit=1000)
    assert "keep" in page.html
    assert len(page.errors) == 50
    assert not any("blocks that do not fit" in error for error in page.errors)
