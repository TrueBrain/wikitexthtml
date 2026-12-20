import pytest

from wikitexthtml import Page


class PageTest(Page):
    def __init__(self, body: str) -> None:
        super().__init__("Test")
        self.body = body

    def page_load(self, page: str) -> str:
        return self.body

    def page_exists(self, page: str) -> bool:
        return True

    def file_exists(self, file: str) -> bool:
        return True

    def clean_url(self, url: str) -> str:
        return url

    def clean_title(self, title: str) -> str:
        return title

    def file_get_link(self, url: str) -> str:
        return f"/File/{url}"

    def file_get_img(self, url: str, thumb: int = None) -> str:
        return f"/uploads/{url}"


@pytest.mark.parametrize(
    "body, expected",
    [
        ("<img src=x onerror=alert(1)>", '<img src="x">'),
        ("<IMG SRC=x OnError=alert(1)>", '<img src="x">'),
        ('<b data-x="1" onclick="alert(1)">x</b>', "<b>x</b>"),
        ('{|\n|+ onclick="alert(1)" | x\n|}', "<caption> x\n</caption>"),
        ('<div href="/x">x</div>', "<div><p>x</p></div>"),
    ],
)
def test_attribute_not_allowed(body, expected):
    page = PageTest(body).render()
    assert expected in page.html
    assert page.errors


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        " javascript:alert(1)",
        "jav&#x09;ascript:alert(1)",
        "java&Tab;script:alert(1)",
        "&#1;javascript:alert(1)",
        "javascript&colon;alert(1)",
        "vbscript:alert(1)",
        "data:text/html,x",
    ],
)
def test_url_not_allowed(url):
    page = PageTest(f'<a href="{url}">x</a>').render()
    assert page.html == "<a>x</a>"
    assert len(page.errors) == 1


def test_url_double_encoded():
    # Decoding this once does not give a scheme, but decoding it twice does.
    page = PageTest('<a href="javascript&amp;colon;alert(1)">x</a>').render()
    assert page.html == '<a href="javascript&amp;colon;alert(1)">x</a>'


@pytest.mark.parametrize("url", ["/?a=1&amp;b=2", "//example.com/", "/en/Page", "#a:b"])
def test_url_allowed(url):
    page = PageTest(f'<a href="{url}">x</a>').render()
    assert page.html == f'<a href="{url}">x</a>'
    assert page.errors == []


@pytest.mark.parametrize("url", ["https://example.com/?a=1&amp;b=2", "irc://example.com/x", "mailto:a@example.com"])
def test_external_link_allowed(url):
    page = PageTest(f"[{url} x]").render()
    assert f'href="{url}"' in page.html
    assert page.errors == []


@pytest.mark.parametrize(
    "url",
    [
        "//evil.example/x.gif",
        # Without encoding, these are turned into an external link first.
        "&#104;ttps://evil.example/x.gif",
        "&#72;TTP://evil.example/x.gif",
        "https:evil.example/x.gif",
        "https:/evil.example/x.gif",
        "///evil.example/x.gif",
        "/\\evil.example/x.gif",
        "\\\\evil.example/x.gif",
        "/&#9;/evil.example/x.gif",
        "&#1;//evil.example/x.gif",
        # Not whitespace for a browser, but we do remove it from the value.
        "&nbsp;//evil.example/x.gif",
        "//cdn.example.evil.example/x.gif",
        "//sub.cdn.example/x.gif",
        "//cdn.example:81/x.gif",
        "//cdn.example@evil.example/x.gif",
        "//evil.example\\@cdn.example/x.gif",
        "//evil.example/cdn.example",
    ],
)
def test_image_host_not_allowed(url):
    page = PageTest(f'<img src="{url}" alt="x">')
    page.image_hosts = ("cdn.example",)
    page.render()
    assert page.html == '<img alt="x">'
    assert len(page.errors) == 1


@pytest.mark.parametrize("url", ["x.gif", "/x.gif", "../x.gif", "?x=//a", "/x//a:b.gif", "#a"])
def test_image_same_site(url):
    page = PageTest(f'<img src="{url}">').render()
    assert page.html == f'<img src="{url}">'
    assert page.errors == []


@pytest.mark.parametrize("url", ["//cdn.example/x.gif", "https://CDN.example/x.gif", "http://cdn.example:81?x"])
def test_image_host_allowed(url):
    # Without encoding, this is turned into an external link first.
    page = PageTest(f'<img src="{url.replace("h", "&#104;", 1)}">')
    page.image_hosts = ("Cdn.example", "cdn.example:81")
    page.render()
    assert page.html == f'<img src="{url}">'
    assert page.errors == []


