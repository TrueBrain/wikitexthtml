import wikitextparser

from .wikilinks import (
    internal,
    file,
)
from ..prototype import WikiTextHtml

WIKILINK_NAMESPACES = {
    "file": file.replace,
}


def _is_file(wikilink: wikitextparser.WikiLink) -> bool:
    return wikilink.title.partition(":")[0].strip().lower() in ("file", "image")


def _replace_with_text(wikilink: wikitextparser.WikiLink):
    # Encode the markup, so nothing sees this as a wikilink later on.
    text = "" if wikilink.text is None else f"&#124;{wikilink.text}"
    wikilink.string = f"&#91;&#91;{wikilink.target}{text}&#93;&#93;"


def replace(instance: WikiTextHtml, wikitext: wikitextparser.WikiText):
    wikilinks = wikitext.wikilinks

    # Only files can have another wikilink inside them (in their caption). For
    # everything else only the inner wikilink is valid, and the outer is text.
    #
    # The wikilinks are sorted by where they start. So if there is any wikilink
    # inside another, the first of those directly follows it.
    has_nested = [following.span[0] < wikilink.span[1] for wikilink, following in zip(wikilinks, wikilinks[1:])]
    has_nested.append(False)

    for wikilink, nested in reversed(list(zip(wikilinks, has_nested))):
        if nested and not _is_file(wikilink):
            _replace_with_text(wikilink)
            continue

        title = wikilink.title.lower()

        if "{{{" in title:
            # This means there was a parameter that could not be resolved;
            # this makes it an invalid wikilink, so leave it as it is.
            pass
        else:
            # If there is a :, it means there is a namespace indicator. Check
            # if we have a handler for it.
            namespace, _, _ = title.rpartition(":")
            if namespace:
                if namespace not in WIKILINK_NAMESPACES:
                    instance.add_error(
                        f'Namespace "{namespace}" is an unknown namespace (wikilink "{wikilink.string}").'
                    )
                    continue

                if WIKILINK_NAMESPACES[namespace](instance, wikilink):
                    continue
            elif ":" in title:
                # The wikilink starts with a :; this has the same meaning as
                # no :, so strip it and the rest will do its thing correctly.
                wikilink.title = wikilink.title[1:]

            internal.replace(instance, wikilink)


def register_namespace(name, handler):
    WIKILINK_NAMESPACES[name] = handler
