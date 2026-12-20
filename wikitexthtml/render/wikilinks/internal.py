import html
import urllib.parse
import wikitextparser

from ...exceptions import InvalidWikiLink
from ...prototype import WikiTextHtml


def replace(instance: WikiTextHtml, wikilink: wikitextparser.WikiLink):
    has_snippet = instance.has_snippet(wikilink.target)

    url = instance.resolve_snippets_as_text(wikilink.title).strip()

    text = ""
    # Always run clean_title() on the URL, as it detects URLs that are invalid
    # because of invalid namespaces, etc.
    if url:
        try:
            text = instance.clean_title(url)
        except InvalidWikiLink as e:
            # Errors always end with a dot, hence the [:-1].
            instance.add_error(f'{e.args[0][:-1]} (wikilink "{wikilink.string}").')
            return
        text = html.escape(text)
        if has_snippet:
            text = instance.protect(text)

    if wikilink.text:
        text = wikilink.text.strip()
    elif wikilink.fragment:
        text += f"#{wikilink.fragment}"

    title = html.escape(html.unescape(instance.resolve_snippets(wikilink.target)))
    if has_snippet:
        title = instance.protect(title)

    if url == instance._page and not wikilink.fragment:
        wikilink.string = f'<strong class="selflink">{text}</strong>'
        return

    link_extra = ""

    if url and not instance.page_exists(url):
        instance.add_error(f'Linked page "{wikilink.title}" does not exist (wikilink "{wikilink.string}").')
        link_extra = ' class="new"'

    hash = ""
    if wikilink.fragment:
        hash = html.escape(html.unescape(instance.resolve_snippets(wikilink.fragment)))
        if instance.has_snippet(wikilink.fragment):
            hash = instance.protect(hash)
        hash = f"#{hash}"

    url = instance.clean_url(url)

    if url:
        # A URL that starts with "//" points to another site.
        url = f"/{urllib.parse.quote(url.lstrip('/'))}"

    wikilink.string = f'<a href="{url}{hash}"{link_extra} title="{title}">{text}</a>'
