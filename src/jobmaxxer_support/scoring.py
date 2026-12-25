"""Weighted fit from the full-master requirement table, never the tailored YAML."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .config import MatchConfig
from .data import DataError, Object, exact_keys, mapping, nonblank, sequence, strings
from .master import MasterResume

type Category = Literal["mandatory", "preferred", "responsibility", "context"]
type Status = Literal["supported", "partial", "not_evidenced", "unknown"]
type Tier = Literal["strong", "partial", "weak", "unscorable"]


@dataclass(frozen=True)
class JobRequirement:
    id: str
    text: str
    category: Category
    critical: bool
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class RequirementMatch:
    requirement: JobRequirement
    status: Status
    evidence_ids: tuple[str, ...]
    rationale: str


@dataclass(frozen=True)
class MatchScore:
    score: float | None
    tier: Tier
    weights: dict[str, float]
    critical_gaps: tuple[str, ...]
    unknown_requirements: tuple[str, ...]


def _category(value: object, label: str) -> Category:
    match value:
        case "mandatory" | "preferred" | "responsibility" | "context":
            return value
        case _:
            raise DataError(
                f"{label}.category must be mandatory, preferred, responsibility or context"
            )


def _status(value: object, label: str) -> Status:
    match value:
        case "supported" | "partial" | "not_evidenced" | "unknown":
            return value
        case _:
            raise DataError(f"{label}.status must be supported, partial, not_evidenced or unknown")


def _dedupe_key(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).rstrip(".;:!?")


def parse_matches(assessment: Object, master: MasterResume) -> tuple[RequirementMatch, ...]:
    if type(assessment.get("version")) is not int or assessment["version"] != 1:
        raise DataError("assessment.version must be 1")
    seen_ids: set[str] = set()
    seen_text: set[str] = set()
    evidence = master.index()
    matches = []
    for index, item in enumerate(sequence(assessment.get("requirements"), "requirements")):
        label = f"requirements[{index}]"
        row = mapping(item, label)
        exact_keys(
            row,
            {
                "id",
                "text",
                "category",
                "critical",
                "keywords",
                "status",
                "evidence_ids",
                "rationale",
            },
            label,
        )
        rid = nonblank(row["id"], f"{label}.id")
        text = nonblank(row["text"], f"{label}.text")
        key = _dedupe_key(text)
        if not key or rid in seen_ids or key in seen_text:
            raise DataError(f"{label} has an empty or duplicate requirement identity/text")
        seen_ids.add(rid)
        seen_text.add(key)
        category = _category(row["category"], label)
        critical = row["critical"]
        if not isinstance(critical, bool) or (critical and category != "mandatory"):
            raise DataError(
                f"{label}.critical must be boolean; only mandatory requirements may be critical"
            )
        status = _status(row["status"], label)
        links = strings(row["evidence_ids"], f"{label}.evidence_ids", unique=True)
        if set(links) - evidence.keys():
            raise DataError(f"{label} links to unknown evidence IDs; use normalize output")
        if status in ("supported", "partial") and not links:
            raise DataError(f"{label} needs evidence IDs for a supported or partial match")
        if status == "not_evidenced" and links:
            raise DataError(f"{label} is not_evidenced and must not claim evidence IDs")
        matches.append(
            RequirementMatch(
                JobRequirement(
                    rid,
                    text,
                    category,
                    critical,
                    strings(row["keywords"], f"{label}.keywords", unique=True),
                ),
                status,
                links,
                nonblank(row["rationale"], f"{label}.rationale"),
            )
        )
    return tuple(matches)


def score_candidate(matches: Sequence[RequirementMatch], config: MatchConfig) -> MatchScore:
    weights: dict[str, float] = {}
    numerator = denominator = Fraction(0)
    for match in matches:
        req = match.requirement
        weight = 0 if req.category == "context" else getattr(config.weights, req.category)
        weights[req.id] = weight
        fraction = Fraction(str(weight))
        denominator += fraction
        if match.status == "supported":
            numerator += fraction
        elif match.status == "partial":
            numerator += fraction * Fraction(str(config.partial_credit))
    score = 100 * numerator / denominator if denominator else None
    tier: Tier
    if score is None:
        tier = "unscorable"
    elif score >= Fraction(str(config.strong_threshold)):
        tier = "strong"
    elif score >= Fraction(str(config.partial_threshold)):
        tier = "partial"
    else:
        tier = "weak"
    return MatchScore(
        round(float(score), 2) if score is not None else None,
        tier,
        weights,
        tuple(
            row.requirement.id
            for row in matches
            if row.requirement.critical and row.status != "supported"
        ),
        tuple(row.requirement.id for row in matches if row.status == "unknown"),
    )


def keyword_in_text(keyword: str, text: str) -> bool:
    """Conservative terminology inventory, not semantic evidence or a score input."""
    key = " ".join(unicodedata.normalize("NFKC", keyword).casefold().split())
    haystack = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
    return bool(re.search(rf"(?<!\w){re.escape(key)}(?!\w)", haystack))
