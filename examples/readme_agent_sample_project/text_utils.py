"""Text formatting helpers for the sample app."""


def title_case_words(value: str) -> str:
    """Convert a phrase to title case."""

    return " ".join(word.capitalize() for word in value.split())
