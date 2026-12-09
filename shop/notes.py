"""C-1 Note validation (BR-1 to BR-5, BR-9). A pure function: no I/O, no logging.

Order of checks (A-8): trim, then length, then control characters. The trimmed
note is returned unchanged: no escaping, no Unicode normalisation and no other
character blacklist (BR-5, BR-9).
"""

from __future__ import annotations

import unicodedata

from shop.errors import NoteValidationError

MAX_NOTE_LENGTH = 250
MSG_TOO_LONG = "The delivery note can be at most 250 characters (you entered {length})."
MSG_CONTROL_CHARACTERS = (
    "The delivery note must be a single line of text without line breaks, tabs "
    "or other control characters."
)


def normalise_note(raw: str | None) -> str | None:
    """Return the note to store (``str``, or ``None`` for no note) or raise NoteValidationError."""
    if raw is None:
        return None
    trimmed = raw.strip()  # BR-2: Unicode whitespace at both ends
    if not trimmed:
        return None  # BR-1
    if len(trimmed) > MAX_NOTE_LENGTH:  # BR-3: len() counts code points
        raise NoteValidationError("BR-3", MSG_TOO_LONG.format(length=len(trimmed)))
    if any(unicodedata.category(ch) == "Cc" for ch in trimmed):  # BR-4
        raise NoteValidationError("BR-4", MSG_CONTROL_CHARACTERS)
    return trimmed
