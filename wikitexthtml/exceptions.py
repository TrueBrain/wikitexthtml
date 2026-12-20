class InvalidWikiLink(Exception):
    """Raised if a wikilink is invalid, indicating it should render as [[...]]."""


class ExpansionLimitReached(Exception):
    """Raised internally if expanding any further would exceed one of the limits; never leaves render()."""


class InvalidTemplate(Exception):
    """Raised if a template name is invalid, indicating it should render as {{...}}."""
