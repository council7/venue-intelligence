"""HTML escaping for user- and agent-derived content in unsafe_allow_html blocks."""

from html import escape


def h(value: object) -> str:
    """Escape a value for safe embedding in HTML markup."""
    return escape(str(value), quote=True)
