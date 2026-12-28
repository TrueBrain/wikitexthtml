import html
import re
import urllib.parse
import wikitextparser

from typing import (
    Any,
    Dict,
)

from ..number import parse_number
from ...exceptions import InvalidWikiLink
from ...prototype import WikiTextHtml

TAG_PATTERN = re.compile(r"</?[a-z][^<>]*>", re.IGNORECASE)


def replace(instance: WikiTextHtml, wikilink: wikitextparser.WikiLink):
    has_snippet = instance.has_snippet(wikilink.string)

    def attribute(value: str) -> str:
        # HTML has no meaning in an attribute. And with images nested in the
        # title of images, the text would double in size for every level.
        value = TAG_PATTERN.sub("", value)
        value = TAG_PATTERN.sub("", instance.resolve_snippets(value))
        value = html.escape(html.unescape(value))
        return instance.protect(value) if has_snippet else value

    is_image = False

    if wikilink.title.lower().startswith("file:"):
        filename = wikilink.title[5:]
        is_image = True
    else:
        raise NotImplementedError(f"Unknown wikilink file {wikilink.title}")

    url = instance.resolve_snippets_as_text(filename).strip()

    try:
        if not instance.file_exists(url):
            instance.add_error(f'Upload "{wikilink.title}" does not exist (wikilink "{wikilink.string}").')
            file_not_found = True
        else:
            file_not_found = False
    except InvalidWikiLink as e:
        # Errors always end with a dot, hence the [:-1].
        instance.add_error(f'{e.args[0][:-1]} (wikilink "{wikilink.string}").')
        return True

    title = ""
    options = {
        "height": None,
        "horizontal": None,
        "alt": None,
        "link": instance.file_get_link(url),
        "url": url,
        "title": None,
        "vertical": "middle",
        "width": None,
    }  # type: Dict[str, Any]
    thumb = False
    magnify = False
    frameless = False
    border = False

    if wikilink.text:
        # If there is any text, they are parameters divided by |
        raw_options = instance.split_options(wikilink.text)

        for raw_option in raw_options:
            option = raw_option.lower().strip()

            if option in ("left", "center", "right", "none"):
                # Only accept the first time a user sets the horizontal setting
                if options["horizontal"] is None:
                    options["horizontal"] = option
                else:
                    instance.add_error(
                        f'Image "{wikilink.title}" sets both "{option}" and "{options["horizontal"]}"; '
                        f'please set either one (wikilink "{wikilink.string}").'
                    )
            elif option in ("baseline", "sub", "super", "top", "text-top", "middle", "bottom", "text-bottom"):
                options["vertical"] = option
            elif option == "frameless":
                frameless = True
            elif option in ("thumb", "frame"):
                # Only accept the first time a user sets the frame
                if thumb is False:
                    thumb = True
                    if option == "thumb":
                        magnify = True
                else:
                    previous_option = "frame"
                    if magnify:
                        previous_option = "thumb"
                    instance.add_error(
                        f'Image "{wikilink.title}" sets both "{option}" as "{previous_option}"; '
                        f'please set either one (wikilink "{wikilink.string}").'
                    )
            elif option == "border":
                border = True
            elif option.endswith("px"):
                option = option[:-2]
                if "x" in option:
                    width, _, height = option.partition("x")
                    if width:
                        if parse_number(width) is None:
                            instance.add_error(
                                f'Image "{wikilink.title}" sets width attribute but this is not a number: {width}.'
                            )
                        else:
                            options["width"] = parse_number(width)
                    if parse_number(height) is None:
                        instance.add_error(
                            f'Image "{wikilink.title}" sets height attribute but this is not a number: {height}.'
                        )
                    else:
                        options["height"] = parse_number(height)
                else:
                    width = option
                    if parse_number(width) is None:
                        instance.add_error(
                            f'Image "{wikilink.title}" sets width attribute but this is not a number: {width}.'
                        )
                    else:
                        options["width"] = parse_number(width)
            elif option.startswith("link="):
                # Page names, URLs, and texts are case-sensitive, so use the raw option.
                link = raw_option.strip()[5:]
                options["link"] = instance.resolve_snippets_as_text(link)
                options["title"] = link

                if options["link"].startswith(":"):
                    options["link"] = options["link"][1:]

                if options["link"] and not options["link"].lower().startswith(("http://", "https://")):
                    # A URL that starts with "//" points to another site.
                    options["link"] = f"/{options['link'].lstrip('/')}"
            elif option.startswith("alt="):
                options["alt"] = raw_option.strip()[4:]
            elif title == "":
                # Anything we don't understand has to be the title .. we hope
                title = raw_option.strip()
            else:
                instance.add_error(
                    f'Image "{wikilink.title}" has option "{title}" and "{option}"; '
                    f'either one of them is not a valid option (wikilink "{wikilink.string}").'
                )

                # We cannot tell which of the two was meant to the the title.
                # We pick the last option we saw as a title, and throw an
                # error to the person editing.
                title = raw_option.strip()

    extra_a = ""
    extra_img = ""

    if not title:
        if options["title"]:
            title = options["title"]
        elif not thumb:
            title = options["link"]
        else:
            title = ""

    if not frameless:
        extra_a += ' class="image"'

    if frameless:
        extra_a += f' title="{attribute(title)}"'
    elif is_image and not thumb:
        extra_a += f' title="{attribute(title)}"'
        if not options["alt"]:
            options["alt"] = title

    if options["width"]:
        extra_img += f' width="{options["width"]}"'
    if options["height"]:
        extra_img += f' height="{options["height"]}"'

    if thumb:
        extra_img += ' class="thumbimage"'
    elif border:
        extra_img += ' class="thumbborder"'

    # Thumbs are by default floating right
    if thumb and options["horizontal"] is None:
        options["horizontal"] = "right"

    if options["alt"]:
        extra_img += f' alt="{attribute(options["alt"])}"'

    if file_not_found:
        href = urllib.parse.quote(instance.file_get_link(url))
        content = f'<a href="{href}" class="new">{wikilink.title}</a>'
    else:
        if is_image:
            if thumb:
                # TODO -- What is the default value for this?
                thumb_width = options["width"]
            else:
                thumb_width = None

            img = instance.file_get_img(url, thumb=thumb_width)
            img = urllib.parse.quote(img)
            content = f'<img src="{img}"{extra_img} />'
        else:
            content = title

        if options["link"].lower().startswith(("http://", "https://")):
            if has_snippet:
                # This is processed as wikitext, so encode what has a meaning there.
                options["link"] = urllib.parse.quote(options["link"], safe="%/:=&?~#+!$,;@()*")
            content = f'[{options["link"]} {content}]'
        elif options["link"]:
            href = urllib.parse.quote(options["link"])
            content = f'<a href="{href}"{extra_a}>{content}</a>'
        # TODO -- If thumb, load a thumb-url, not the full image

    if thumb:
        if title:
            content += '  <div class="thumbcaption">'
            if magnify and not file_not_found:
                href = urllib.parse.quote(options["link"])
                content_magnify = f'<a href="{href}" class="internal" title="Enlarge">🔍</a>'
                content += f'<div class="magnify">{content_magnify}</div>'
            content += f"{title}</div>\n"

        style = ""
        if options["width"]:
            style = f'width: {options["width"] + 2}px;'

        if style:
            style = f' style="{style}"'

        content = f'<div class="thumbinner"{style}>{content}</div>'
        if options["horizontal"] == "center":
            content = f'<div class="thumb tnone">{content}</div>'
            content = f'<div class="{options["horizontal"]}">{content}</div>'
        else:
            content = f'<div class="thumb t{options["horizontal"]}">{content}</div>'
    else:
        if options["horizontal"]:
            if options["horizontal"] == "center":
                content = f'<div class="floatnone">{content}</div>'
                content = f'<div class="{options["horizontal"]}">{content}</div>'
            else:
                content = f'<div class="float{options["horizontal"]}">{content}</div>'

    wikilink.string = content
    return True
