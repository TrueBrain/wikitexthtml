import html
import re
import secrets
import wikitextparser

from typing import (
    Callable,
    List,
    Set,
    Tuple,
)

from .exceptions import ExpansionLimitReached
from .prototype import WikiTextHtml
from .render import (
    bold_and_italic,
    external_link,
    list_,
    nesting,
    parameter,
    parser_function,
    postprocess,
    preprocess,
    section,
    table,
    tag,
    template,
    wikilink,
)


class Page(WikiTextHtml):
    # Limits on how much a page can expand to, and how deep it can be nested;
    # override them in a subclass if needed. Without these, a tiny page can
    # expand to an endless amount of text, or take very long to render.
    template_depth_limit = 100
    template_count_limit = 5000
    substitution_count_limit = 50000
    expansion_size_limit = 5 * 1024 * 1024  # In characters.
    nesting_depth_limit = 50
    list_depth_limit = 100
    error_count_limit = 1000
    error_size_limit = 500  # In characters, per error.

    # Other sites that images can be loaded from, like "cdn.example.org".
    image_hosts = ()  # type: Tuple[str, ...]

    def __init__(self, page: str) -> None:
        self._page = page
        self._snippet = []  # type: List[str]
        # Random, so the content of a page can never contain a valid marker.
        self._snippet_name = f"__snippet_{secrets.token_hex(16)}"
        self._snippet_pattern = re.compile(r"(\{\{" + self._snippet_name + r"\|\w+\|\d+\|\w+\}\})")
        self._templates = set()  # type: Set[str]
        self._errors = []  # type: List[str]
        self._template_path = []  # type: List[str]
        self._reset_limits()

    def _reset_limits(self):
        self._template_count = 0
        self._substitution_count = 0
        self._expansion_size = 0
        self._expansion_halted = False
        self._snippet_size = 0
        self._snippet_halted = False
        self._error_count = 0
        self._error_snippet_size = 0
        self._limit_errors = set()  # type: Set[str]

    def prepare(self, body, enable_syntax_highlight=False) -> wikitextparser.WikiText:
        self._reset_limits()

        if enable_syntax_highlight:
            body = preprocess.highlight_syntax(self, body)
        else:
            body = preprocess.replace_syntax_highlight_with_pre(self, body)

        body = preprocess.begin(self, body)
        body = nesting.replace(self, body)
        body = preprocess.pre_block(self, body)
        body = preprocess.hr_line(self, body)

        wtp = wikitextparser.parse(body)

        parameter.replace(self, wtp, [])
        parser_function.replace(self, wtp)

        assert len(self._template_path) == 0
        template.replace(self, wtp)
        assert len(self._template_path) == 0

        # Templates can each contain a part of something that is nested.
        return wikitextparser.parse(nesting.replace(self, wtp.string))

    def render_page(self, wtp: wikitextparser.WikiText) -> str:
        tag.call_hooks(self, wtp)

        # We reload the parser, as some tags are also processed by
        # wikitextparser (while we just removed them).
        wtp = wikitextparser.parse(wtp.string)

        # Order is important. Lists inside tables will be rendered by the
        # tables; all other lists are rendered after that.
        table.replace(self, wtp)
        list_.replace(self, wtp)

        # We reload the parser, as we are going to iterate over templates
        # again. We can only do this once every reload.
        wtp = wikitextparser.parse(wtp.string)
        self._replace_snippets(wtp, "wikilink")

        wikilink.replace(self, wtp)

        # Reload the template; external links are, in contrast to other
        # entries, not automatically recalculated by wikitextparser.
        # See: https://github.com/5j9/wikitextparser/issues/74
        wtp = wikitextparser.parse(wtp.string)

        bold_and_italic.replace(self, wtp)
        external_link.replace(self, wtp)

        # We inject the TOC now; this requires a reload of the
        # wikitextparser.
        body = section.toc(self, wtp)
        wtp = wikitextparser.parse(body)
        self._replace_snippets(wtp, "post")

        # Reload the parser; if the page was a single snippet that is now
        # empty, wikitextparser considers the whole document as removed.
        # Together, the snippets can contain something that is nested too deep.
        wtp = wikitextparser.parse(nesting.escape_deep(self, wtp.string))

        section.replace(self, wtp)

        return postprocess.replace(self, wtp.string)

    def render(self, body: str = None, enable_syntax_highlight=False) -> "Page":
        body = self.page_load(self._page)
        wtp = self.prepare(body, enable_syntax_highlight)
        self._html = self.render_page(wtp)
        return self

    def store_snippet(self, snippet):
        self._snippet.append(snippet)
        return len(self._snippet) - 1

    def split_snippets(self, text: str) -> List[str]:
        """Split text in parts, where every odd part is a snippet marker."""
        return self._snippet_pattern.split(text)

    def split_options(self, text: str) -> List[str]:
        """Split text on |, except for those that are part of a snippet marker."""
        options = [""]
        for i, part in enumerate(self.split_snippets(text)):
            if i % 2:
                options[-1] += part
            else:
                first, *others = part.split("|")
                options[-1] += first
                options.extend(others)
        return options

    def has_snippet(self, text: str) -> bool:
        return self._snippet_pattern.search(text) is not None

    def resolve_snippets(self, text: str) -> str:
        """
        Replace the snippet markers in text with the HTML they stand for.

        Only use this to look at the content. What goes back in the page should
        use the marker, as otherwise the content is processed as wikitext.
        """
        return self._resolve_snippets(text, self._charge_snippet)

    def _resolve_snippets(self, text: str, charge: Callable[[int], bool]) -> str:
        def resolve(match):
            snippet = self._snippet[int(match[0].split("|")[2])]
            if not charge(len(snippet)):
                return ""
            return self._resolve_snippets(snippet, charge)

        return self._snippet_pattern.sub(resolve, text)

    def resolve_snippets_as_text(self, text: str) -> str:
        """Similar to resolve_snippets(), but with the content of the snippets as plain text."""
        return "".join(
            html.unescape(self.resolve_snippets(part)) if i % 2 else part
            for i, part in enumerate(self.split_snippets(text))
        )

    def protect(self, content: str) -> str:
        """Store content as snippet, so it is not processed as wikitext; returns the marker."""
        return "{{" + f"{self._snippet_name}|post|{self.store_snippet(content)}|text" + "}}"

    def _replace_snippets(self, wikitext: wikitextparser.WikiText, stage: str):
        for template_ in reversed(wikitext.templates):
            if template_.name != self._snippet_name:
                continue
            if template_.arguments[0].value != stage:
                continue

            index = int(template_.arguments[1].value)
            snippet = self._snippet[index]
            if not self._charge_snippet(len(snippet)):
                template_.string = ""
                continue

            template_.string = snippet
            self._replace_snippets(template_, stage)

    def _charge_snippet(self, size: int) -> bool:
        """
        Account for a snippet before it is inserted; returns False if it doesn't fit.

        This is tracked separately from the templates, so reaching a template
        limit doesn't remove the snippets from the rest of the page.
        """
        if self._snippet_halted:
            return False

        self._snippet_size += size
        if self._snippet_size > self.expansion_size_limit:
            self._snippet_halted = True
            self.add_limit_error(
                "snippet_size_limit",
                f"Page has more than {self.expansion_size_limit} characters in tables, tags, and preformatted blocks; "
                f"the blocks that do not fit are removed.",
            )
            return False
        return True

    def _charge_error_snippet(self, size: int) -> bool:
        """Similar to _charge_snippet(), but for errors; so errors never remove a part of the page."""
        self._error_snippet_size += size
        return self._error_snippet_size <= self.expansion_size_limit

    def charge_expansion(self, templates: int = 0, substitutions: int = 0, size: int = 0):
        """
        Account for (a part of) a template expansion, before it is done.

        Raises ExpansionLimitReached if this exceeds a limit, and on every call
        after that. Only the first time an error is added.
        """
        if self._expansion_halted:
            raise ExpansionLimitReached

        self._template_count += templates
        self._substitution_count += substitutions
        self._expansion_size += size

        if self._template_count > self.template_count_limit:
            reason = f"{self.template_count_limit} templates"
        elif self._substitution_count > self.substitution_count_limit:
            reason = f"{self.substitution_count_limit} template parameters"
        elif self._expansion_size > self.expansion_size_limit:
            reason = f"{self.expansion_size_limit} characters"
        else:
            return

        self._expansion_halted = True
        self.add_limit_error(
            "expansion_limit", f"Page expands to more than {reason}; the remaining templates are not expanded."
        )
        raise ExpansionLimitReached

    def add_limit_error(self, limit: str, error: str):
        """Add an error about reaching a limit, but only the first time; this is never left out."""
        if limit not in self._limit_errors:
            self._limit_errors.add(limit)
            self._errors.append(error)

    def add_error(self, error: str):
        """Add an error; errors can quote the page, so both their amount and their size are limited."""
        if self._error_count >= self.error_count_limit:
            self.add_limit_error(
                "error_count_limit",
                f"Page has more than {self.error_count_limit} errors; the remaining errors are not shown.",
            )
            return
        self._error_count += 1

        error = self._resolve_snippets(error, self._charge_error_snippet)
        if len(error) > self.error_size_limit:
            # What is wrong is mostly at the start, so keep more of that.
            marker = " [...] "
            tail = self.error_size_limit // 5
            head = max(self.error_size_limit - tail - len(marker), 0)
            error = error[:head] + marker + error[len(error) - tail :]
        self._errors.append(error)

    @property
    def html(self):
        return self._html

    @property
    def page(self):
        return self._page

    @property
    def templates(self):
        return self._templates

    @property
    def errors(self):
        return self._errors
