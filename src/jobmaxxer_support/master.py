"""Normalize master evidence without rewriting, reclassifying, or dropping source values."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from .data import (
    Data,
    DataError,
    Object,
    mapping,
    nonblank,
    parse_yaml,
    pointer,
    read_bytes,
    sequence,
    utf8,
)
from .rendercv_input import entry_items, has_unconfirmed_end, parse_cv

type SourceFormat = Literal["structured", "rendercv", "text"]
type EvidenceKind = Literal["record", "field", "accomplishment", "line"]


@dataclass(frozen=True)
class Evidence:
    id: str
    kind: EvidenceKind
    parent_id: str | None
    location: str
    value: Data
    derived: bool


@dataclass(frozen=True)
class Accomplishment(Evidence):
    """Source accomplishment with original text and associated metadata in value."""

    @property
    def text(self) -> str:
        value = (
            self.value
            if isinstance(self.value, str)
            else mapping(self.value, "accomplishment")["text"]
        )
        return nonblank(value, "accomplishment text")


@dataclass(frozen=True)
class MasterResume:
    source: str
    source_format: SourceFormat
    sha256: str
    raw: Data
    evidence: tuple[Evidence, ...]
    warnings: tuple[str, ...]

    def index(self) -> dict[str, Evidence]:
        return {item.id: item for item in self.evidence}

    def source_metadata(self) -> Object:
        return {
            "source": self.source,
            "source_format": self.source_format,
            "sha256": self.sha256,
            "warnings": list(self.warnings),
        }


class _EvidenceBuilder:
    def __init__(self, source: str) -> None:
        self.source = source
        self.items: dict[str, Evidence] = {}

    def add(
        self,
        location: str,
        value: Data,
        *,
        kind: EvidenceKind = "field",
        parent: str | None = None,
        explicit_id: str | None = None,
    ) -> str:
        ref = explicit_id
        if ref is None:
            canonical = json.dumps(
                [self.source, location, value], sort_keys=True, ensure_ascii=False
            )
            ref = "derived_" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
        if ref in self.items:
            raise DataError(f"duplicate evidence ID at {location}; IDs must be unique")
        cls = Accomplishment if kind == "accomplishment" else Evidence
        self.items[ref] = cls(ref, kind, parent, location, value, explicit_id is None)
        return ref

    def fields(
        self,
        location: str,
        value: Object,
        *,
        parent: str | None = None,
        skip: frozenset[str] = frozenset(),
    ) -> None:
        for key, val in value.items():
            if key not in skip and val is not None:
                self.add(pointer(location, key), val, parent=parent)


def _structured(raw: Object, builder: _EvidenceBuilder) -> None:
    profile = mapping(raw.get("profile"), "profile")
    nonblank(profile.get("name"), "profile.name")
    builder.fields("/profile", profile)
    if "skills" in raw:
        builder.fields("/skills", mapping(raw["skills"], "skills"))
    builder.fields(
        "", raw, skip=frozenset({"profile", "skills", "education", "experiences", "projects"})
    )
    for key, required in (
        ("education", ("institution",)),
        ("experiences", ("employer", "role")),
        ("projects", ("name",)),
    ):
        for index, item in enumerate(sequence(raw.get(key, []), key)):
            path = pointer(pointer("", key), index)
            entry = mapping(item, path)
            for identity_field in required:
                nonblank(entry.get(identity_field), f"{path}/{identity_field}")
            parent = builder.add(
                path, entry, kind="record", explicit_id=nonblank(entry.get("id"), f"{path}/id")
            )
            builder.fields(path, entry, parent=parent, skip=frozenset({"id", "accomplishments"}))
            for index, item in enumerate(
                sequence(entry.get("accomplishments", []), f"{path}/accomplishments")
            ):
                location = pointer(f"{path}/accomplishments", index)
                accomplishment = mapping(item, location)
                nonblank(accomplishment.get("text"), f"{location}/text")
                builder.add(
                    location,
                    accomplishment,
                    kind="accomplishment",
                    parent=parent,
                    explicit_id=nonblank(accomplishment.get("id"), f"{location}/id"),
                )


def _legacy(raw: Object, builder: _EvidenceBuilder) -> None:
    draft = parse_cv(raw)
    builder.fields("/cv", draft.cv, skip=frozenset({"sections"}))
    for path, item in entry_items(draft):
        parent = builder.add(path, item, kind="record")
        if isinstance(item, dict):
            builder.fields(path, item, parent=parent, skip=frozenset({"highlights"}))
            highlights = item.get("highlights")
            if isinstance(highlights, list):
                for index, highlight in enumerate(highlights):
                    builder.add(
                        pointer(f"{path}/highlights", index),
                        highlight,
                        kind="accomplishment",
                        parent=parent,
                    )


def normalize_master(text: str, source: str, *, text_format: bool = False) -> MasterResume:
    builder = _EvidenceBuilder(source)
    warnings: tuple[str, ...] = ()
    if text_format:
        raw: Data = text
        source_format: SourceFormat = "text"
        for number, line in enumerate(text.splitlines(), start=1):
            if line.strip():
                builder.add(f"L{number}", line, kind="line")
        if not builder.items:
            raise DataError("text master contains no nonblank source lines")
        warnings = (
            "Text master lines are quotations only; confirm missing dates, affiliations and scope.",
        )
    else:
        raw = mapping(parse_yaml(text, "master"), "master")
        if "cv" in raw and "profile" in raw:
            raise DataError("master must use either structured profile or RenderCV cv, not both")
        if "cv" in raw:
            source_format = "rendercv"
            _legacy(raw, builder)
            warnings = (
                "RenderCV master references are derived and may change when moved or edited.",
            )
        else:
            source_format = "structured"
            _structured(raw, builder)
    if any(
        item.kind == "record" and isinstance(item.value, dict) and has_unconfirmed_end(item.value)
        for item in builder.items.values()
    ):
        warnings += (
            "A source record has a start date without an explicit end; confirm before presenting it as ongoing.",
        )
    return MasterResume(
        source,
        source_format,
        hashlib.sha256(text.encode("utf-8")).hexdigest(),
        raw,
        tuple(builder.items.values()),
        warnings,
    )


def load_master(path: Path) -> MasterResume:
    suffix = path.suffix.casefold()
    if suffix not in {".yaml", ".yml", ".md", ".txt"}:
        raise DataError("master must be .yaml, .yml, .md or .txt")
    return normalize_master(
        utf8(read_bytes(path, "master"), "master"), str(path), text_format=suffix in {".md", ".txt"}
    )


def export_master(master: MasterResume) -> Object:
    return {
        **master.source_metadata(),
        "raw": master.raw,
        "evidence": [asdict(item) for item in master.evidence],
    }
