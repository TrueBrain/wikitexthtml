import html
import regex

from typing import Iterable

from .helper import ChainHTMLParser
from ..config import (
    ATTRIBUTE_TO_STYLE,
    CSS_FUNCTIONS,
    CSS_POSITIONS,
    CSS_PROPERTIES,
    GLOBAL_ATTRIBUTES,
    TAG_ATTRIBUTES,
    URL_SCHEMES,
    VALID_TAGS,
)

# Browsers ignore (some) control characters and whitespace in a URL.
URL_IGNORED_PATTERN = regex.compile(r"[\x00-\x20\x7f-\x9f]")
URL_SCHEME_PATTERN = regex.compile(r"([^/?#:]*):")
URL_HOST_PATTERN = regex.compile(r"(?:https?:)?//([^/?#]*)", regex.IGNORECASE)

# Escapes and comments can hide what a value really is, and blocks can contain
# other declarations.
CSS_UNSAFE_PATTERN = regex.compile(r"[\\{}]|/\*")
CSS_FUNCTION_PATTERN = regex.compile(r"([\w-]*)\s*\(")


def _is_safe_url(attribute: str, url: str) -> bool:
    scheme = URL_SCHEME_PATTERN.match(URL_IGNORED_PATTERN.sub("", url))
    return scheme is None or scheme[1].lower() in URL_SCHEMES[attribute]


def _is_allowed_image(url: str, hosts: Iterable[str]) -> bool:
    # Look at the URL like a browser does, which also reads "\" as "/". The
    # strip() is also done on the value that ends up in the HTML.
    url = URL_IGNORED_PATTERN.sub("", url.strip()).replace("\\", "/")
    if not url.startswith("//") and URL_SCHEME_PATTERN.match(url) is None:
        return True

    # Anything unusual, like "https:/host" or "user@host", never matches.
    host = URL_HOST_PATTERN.match(url)
    return host is not None and host[1].lower() in [allowed.lower() for allowed in hosts]


def _is_safe_css(declaration: str) -> bool:
    name, _, value = declaration.partition(":")
    name = name.strip().lower()
    value = value.lower()

    if name not in CSS_PROPERTIES or CSS_UNSAFE_PATTERN.search(value):
        return False
    if any(function not in CSS_FUNCTIONS for function in CSS_FUNCTION_PATTERN.findall(value)):
        return False
    if name == "position":
        return value.replace("!important", "").strip() in CSS_POSITIONS
    return True


class HTMLParser(ChainHTMLParser):
    def __init__(self, instance) -> None:
        super().__init__(instance)
        self._reported = set()

    def _add_error(self, error: str):
        # Templates tend to repeat the same mistake many times; report it once.
        if error not in self._reported:
            self._reported.add(error)
            self.instance.add_error(error)

    def _clean_style(self, tag: str, style: str) -> str:
        declarations = []
        for declaration in style.split(";"):
            if declaration.strip() and not _is_safe_css(declaration):
                self._add_error(f'Style "{declaration.strip()}" on tag "{tag}" is not allowed.')
            else:
                declarations.append(declaration)
        return ";".join(declarations)

    def construct_tag(self, tag, attrs):
        result = f"{tag}"

        attrs = dict(attrs)

        # Convert some old-skool HTML tags to modern HTML tags
        if tag in ("table", "td", "th", "br"):
            style = ""
            for key, replace_key in ATTRIBUTE_TO_STYLE.items():
                if key in attrs:
                    # XXX - Mediawiki doesn't allow height tags on tables
                    if key == "height" and tag == "table":
                        del attrs[key]
                        continue

                    if key == "nowrap":
                        value = key
                    else:
                        value = (attrs[key] or "").strip()

                    if key == "clear" and value == "all":
                        value = "both"

                    if key in ("height", "width") and value.isnumeric():
                        value = f"{value}px"

                    if value:
                        style += f"{replace_key}: {value}; "
                    del attrs[key]

            if style:
                attrs["style"] = f"{style}{(attrs.get('style') or '').strip()}"

        # Without "noopener", the linked site can redirect the tab the link was
        # in. Browsers only imply this for target="_blank".
        if tag == "a" and "target" in attrs:
            rel = [value for value in (attrs.get("rel") or "").split() if value.lower() not in ("noopener", "opener")]
            attrs["rel"] = " ".join([*rel, "noopener"])

        for key, value in attrs.items():
            if key not in GLOBAL_ATTRIBUTES and key not in TAG_ATTRIBUTES.get(tag, ()):
                self._add_error(f'Attribute "{key}" on tag "{tag}" is not allowed.')
                continue

            if value is not None:
                if key in URL_SCHEMES and not _is_safe_url(key, value):
                    self._add_error(f'URL "{value}" on tag "{tag}" is not allowed.')
                    continue
                if key == "src" and not _is_allowed_image(value, self.instance.image_hosts):
                    self._add_error(f'Image "{value}" is on a site that is not allowed.')
                    continue
                if key == "style":
                    value = self._clean_style(tag, value)

            if value is None:
                result += f" {key}"
            elif value.strip() == "":
                # Do not output empty tags
                pass
            else:
                if key == "style":
                    # Remove double spaces from any entry
                    value = regex.sub(r" \s+", r" ", value)

                value = value.strip()
                # The parser decoded all entities, so "&" has to be escaped too;
                # otherwise the browser decodes the value a second time.
                value = html.escape(value.replace("  ", " "))

                result += f' {key}="{value}"'

        return result

    def handle_starttag(self, tag, attrs):
        if tag not in VALID_TAGS:
            self._result += self._html_escape(self.get_starttag_text())
        elif tag == "br":
            # Replace <br> with <br/>
            self._result += "<" + self.construct_tag(tag, attrs) + " />"
        else:
            self._result += "<" + self.construct_tag(tag, attrs) + ">"

    def handle_startendtag(self, tag, attrs):
        if tag not in VALID_TAGS:
            self._result += self._html_escape(self.get_starttag_text())
        else:
            self._result += "<" + self.construct_tag(tag, attrs) + " />"

    def handle_endtag(self, tag):
        if tag not in VALID_TAGS:
            self._result += self._html_escape(self.get_endtag_text(tag))
        else:
            self._result += f"</{tag}>"

    def handle_data(self, data):
        self._result += data.replace("<", "&lt;").replace(">", "&gt;")
