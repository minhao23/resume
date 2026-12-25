"""Compile and validate the versioned analysis and report contract."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from .config import JobmaxxConfig
from .data import (
    Data,
    DataError,
    Object,
    exact_keys,
    mapping,
    nonblank,
    read_bytes,
    sequence,
    strings,
)
from .evidence import validate_evidence_refs
from .line_budget import estimate_visible_lines
from .master import MasterResume
from .rendercv_input import TailoredDraft
from .scoring import parse_matches, score_candidate

_ASSESSMENT_FIELDS = {
    "version",
    "job",
    "requirements",
    "provenance",
    "omissions",
    "warnings",
    "uncertainties",
    "semantic_audit",
}
_REPORT_HEADINGS = (
    "Candidate Match",
    "Critical gaps",
    "Resume Coverage",
    "Evidence and omissions",
    "Length and validation",
    "Uncertainties",
)
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)\s*$")


@dataclass(frozen=True)
class ValidationResult:
    evidence: Literal["passed"]
    structure: Literal["passed"]
    report_sections: Literal["passed"]
    semantic_audit: Literal["completed", "limited"]
    rendercv: Literal["not_run"] = "not_run"


def _validate_job(raw: Data) -> None:
    job = mapping(raw, "job")
    exact_keys(job, {"kind", "status", "reference", "title", "employer", "retrieved_at"}, "job")
    kind, status = job["kind"], job["status"]
    if kind == "url":
        if status not in ("retrieved", "fallback"):
            raise DataError("URL job status must be retrieved or fallback, with actual job text")
        ref = nonblank(job["reference"], "job.reference")
        try:
            url = urlsplit(ref)
            valid = url.scheme in ("https", "http") and bool(url.hostname) and url.username is None
        except ValueError:
            valid = False
        if not valid:
            raise DataError("job.reference for a URL must be HTTP(S) without credentials")
    elif kind in ("pasted", "file"):
        if status != "supplied":
            raise DataError("pasted and file job status must be supplied")
        if kind == "file" or job["reference"] is not None:
            nonblank(job["reference"], "job.reference")
    else:
        raise DataError("job.kind must be file, pasted or url")
    for field in ("title", "employer"):
        if job[field] is not None:
            nonblank(job[field], f"job.{field}")
    if job["retrieved_at"] is not None:
        timestamp = nonblank(job["retrieved_at"], "job.retrieved_at")
        try:
            parsed = datetime.fromisoformat(timestamp)
            if parsed.tzinfo is None:
                raise ValueError
        except ValueError:
            raise DataError("job.retrieved_at must be ISO 8601 with a timezone") from None


def _validate_omissions(raw: Data, expected: tuple[str, ...]) -> None:
    omitted: set[str] = set()
    for i, item in enumerate(sequence(raw, "omissions")):
        label = f"omissions[{i}]"
        row = mapping(item, label)
        exact_keys(row, {"requirement_id", "reason"}, label)
        rid = nonblank(row["requirement_id"], f"{label}.requirement_id")
        nonblank(row["reason"], f"{label}.reason")
        if rid in omitted:
            raise DataError(f"{label} repeats an omitted requirement")
        omitted.add(rid)
    if omitted != set(expected):
        raise DataError(
            "omissions must explain exactly the supported non-context requirements not represented"
        )


def _validate_report(report: str) -> None:
    body: dict[str, bool] = {}
    section: str | None = None
    fence: str | None = None
    for line in report.splitlines():
        text = line.lstrip()
        if text.startswith(("```", "~~~")):
            marker = text[:3]
            if fence is None:
                fence = marker
            elif marker == fence:
                fence = None
            continue
        if fence is not None:
            continue
        heading = _HEADING.fullmatch(line)
        if heading:
            section = heading[2] if heading[1] == "##" else None
        elif section in _REPORT_HEADINGS and text:
            assert section is not None
            body[section] = True
    if missing := [heading for heading in _REPORT_HEADINGS if not body.get(heading)]:
        raise DataError(f"report requires nonempty level-two sections: {', '.join(missing)}")


def _rendercv_files(config: JobmaxxConfig) -> Object:
    files: Object = {}
    for key, path in asdict(config.topdf.rendercv).items():
        if path is not None:
            files[key] = {
                "path": path,
                "sha256": hashlib.sha256(read_bytes(Path(path), f"RenderCV {key}")).hexdigest(),
            }
    return files


def compile_analysis(
    assessment: Object,
    master: MasterResume,
    draft: TailoredDraft,
    report: str,
    config: JobmaxxConfig,
) -> Object:
    exact_keys(assessment, _ASSESSMENT_FIELDS, "assessment")
    _validate_job(assessment["job"])
    matches = parse_matches(assessment, master)
    fit = score_candidate(matches, config.ascend.match)
    coverage = validate_evidence_refs(assessment["provenance"], draft, master, matches)
    _validate_omissions(assessment["omissions"], coverage.omitted)
    strings(assessment["warnings"], "warnings")
    uncertainties = strings(assessment["uncertainties"], "uncertainties")
    audit: Literal["completed", "limited"]
    match assessment["semantic_audit"]:
        case "completed":
            audit = "completed"
        case "limited":
            audit = "limited"
        case _:
            raise DataError("semantic_audit must be completed or limited")
    if audit == "limited" and not uncertainties:
        raise DataError("a limited semantic audit needs an explanation in uncertainties")
    _validate_report(report)
    estimate = estimate_visible_lines(draft, config.ascend.target_lines)
    checked = ValidationResult("passed", "passed", "passed", audit)
    return {
        **assessment,
        "master": master.source_metadata(),
        "candidate_match": asdict(fit),
        "resume_coverage": asdict(coverage),
        "line_estimate": asdict(estimate),
        "validation": asdict(checked),
        "rendercv_files": _rendercv_files(config),
        "artifact_hashes": {
            "tailored_data_sha256": hashlib.sha256(
                json.dumps(draft.raw, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
            "match_report_sha256": hashlib.sha256(report.encode("utf-8")).hexdigest(),
        },
    }


def validate_analysis(persisted: Object, expected: Object) -> None:
    if json.dumps(persisted, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise DataError(
            "saved analysis does not equal the recomputed analysis; verify inputs and configuration"
        )
