from typing import Optional


class WikiTextHtml:
    """
    The methods an application has to implement.

    Every name these methods receive can come straight from the wikitext, like
    "../../etc/passwd". So validate them before using them, for example, to
    read from disk.

    For invalid names, template_exists() can raise InvalidTemplate, and
    file_exists() and clean_title() InvalidWikiLink. Other methods are then not
    called for that template, file, or link. These exceptions need a message
    that ends with a dot, as it is used in "errors". page_exists() should return
    False for invalid names.
    """

    page = None  # type: Optional[str]

    def page_load(self, page: str) -> str:
        """Load the page indicated by "page" and return its body."""
        raise NotImplementedError

    def page_exists(self, page: str) -> bool:
        """Return True if and only if the page exists."""
        raise NotImplementedError

    def template_load(self, template: str) -> str:
        """Load the template indicated by "template" and return its body. Only called if the template exists."""
        raise NotImplementedError

    def template_missing(self, template: str) -> Optional[str]:
        """
        Return the wikitext to show for a template that does not exist, like a link to create it.

        Return None to show the template as {{...}}. Implementing this is optional.
        """
        return None

    def template_exists(self, template: str) -> bool:
        """Return True if and only if the template exists."""
        raise NotImplementedError

    def file_exists(self, file: str) -> bool:
        """Return True if and only if the file (upload) exists."""
        raise NotImplementedError

    def clean_url(self, url: str) -> str:
        """Clean "url" (which is a wikilink) to become a valid URL to call."""
        raise NotImplementedError

    def clean_title(self, title: str) -> str:
        """Clean "title" (which is a full pagename) to become more human readable."""
        raise NotImplementedError

    def file_get_link(self, url: str) -> str:
        """Get the link to a file (for the "a href" of the File). Also called if the file does not exist."""
        raise NotImplementedError

    def file_get_img(self, url: str, thumb: Optional[int] = None) -> str:
        """
        Get the "img src" to a file. Only called if the file exists.

        If thumb is set, a thumb should be generated of that size.
        """
        raise NotImplementedError
