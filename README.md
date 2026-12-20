# wikitexthtml

[![GitHub License](https://img.shields.io/github/license/TrueBrain/wikitexthtml)](https://github.com/TrueBrain/wikitexthtml/blob/main/LICENSE)
[![GitHub Tag](https://img.shields.io/github/v/tag/TrueBrain/wikitexthtml?include_prereleases&label=stable)](https://github.com/TrueBrain/wikitexthtml/releases)
[![GitHub commits since latest release](https://img.shields.io/github/commits-since/TrueBrain/wikitexthtml/latest/main)](https://github.com/TrueBrain/wikitexthtml/commits/main)

[![GitHub Workflow Status (Testing)](https://img.shields.io/github/actions/workflow/status/TrueBrain/wikitexthtml/testing.yml?branch=main&label=main)](https://github.com/TrueBrain/wikitexthtml/actions/workflows/testing.yml)
[![GitHub Workflow Status (Release)](https://img.shields.io/github/actions/workflow/status/TrueBrain/wikitexthtml/release.yml?label=release)](https://github.com/TrueBrain/wikitexthtml/actions/workflows/release.yml)

wikitexthtml is a library that renders HTML from WikiText.

## Dependencies

- Python3.10 or higher.
- `python-slugify` (via `setup.py`), for slugs in anchors
- `ply` (via `setup.py`), to implement `{{#ifexpr}}` and `{{#expr}}`
- `wikitextparser` (via `setup.py`), to make sense of wikitext

## Installation

```bash
pip install wikitexthtml
```

Or for development work:

```bash
python3 -m venv .env
.env/bin/pip install -e .
```

## Usage

Extend [Page](https://github.com/TrueBrain/wikitexthtml/blob/main/wikitexthtml/page.py) by implementing the missing functions as seen in [prototype.py](https://github.com/TrueBrain/wikitexthtml/blob/main/wikitexthtml/prototype.py).
This way you can customize where files are read from (from disk, from a database, etc) and how to sanitize titles and URLs.
In the [tests](https://github.com/TrueBrain/wikitexthtml/tree/main/tests/) folder examples of this can be found.

Now you can instantiate this new class and call `render()` on it.
The result will be available in `html`. For example:

```python
class WikiPage(Page):
    ...

print(WikiPage("Main Page").render().html)
```

### Limits

To prevent a small page from expanding to an endless amount of text, `Page` has a few limits.
They can be changed by overriding these class attributes:

| Attribute | Default | Limits |
| --- | --- | --- |
| `template_depth_limit` | 100 | How deep templates can be nested. |
| `template_count_limit` | 5000 | How many templates a page can expand. |
| `substitution_count_limit` | 50000 | How many template parameters (`{{{1}}}`) a page can fill in. |
| `expansion_size_limit` | 5242880 | How many characters can be processed while expanding templates. Text passed through several templates counts each time. Tables, tags, and preformatted blocks have their own budget of the same size. |
| `nesting_depth_limit` | 50 | How deep templates, parameters, and links can be nested in each other in the text. Brackets that are not closed can count too. |
| `list_depth_limit` | 100 | How deep lists can be nested. |
| `error_count_limit` | 1000 | How many entries a render can add to `errors`. Entries about reaching one of the other limits, except `template_depth_limit`, are always added. |
| `error_size_limit` | 500 | How many characters an entry in `errors` can have. Of longer entries, the middle is replaced by `[...]`. |

When a limit is reached, `render()` doesn't raise an exception.
Instead, an entry is added to `errors`, and the remaining templates are shown as `{{name}}`.
Tables, tags, and preformatted blocks that do not fit are removed.
What is nested too deep is shown as text.
Errors that do not fit are left out.

These limits do not guarantee a maximum render time; for untrusted pages, also run `render()` with a timeout.

### Images from other sites

Images from other sites are removed and reported in `errors`, as those sites would see the IP address of every reader.
To allow images from specific sites, override `image_hosts`:

```python
class WikiPage(Page):
    image_hosts = ("cdn.example.org",)
```

A host has to match exactly, including the port if the URL has one; subdomains are not included.
This also applies to what `file_get_img()` returns, so if your own images are on another host, add it here.

## Security

Only known-safe tags, attributes, URL schemes and CSS properties end up in `html`; anything else is removed and reported in `errors`, up to `error_count_limit`.
Tags are also balanced, so a page can't close the element you put `html` in, or continue in what comes after it.
When the wikitext comes from people you don't trust, also do the following in your application:

- Validate the names your methods receive, like those of templates and files. They come from the wikitext, so `{{../../etc/passwd}}` calls `template_exists("../../etc/passwd")`. See [prototype.py](https://github.com/TrueBrain/wikitexthtml/blob/main/wikitexthtml/prototype.py) for how to refuse a name.
- Escape entries of `errors` before showing them in HTML. They are plain text, and can contain parts of the wikitext.
- Send a `Content-Security-Policy` header that doesn't allow inline scripts, for example `default-src 'self'; style-src 'self' 'unsafe-inline'`.
- Set `contain: paint` on the element you put `html` in. Wikitext can use `position: absolute`, and this prevents it from covering the rest of your site.
- Don't put that element inside an `<li>`, `<dd>`, `<dt>`, or a tag for formatting like `<b>` or `<a>`. Wikitext can make browsers close those too early, for example with an `<li>` that has no list around it.