def test_image_host_file():
    class PageCdn(PageTest):
        def file_get_img(self, url: str, thumb: int = None) -> str:
            return f"//cdn.example/{url}"

    page = PageCdn("[[File:a.png]]").render()
    assert "src=" not in page.html
    assert page.errors == ['Image "//cdn.example/a.png" is on a site that is not allowed.']

    PageCdn.image_hosts = ("cdn.example",)
    page = PageCdn("[[File:a.png]]").render()
    assert 'src="//cdn.example/a.png"' in page.html
    assert page.errors == []


@pytest.mark.parametrize(
    "style",
    [
        "position: fixed",
        "position: sticky !important",
        "POSITION : FIXED",
        "position: fi\\78 ed",
        "position: /**/fixed",
        "background: url(//example.com/x)",
        "background: URL (x)",
        "background-image: linear-gradient(red, blue), url(x)",
        "background: u\\72l(x)",
        "background: image-set('x' 1x)",
        "width: expression(alert(1))",
        "-moz-binding: none",
        "-moz-border-radius: 1px",
        "behavior: none",
        "--x: 1",
        "color: red{position:fixed}",
        "yiyle",
    ],
)
def test_style_not_allowed(style):
    page = PageTest(f'<b style="color: red; {style}; width: 1px">x</b>').render()
    assert page.html == '<b style="color: red; width: 1px">x</b>'
    assert len(page.errors) == 1


def test_legacy_attribute_allowed():
    page = PageTest('<div align="center">x</div>').render()
    assert page.html == '<div align="center"><p>x</p></div>'
    assert page.errors == []


def test_style_from_attribute():
    page = PageTest('{|\n| width="1px; position: fixed" | x\n|}').render()
    assert '<td style="width: 1px;">' in page.html


@pytest.mark.parametrize(
    "style",
    [
        "position: absolute; top: 0;",
        "color: rgb(1, 2, 3)",
        "background: linear-gradient(red, blue)",
        "width: calc(100% - 1px)",
    ],
)
def test_style_allowed(style):
    page = PageTest(f'<b style="{style}">x</b>').render()
    assert page.html == f'<b style="{style}">x</b>'
    assert page.errors == []


@pytest.mark.parametrize(
    "attributes, expected",
    [
        ('target="foo"', 'target="foo" rel="noopener"'),
        ('target="_blank"', 'target="_blank" rel="noopener"'),
        ('TARGET="foo" REL="Opener"', 'target="foo" rel="noopener"'),
        ('target="foo" rel', 'target="foo" rel="noopener"'),
        ('target="foo" rel="nofollow noopener"', 'target="foo" rel="nofollow noopener"'),
        # A non-breaking space does not separate values for a browser.
        ('target="foo" rel="nofollow&nbsp;noopener"', 'target="foo" rel="nofollow noopener"'),
        ('rel="nofollow"', 'rel="nofollow"'),
    ],
)
def test_link_target_noopener(attributes, expected):
    page = PageTest(f'<a href="/x" {attributes}>x</a>').render()
    assert page.html == f'<a href="/x" {expected}>x</a>'
    assert page.errors == []


def test_wikilink_fragment():
    page = PageTest('[[Page#x" onmouseover="alert(1)|x]]').render()
    title = "x&quot; onmouseover=&quot;alert(1)"
    assert page.html == f'<a href="/Page#{title}" title="Page#{title}">x</a>'


def test_entity_not_double_escaped():
    assert 'title="a&amp;b"' in PageTest("[[File:a.png|a&amp;b]]").render().html
    assert 'href="/Page#a&amp;b" title="Page#a&amp;b"' in PageTest("[[Page#a&amp;b|x]]").render().html


def test_error_reported_once():
    page = PageTest("<b x=1>x</b><b x=1 y=1>x</b><b y=1>x</b>").render()
    assert page.errors == [
        'Attribute "x" on tag "b" is not allowed.',
        'Attribute "y" on tag "b" is not allowed.',
    ]


@pytest.mark.parametrize(
    "body, expected",
    [
        ("<b y&z=1>x</b>", 'Attribute "y&z" on tag "b" is not allowed.'),
        ('<a href="x:a&lt;b&amp;c">x</a>', 'URL "x:a<b&c" on tag "a" is not allowed.'),
        ("<b style=\"x: 'a' & 'b'\">x</b>", "Style \"x: 'a' & 'b'\" on tag \"b\" is not allowed."),
    ],
)
def test_error_is_plain_text(body, expected):
    # Like all other errors; it is up to the application to escape them.
    assert PageTest(body).render().errors == [expected]
