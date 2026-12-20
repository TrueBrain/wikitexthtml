from html.parser import HTMLParser

import wikitexthtml  # noqa: F401


def test_import_keeps_html_parser_intact():
    # Our own parsers treat <script> as any other tag; those of others shouldn't.
    class TagParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tags = []

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)

    parser = TagParser()
    parser.feed('<script>var a = "<img src=x>";</script>')
    assert parser.tags == ["script"]
