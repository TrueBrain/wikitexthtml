import pytest

from wikitexthtml import Page


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

    return PageTest("Test").render()


@pytest.mark.parametrize(
    "expr, result",
    [
        ("0 and 0", 0),
        ("1 and 0", 0),
        ("1 and 1", 1),
        ("2 and 1", 1),
        ("1.5 and 1", 1),
        ("0.0 and 1", 0),
        ("0 or 0", 0),
        ("1 or 0", 1),
        ("2 or 1", 1),
        ("0 or 1.5", 1),
        ("0.0 or 0", 0),
    ],
)
def test_expr_logic(expr, result):
    assert render(f"{{{{#expr:{expr}}}}}").html == f"<p>{result}</p>"
    assert render(f"{{{{#ifexpr:{expr}|1|0}}}}").html == f"<p>{result}</p>"
