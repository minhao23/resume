"""Provenance checks and representation of supported requirements in a draft."""

from __future__ import annotations

from dataclasses import dataclass

from .data import Data, DataError, Object, exact_keys, mapping, nonblank, pointer, sequence, strings
from .line_budget import display_text, entry_text, header_field_text
from .master import Evidence, MasterResume
from .rendercv_input import TailoredDraft, entry_items, has_unconfirmed_end
from .scoring import RequirementMatch, keyword_in_text


@dataclass(frozen=True)
class Provenance:
    target: str
    parent_id: str | None
    evidence_ids: tuple[str, ...]
    requirement_ids: tuple[str, ...]


@dataclass(frozen=True)
class ResumeCoverage:
    score: float | None
    represented: tuple[str, ...]
    omitted: tuple[str, ...]
    covered_keywords: tuple[str, ...]
    unrepresented_keywords: tuple[str, ...]
    unsupported_keywords: tuple[str, ...]


@dataclass(frozen=True)
class _Target:
    text: str
    entry_path: str | None = None
    entry: Object | None = None


def _draft_targets(
    draft: TailoredDraft, master: MasterResume
) -> tuple[dict[str, _Target], set[str]]:
    targets: dict[str, _Target] = {}
    required: set[str] = set()
    source_header = (
        master.raw.get("cv" if master.source_format == "rendercv" else "profile")
        if isinstance(master.raw, dict)
        else None
    )
    for key, text in header_field_text(draft.cv).items():
        path = pointer("/cv", key)
        targets[path] = _Target(text)
        if not isinstance(source_header, dict) or source_header.get(key) != draft.cv[key]:
            required.add(path)
    for path, entry in entry_items(draft):
        fields = entry if isinstance(entry, dict) else None
        targets[path] = _Target(" ".join(entry_text(entry)), entry=fields)
        required.add(path)
        if fields is None:
            continue
        summary = fields.get("summary")
        if isinstance(summary, str) and summary.strip():
            targets[f"{path}/summary"] = _Target(summary, entry_path=path)
            required.add(f"{path}/summary")
        highlights = fields.get("highlights")
        if isinstance(highlights, list):
            for i, item in enumerate(highlights):
                target = pointer(f"{path}/highlights", i)
                assert isinstance(item, str)  # TailoredDraft parsed common content shape.
                targets[target] = _Target(item, entry_path=path)
                required.add(target)
    return targets, required


def _compare_identity(entry: Object, parent: Evidence, master: MasterResume, label: str) -> None:
    source = parent.value
    if not isinstance(source, dict):
        source = {}
    source_aliases: dict[str, str] = {}
    if master.source_format == "structured":
        section = parent.location.split("/", 2)[1]
        source_aliases = {"company": "employer", "position": "role"}
    else:
        section = ""
    identity_keys: tuple[str, ...]
    if "company" in entry or "position" in entry:
        identity_keys = ("company", "position")
        expected_section = "experiences"
    elif "institution" in entry:
        identity_keys = ("institution",)
        expected_section = "education"
    elif "name" in entry:
        identity_keys = ("name",)
        expected_section = "projects"
    elif "title" in entry and "authors" in entry:
        identity_keys = ("title", "authors")
        expected_section = "publications"
    else:
        return
    if section and section != expected_section:
        raise DataError(f"{label} entry type disagrees with its source association")
    for key in identity_keys:
        expected = source.get(source_aliases.get(key, key))
        if expected is None or entry.get(key) != expected:
            raise DataError(f"{label} {key} disagrees with the source parent")
    dates = ("date", "start_date", "end_date")
    omit_ambiguous_range = has_unconfirmed_end(source) and all(
        entry.get(key) is None for key in dates
    )
    if not omit_ambiguous_range:
        for key in dates:
            original, revised = source.get(key), entry.get(key)
            if original != revised and (
                original is None or revised is None or str(original) != str(revised)
            ):
                raise DataError(f"{label} {key} must preserve the source date")
    if entry.get("location") is not None and entry["location"] != source.get("location"):
        raise DataError(f"{label} location disagrees with the source parent")
    if expected_section == "education" and not _education_matches(entry, source):
        raise DataError(f"{label} degree/area disagrees with the source parent")


