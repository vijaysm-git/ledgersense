"""Decode and sanitize Tally XML response bytes."""

from __future__ import annotations

import codecs


def decode_tally_response(body: bytes) -> str:
    """Decode BOM/byte-pattern-detected UTF-16, otherwise UTF-8, and drop XML-illegal controls."""
    if body.startswith(codecs.BOM_UTF8):
        text = body.decode("utf-8-sig")
    elif body.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = body.decode("utf-16")
    elif body.startswith(b"<\x00") or body.startswith(b"\x00<"):
        text = body.decode("utf-16-le" if body.startswith(b"<\x00") else "utf-16-be")
    else:
        text = body.decode("utf-8")
    return "".join(
        character
        for character in text
        if character in "\t\n\r"
        or "\x20" <= character <= "\ud7ff"
        or "\ue000" <= character <= "\ufffd"
        or "\U00010000" <= character <= "\U0010ffff"
    )
