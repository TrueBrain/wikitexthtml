import regex

from ..prototype import WikiTextHtml

# Tags of which wikitextparser processes the content on its own. The names are
# the same as it uses.
EXTENSION_TAGS = (
    "categorytree|ce|charinsert|chem|gallery|graph|hiero|imagemap|includeonly|indicator|inputbox|languages|mapframe"
    "|maplink|math|noinclude|nowiki|onlyinclude|pagelist|pagequality|pages|poem|pre|ref|references|score|section"
    "|source|syntaxhighlight|templatedata|templatestyles|timeline"
)

TOKEN_PATTERN = regex.compile(
    r"(?P<open>\{{2,}|\[{2,})"
    r"|(?P<close>\}{2,}|\]{2,})"
    rf"|<(?P<start>{EXTENSION_TAGS})(?=[\s>/])"
    rf"|</(?P<end>{EXTENSION_TAGS})\s*+>"
    r"|(?P<tag></?[a-z])"
    r"|(?P<tag_end>>)",
    regex.IGNORECASE,
)

ENTITIES = str.maketrans({char: f"&#{ord(char)};" for char in "{}[]|"})


class _Scanner:
    """
    Escape what is nested deeper than the limit.

    This follows wikitextparser in what closes what, but where that depends on
    the details, it assumes the bracket is not closed. So it can consider text
    to be nested deeper than it really is, but not less deep.
    """

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.exceeded = False
        # The brackets that are still open: [character, amount, is escaped].
        self._open = []
        self._depth = 0
        # What is closed in an extension tag has to be opened there too.
        self._extensions = []
        # And inside any tag, this is the case for links.
        self._tag = None
        self._is_extension_tag = False

    @property
    def _is_escaping(self):
        return bool(self._open) and self._open[-1][2]

    def _push(self, brackets: str) -> str:
        fits = 0 if self._is_escaping else min(len(brackets), 2 * (self.limit - self._depth))
        # A single bracket that remains has no meaning.
        if len(brackets) - fits < 2:
            fits = len(brackets)

        for amount, is_escaped in ((fits, False), (len(brackets) - fits, True)):
            if amount:
                self._open.append([brackets[0], amount, is_escaped])
                self._depth += amount // 2

        if fits == len(brackets):
            return brackets
        self.exceeded = True
        return brackets[:fits] + brackets[fits:].translate(ENTITIES)

    def _pop(self, brackets: str) -> str:
        opening = "{" if brackets[0] == "}" else "["
        base = self._extensions[-1][1] if self._extensions else 0
        if opening == "[" and self._tag is not None:
            base = max(base, self._tag)

        result = ""
        while len(brackets) >= 2 and len(self._open) > base and self._open[-1][0] == opening:
            _, available, is_escaped = self._open[-1]
            amount = min(available, len(brackets), 3 if opening == "{" else 2)

            self._depth -= available // 2
            if available - amount >= 2:
                self._open[-1][1] -= amount
                self._depth += self._open[-1][1] // 2
            else:
                self._open.pop()

            result += brackets[:amount].translate(ENTITIES) if is_escaped else brackets[:amount]
            brackets = brackets[amount:]

        return result + (brackets.translate(ENTITIES) if self._is_escaping else brackets)

    def _text(self, text: str) -> str:
        return text.translate(ENTITIES) if self._is_escaping else text

    def feed(self, text: str) -> str:
        result = []
        last = 0
        for match in TOKEN_PATTERN.finditer(text):
            result.append(self._text(text[last : match.start()]))
            last = match.end()

            kind = match.lastgroup
            if kind == "open":
                result.append(self._push(match[0]))
                continue
            if kind == "close":
                result.append(self._pop(match[0]))
                continue

            result.append(match[0])
            if kind in ("start", "tag"):
                if self._tag is None:
                    self._tag = len(self._open)
                if kind == "start":
                    self._extensions.append((match["start"].lower(), len(self._open)))
                    self._is_extension_tag = True
                continue

            if kind == "end":
                name = match["end"].lower()
                if any(extension == name for extension, _ in self._extensions):
                    while self._extensions.pop()[0] != name:
                        pass
            elif self._is_extension_tag and text.endswith("/", 0, match.start()):
                # Self-closing, so it has no content.
                self._extensions.pop()
            self._tag = None
            self._is_extension_tag = False

        result.append(self._text(text[last:]))
        return "".join(result)


def escape_deep(instance: WikiTextHtml, text: str) -> str:
    """
    Escape the brackets of templates, links, etc that are nested too deep.

    The time it takes to parse text increases a lot with how deep it is nested.
    """
    limit = instance.nesting_depth_limit
    # Most text can never reach the limit, and this is a lot quicker.
    if text.count("{{") + text.count("[[") <= limit:
        return text

    scanner = _Scanner(limit)
    # A marker of a snippet has to remain as-is.
    result = "".join(part if i % 2 else scanner.feed(part) for i, part in enumerate(instance.split_snippets(text)))
    return result if scanner.exceeded else text


def replace(instance: WikiTextHtml, text: str) -> str:
    """Similar to escape_deep(), but for text that has a meaning; so report it."""
    result = escape_deep(instance, text)
    if result is not text:
        instance.add_limit_error(
            "nesting_depth_limit",
            f"Page has templates, parameters, or links that are nested more than {instance.nesting_depth_limit} "
            f"levels deep; those are shown as text.",
        )
    return result
