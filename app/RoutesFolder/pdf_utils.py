from __future__ import annotations

import re
import unicodedata
from typing import Any

from fpdf import FPDF


_TRANSLATION_TABLE = str.maketrans(
    {
        "\u2014": "-",  # em dash
        "\u2013": "-",  # en dash
        "\u2212": "-",  # minus sign
        "\u2018": "'",  # left single quote
        "\u2019": "'",  # right single quote
        "\u201c": '"',  # left double quote
        "\u201d": '"',  # right double quote
        "\u2026": "...",  # ellipsis
        "\u00a0": " ",  # nbsp
        "\u200b": "",  # zero-width space
        "\u2022": "*",  # bullet
        "\u20ac": "EUR",  # euro sign
    }
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def sanitize_pdf_text(value: Any) -> str:
    """Make text safe for FPDF core fonts (latin-1-ish).

    FPDF will error on many Unicode punctuation characters (e.g., em dash "—").
    This normalizes common characters and guarantees the string can be encoded.
    """

    if value is None:
        return ""

    text = str(value)

    # Normalize and replace common problematic punctuation.
    text = unicodedata.normalize("NFKC", text).translate(_TRANSLATION_TABLE)

    # Drop control chars except \n and \t.
    text = _CONTROL_CHARS_RE.sub("", text)

    # Ensure it can be encoded for core fonts. Any remaining unsupported chars
    # get replaced with '?', preventing export crashes.
    try:
        text.encode("latin-1")
        return text
    except UnicodeEncodeError:
        return text.encode("latin-1", "replace").decode("latin-1")


class SafeFPDF(FPDF):
    """FPDF wrapper that sanitizes all text writes."""

    def _clean(self, s: Any) -> str:
        return sanitize_pdf_text(s)

    def cell(self, *args, **kwargs):
        if "txt" in kwargs:
            kwargs["txt"] = self._clean(kwargs["txt"])
        elif len(args) >= 3:
            args = list(args)
            args[2] = self._clean(args[2])
        return super().cell(*args, **kwargs)

    def multi_cell(self, *args, **kwargs):
        if "txt" in kwargs:
            kwargs["txt"] = self._clean(kwargs["txt"])
        elif len(args) >= 3:
            args = list(args)
            args[2] = self._clean(args[2])
        return super().multi_cell(*args, **kwargs)

    def text(self, *args, **kwargs):
        # text(x, y, txt)
        if "txt" in kwargs:
            kwargs["txt"] = self._clean(kwargs["txt"])
        elif len(args) >= 3:
            args = list(args)
            args[2] = self._clean(args[2])
        return super().text(*args, **kwargs)

    def write(self, *args, **kwargs):
        # write(h, txt, link='')
        if "txt" in kwargs:
            kwargs["txt"] = self._clean(kwargs["txt"])
        elif len(args) >= 2:
            args = list(args)
            args[1] = self._clean(args[1])
        return super().write(*args, **kwargs)
