import pytest

from wikitexthtml import Page

ERROR = "Expression error: Invalid or out of range operand"


def render(wikitext):
    class PageTest(Page):
        def page_load(self, page: str) -> str:
            return wikitext

        def page_exists(self, page: str) -> bool:
            return True

    return PageTest("Test").render().html


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("1 + 2 * 3", "7"),
        ("10 / 4", "2.5"),
        ("7 mod 4", "3"),
        ("2 ^ 10", "1024"),
        ("2 ^ -1", "0.5"),
        ("2 ^ 0.5", "1.414213562373"),
        ("1234 round -2", "1200"),
        ("3.14159 round 2", "3.14"),
        ("pi", "3.14159265359"),
        ("PI * 2", "6.28318530718"),
        ("ABS (0 - 2)", "2"),
        # Integers are exact as long as they fit in 64 bits.
        ("2 ^ 62", "4611686018427387904"),
        ("9223372036854775807", "9223372036854775807"),
        ("2 ^ 100", "1.2676506002282294e+30"),
    ],
)
def test_expr(expr, expected):
    assert render("{{#expr:" + expr + "}}") == f"<p>{expected}</p>"


@pytest.mark.parametrize("expr", ["10 ^ 400", "(0 - 8) ^ 0.5", "0 ^ -1"])
def test_expr_invalid_power(expr):
    assert render("{{#expr:" + expr + "}}") == f"<p>{ERROR}</p>"


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("9 ^ (9 ^ 8)", ERROR),
        ("5 round (0 - 99999999)", "no"),
        ("5 round 99999999", "yes"),
        ("pi * 9999999999", "yes"),
    ],
)
def test_expr_is_bounded(expr, expected):
    """These used to hang the process or exhaust its memory."""
    assert render("{{#ifexpr:" + expr + "|yes|no}}") == f"<p>{expected}</p>"
