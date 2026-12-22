"""Cleaning of user text before it is stored."""

import re
import unicodedata

_KEPT_IN_NOTES = "\n\t"
# Letters by category, but MySQL sorts them like nothing at all: vowel marks and
# stretching characters that only mean something next to another letter. Alone they
# would fail the CHECK constraint. An integration test compares every character.
_WEIGHTLESS = re.compile(
    r"[\u0640\u07fa\u0824\u0828\u180a\u1cd3\u1cf2\u1cf3\ufc5e-\ufc63\ufcf2-\ufcf4\ufe70-\ufe7f\uff9e\uff9f]"
)


class InvalidText(ValueError):
    """The text contains characters that cannot be shown or stored."""


def _check(text: str, allowed: str = "") -> None:
    """Refuse control characters and unpaired surrogates."""
    if any(unicodedata.category(char) in ("Cc", "Cs") and char not in allowed for char in text):
        raise InvalidText


def clean_line(value: str) -> str | None:
    """Trim and collapse whitespace. Text without any visible character counts as blank."""
    text = " ".join(value.split())
    _check(text)
    # Marks, separators and format characters alone would look empty and sort like "".
    visible = any(unicodedata.category(char)[0] in "LNPS" for char in _WEIGHTLESS.sub("", text))
    return text if visible else None


def clean_notes(value: str) -> str | None:
    """Keep line breaks and spacing inside the text; line ends become LF."""
    text = re.sub(r"\r\n?", "\n", value).strip()
    _check(text, _KEPT_IN_NOTES)
    return text or None