def _education_matches(entry: Object, source: Object) -> bool:
    if all(entry.get(key) is None or entry[key] == source.get(key) for key in ("degree", "area")):
        return True
    # A structured source may put both RenderCV fields into the single degree field.
    if source.get("area") is not None or not isinstance(area := entry.get("area"), str):
        return False
    degree = entry.get("degree")
    if degree is None:
        return source.get("degree") == area
    return isinstance(degree, str) and source.get("degree") in (
        f"{degree} {area}",
        f"{degree} in {area}",
    )


def _parse_provenance(value: Data, label: str) -> Provenance:
    row = mapping(value, label)
    exact_keys(row, {"target", "parent_id", "evidence_ids", "requirement_ids"}, label)
    parent = None if row["parent_id"] is None else nonblank(row["parent_id"], f"{label}.parent_id")
    evidence_ids = strings(row["evidence_ids"], f"{label}.evidence_ids", unique=True)
    if not evidence_ids:
        raise DataError(f"{label} must cite at least one evidence ID")
    return Provenance(
        nonblank(row["target"], f"{label}.target"),
        parent,
        evidence_ids,
        strings(row["requirement_ids"], f"{label}.requirement_ids", unique=True),
    )


def _validate_association(
    row: Provenance,
    target: _Target,
    evidence: dict[str, Evidence],
    master: MasterResume,
    label: str,
) -> None:
    if row.parent_id is not None:
        parent = evidence.get(row.parent_id)
        if parent is None or parent.kind != "record":
            raise DataError(f"{label}.parent_id must refer to a source record")
        if target.entry is not None:
            _compare_identity(target.entry, parent, master, label)
    elif master.source_format != "text" and target.entry is not None:
        if {"company", "position", "institution", "name", "authors"} & target.entry.keys():
            raise DataError(f"{label} associated entry needs a source record as parent_id")
    for eid in row.evidence_ids:
        if eid not in evidence:
            raise DataError(f"{label} cites an unknown evidence ID; use normalize output")
        item = evidence[eid]
        owner = item.id if item.kind == "record" else item.parent_id
        if owner != row.parent_id:
            raise DataError(f"{label} mixes evidence from a different source association")


def validate_evidence_refs(
    payload: Data,
    draft: TailoredDraft,
    master: MasterResume,
    matches: tuple[RequirementMatch, ...],
) -> ResumeCoverage:
    evidence = master.index()
    targets, required_targets = _draft_targets(draft, master)
    supported = {
        match.requirement.id: match
        for match in matches
        if match.status == "supported" and match.requirement.category != "context"
    }
    rows: dict[str, Provenance] = {}
    represented: set[str] = set()
    covered: set[str] = set()
    for i, raw in enumerate(sequence(payload, "provenance")):
        label = f"provenance[{i}]"
        row = _parse_provenance(raw, label)
        if row.target not in targets or row.target in rows:
            raise DataError(f"{label}.target is not a unique visible draft target")
        target = targets[row.target]
        _validate_association(row, target, evidence, master, label)
        rows[row.target] = row
        for rid in row.requirement_ids:
            if rid not in supported or not set(row.evidence_ids).intersection(
                supported[rid].evidence_ids
            ):
                raise DataError(
                    f"{label} must share matching evidence with a supported non-context requirement"
                )
            represented.add(rid)
            for term in supported[rid].requirement.keywords:
                if keyword_in_text(term, display_text(target.text)):
                    covered.add(term.casefold())
    if missing := required_targets - rows.keys():
        raise DataError(
            f"provenance missing for {len(missing)} visible target(s); check entries, summaries, "
            "highlights, and new or changed header fields"
        )
    for location, row in rows.items():
        entry_path = targets[location].entry_path
        if entry_path is not None and rows[entry_path].parent_id != row.parent_id:
            raise DataError("provenance child association disagrees with its entry's parent_id")
    supported_terms = _terms(tuple(supported.values()))
    unsupported_terms = _terms(
        tuple(
            match
            for match in matches
            if match.status != "supported" and match.requirement.category != "context"
        )
    )
    return ResumeCoverage(
        round(100 * len(represented) / len(supported), 2) if supported else None,
        tuple(rid for rid in supported if rid in represented),
        tuple(rid for rid in supported if rid not in represented),
        tuple(term for key, term in supported_terms.items() if key in covered),
        tuple(term for key, term in supported_terms.items() if key not in covered),
        tuple(term for key, term in unsupported_terms.items() if key not in supported_terms),
    )


def _terms(matches: tuple[RequirementMatch, ...]) -> dict[str, str]:
    terms: dict[str, str] = {}
    for match in matches:
        for term in match.requirement.keywords:
            terms.setdefault(term.casefold(), term)
    return terms
