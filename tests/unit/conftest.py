import json

import pytest

MASTER = """\
profile:
  name: Example Candidate
  email: candidate@example.com
experiences:
  - id: exp_001
    employer: Example Works
    role: Developer
    start_date: 2025-01-08
    end_date: 2025-07
    accomplishments:
      - id: acc_001
        text: Implemented a REST API in Python.
        technologies: [Python]
        metric: null
projects:
  - id: proj_001
    name: Example Project
    accomplishments:
      - id: acc_002
        text: Added tests with pytest.
skills:
  tooling: [Docker]
"""

TAILORED = """\
cv:
  name: Example Candidate
  sections:
    Experience / Platform~:
      - company: Example Works
        position: Developer
        start_date: 2025-01-08
        end_date: 2025-07
        highlights:
          - Implemented a REST API in Python.
"""
ROLE = "/cv/sections/Experience ~1 Platform~0/0"

REPORT = """\
## Candidate Match
Partial (60); evidence supports Python API work and testing.

## Critical gaps
Work authorization not verified.

## Resume Coverage
50% of supported requirements.

## Evidence and omissions
API work uses acc_001; testing (acc_002) omitted for space.

## Length and validation
Approximate lines only. Actual pagination has not been checked.

## Uncertainties
Work authorization is unknown.
"""


def requirement(rid, text, category, status, evidence=(), keywords=(), *, critical=False):
    return {
        "id": rid,
        "text": text,
        "category": category,
        "critical": critical,
        "keywords": list(keywords),
        "status": status,
        "evidence_ids": list(evidence),
        "rationale": "Synthetic test rationale.",
    }


def provenance(target, parent, evidence, *requirements):
    return {
        "target": target,
        "parent_id": parent,
        "evidence_ids": [evidence],
        "requirement_ids": list(requirements),
    }


@pytest.fixture
def assessment():
    return {
        "version": 1,
        "job": {
            "kind": "pasted",
            "status": "supplied",
            "reference": None,
            "title": "Backend Developer",
            "employer": None,
            "retrieved_at": None,
        },
        "requirements": [
            requirement(
                "api", "Build Python APIs", "mandatory", "supported", ["acc_001"], ["Python", "API"]
            ),
            requirement(
                "auth",
                "Local work authorization",
                "mandatory",
                "unknown",
                keywords=["authorization"],
                critical=True,
            ),
            requirement("cloud", "Cloud deployment", "preferred", "partial", ["acc_001"], ["AWS"]),
            requirement(
                "tests", "Build automated tests", "preferred", "supported", ["acc_002"], ["pytest"]
            ),
            requirement("context", "Work in software", "context", "supported", ["exp_001"]),
        ],
        "provenance": [
            provenance(ROLE, "exp_001", "exp_001"),
            provenance(f"{ROLE}/highlights/0", "exp_001", "acc_001", "api"),
        ],
        "omissions": [{"requirement_id": "tests", "reason": "API work is more relevant."}],
        "warnings": [],
        "uncertainties": ["Current work authorization is not documented."],
        "semantic_audit": "completed",
    }


@pytest.fixture
def prepare_args(tmp_path, assessment, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["prepare"]
    for key, filename, content in (
        ("master", "master.yaml", MASTER),
        ("assessment", "assessment.json", json.dumps(assessment)),
        ("tailored", "tailored.yaml", TAILORED),
        ("report", "match_report.md", REPORT),
    ):
        path = tmp_path / filename
        path.write_text(content)
        args.extend((f"--{key}", str(path)))
    return args
