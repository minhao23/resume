"""Estimate content rows without rendering or promising pagination."""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass
from typing import Literal

from .config import LineBudgetConfig
from .data import Data, Object
from .rendercv_input import TailoredDraft

_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_CODE = re.compile(r"`([^`]+)`")
_MARKUP = re.compile(r"(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1")


@dataclass(frozen=True)
class LineEstimate:
    estimated_lines: int
    target_min: int
    soft_max: int
    status: Literal["below_target", "within_target", "above_target"]
    header_lines: int
    heading_lines: int
    entry_lines: int
    highlight_lines: int
    spacing_lines: int


def display_text(text: str) -> str:
    return _MARKUP.sub(r"\2", _CODE.sub(r"\1", _LINK.sub(r"\1", text)))


def _chunks(value: Data) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [value]
    if type(value) is int:
        return [str(value)]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str) and item.strip()]
    return []


def _join(fields: Object, *keys: str, separator: str = " | ") -> str:
    return separator.join(text for key in keys for text in _chunks(fields.get(key)))


def entry_text(entry: Data) -> list[str]:
    """The entry target itself, excluding separate summary/highlight targets."""
    if isinstance(entry, str):
        return [entry]
    if not isinstance(entry, dict):
        return []
    for field in ("bullet", "number", "reversed_number"):
        if field in entry:
            return _chunks(entry[field])
    if "label" in entry or "details" in entry:
        return [_join(entry, "label", "details", separator=": ")]
    date_fields = (
        ("date", "location")
        if _chunks(entry.get("date"))
        else ("start_date", "end_date", "location")
    )
    rows = [
        _join(entry, "company", "position", "institution", "degree", "area", "name", "title"),
        _join(entry, "authors", separator=", "),
        _join(entry, "journal"),
        _join(entry, *date_fields),
    ]
    if any(rows):
        return rows
    return [
        text
        for key, val in entry.items()
        if key not in {"summary", "highlights", "url"}
        for text in _chunks(val)
    ]


def header_field_text(cv: Object) -> dict[str, str]:
    """Visible text by header field, excluding photos and connection link destinations."""
    fields = {
        key: _join(cv, key) for key in ("name", "headline", "location", "email", "phone", "website")
    }
    for key, display_key in (
        ("social_networks", "username"),
        ("custom_connections", "placeholder"),
    ):
        items = cv.get(key)
        if isinstance(items, list):
            fields[key] = " | ".join(
                text
                for item in items
                if isinstance(item, dict) and (text := _join(item, display_key))
            )
    return {key: text for key, text in fields.items() if display_text(text).strip()}


def _header_text(cv: Object) -> list[str]:
    fields = header_field_text(cv)
    name = fields.pop("name", "")
    headline = fields.pop("headline", "")
    return [name, headline, " | ".join(fields.values())]


def _wrap(text: str, width: int) -> int:
    return sum(
        len(textwrap.wrap(line, width, break_on_hyphens=False))
        for line in display_text(text).splitlines()
        if line.strip()
    )


def estimate_visible_lines(draft: TailoredDraft, config: LineBudgetConfig) -> LineEstimate:
    width = config.wrap_columns
    header = sum(_wrap(text, width) for text in _header_text(draft.cv))
    headings = body = highlights = spacing = 0
    has_prior_block = header > 0
    for section, entries in draft.sections.items():
        if not entries:
            continue
        headings += _wrap(section, width)
        spacing += config.section_gap if has_prior_block else 0
        spacing += (len(entries) - 1) * config.entry_gap
        has_prior_block = True
        for entry in entries:
            text_width = width
            if isinstance(entry, dict) and {"bullet", "number", "reversed_number"} & entry.keys():
                text_width -= config.bullet_indent
            body += sum(_wrap(text, text_width) for text in entry_text(entry))
            if isinstance(entry, dict):
                body += sum(_wrap(text, width) for text in _chunks(entry.get("summary")))
                highlights += sum(
                    _wrap(text, width - config.bullet_indent)
                    for text in _chunks(entry.get("highlights"))
                )
    estimate = header + headings + body + highlights + spacing
    status: Literal["below_target", "within_target", "above_target"] = "within_target"
    if estimate < config.min:
        status = "below_target"
    elif estimate > config.max:
        status = "above_target"
    return LineEstimate(
        estimate, config.min, config.max, status, header, headings, body, highlights, spacing
    )
