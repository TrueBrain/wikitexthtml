import pytest

from wikitexthtml import Page


def render(body: str) -> Page:
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return body

        def page_exists(self, page: str) -> bool:
            return True

    return PageTest("Test").render()


@pytest.mark.parametrize("expr", ["1 / 0", "1 mod 0", "1 mod 0.0"])
def test_expr_division_by_zero(expr):
    assert render(f"{{{{#expr:{expr}}}}}").html == "<p>Expression error: Division by zero</p>"
    assert render(f"{{{{#ifexpr:{expr}|a|b}}}}").html == "<p>Expression error: Division by zero</p>"


@pytest.mark.parametrize(
    "expr",
    ["ln 0", "acos 2", "exp 9999", "10.0^999", "0^(0-1)", "trunc 9e999", "floor ((0-8)^0.5)", "((0-8)^0.5) < 1", "."],
)
def test_expr_invalid_operand(expr):
    assert render(f"{{{{#expr:{expr}}}}}").html == "<p>Expression error: Invalid or out of range operand</p>"
    assert render(f"{{{{#ifexpr:{expr}|a|b}}}}").html == "<p>Expression error: Invalid or out of range operand</p>"


def test_expr_complex_result():
    # This only fails when converting the result to a string.
    assert render("{{#expr:(0-8)^0.5}}").html == "<p>Expression error: Invalid or out of range operand</p>"


@pytest.mark.parametrize("expr, result", [("7 mod 4", "3"), ("1 / 4", "0.25"), ("ln 1", "0"), ("2^3", "8")])
def test_expr_valid(expr, result):
    assert render(f"{{{{#expr:{expr}}}}}").html == f"<p>{result}</p>"
