"""Replay the public example across the support and native rendering boundaries."""

import json
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = Path("examples")
MASTER = EXAMPLES / "master.example.yaml"
LEGACY = EXAMPLES / "rendercv_master.example.yaml"
EXPECTED = EXAMPLES / "expected"
CONFIG = Path("config/jobmaxx.example.yaml")
PROFILES = REPO / "tests" / "fixtures" / "rendercv"
ARTIFACTS = {"tailored.yaml", "analysis.json", "match_report.md"}


def _support(command: str, *args: str | Path) -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "-m", "jobmaxxer_support", command, "--config", CONFIG, *args],
        cwd=REPO,
        capture_output=True,
        encoding="utf-8",
        timeout=15,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout)


def _sources(directory: Path) -> tuple[str | Path, ...]:
    return (
        "--master",
        MASTER,
        "--assessment",
        EXAMPLES / "assessment.json",
        "--tailored",
        directory / "tailored.yaml",
        "--report",
        directory / "match_report.md",
    )


def _prepare(tmp_path: Path) -> Path:
    output = tmp_path.resolve() / "example application"
    result = _support("prepare", *_sources(EXPECTED), "--output-dir", output)
    assert result["output_dir"] == str(output)
    return output


def _claims(normalized: dict[str, Any]) -> set[tuple[str, str]]:
    records = {row["id"]: row["value"] for row in normalized["evidence"] if row["kind"] == "record"}
    claims = set()
    for row in normalized["evidence"]:
        if row["kind"] != "accomplishment":
            continue
        parent = records[row["parent_id"]]
        owner = next(
            parent[key] for key in ("employer", "company", "name", "institution") if key in parent
        )
        statement = row["value"]
        claims.add((owner, statement["text"] if isinstance(statement, dict) else statement))
    return claims


def test_example_master_formats_preserve_claims_and_associations() -> None:
    original = (REPO / LEGACY).read_bytes()
    structured = _support("normalize", "--master", MASTER)
    legacy = _support("normalize", "--master", LEGACY)
    assert legacy["source_format"] == "rendercv"
    assert any("derived" in warning for warning in legacy["warnings"])
    assert all(row["derived"] for row in legacy["evidence"])
    claims = _claims(structured)
    assert claims and _claims(legacy) == claims
    assert (REPO / LEGACY).read_bytes() == original


def test_example_replays_without_rendercv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    assert shutil.which("rendercv") is None
    original = (REPO / MASTER).read_bytes()
    application = _prepare(tmp_path)
    assert {path.name for path in application.iterdir()} == ARTIFACTS
    for name in ARTIFACTS:
        assert (application / name).read_bytes() == (REPO / EXPECTED / name).read_bytes()
    assert (REPO / MASTER).read_bytes() == original
    assert all(
        stat.S_IMODE(path.stat().st_mode) & 0o077 == 0
        for path in (application, *application.iterdir())
    )

    analysis = _support(
        "validate", *_sources(application), "--analysis", application / "analysis.json"
    )
    job = analysis["job"]
    assert job["reference"] == str(EXAMPLES / "job.example.txt")
    posting = " ".join((REPO / job["reference"]).read_text().split())
    assert all(requirement["text"] in posting for requirement in analysis["requirements"])
    fit = _support("score", "--master", MASTER, "--assessment", EXAMPLES / "assessment.json")
    assert fit == analysis["candidate_match"]
    assert fit["tier"] == "partial" and fit["score"] == pytest.approx(63.89)
    assert fit["critical_gaps"] == ["r_kubernetes", "r_authorization"]
    assert fit["unknown_requirements"] == ["r_authorization"]
    estimate = _support("estimate", "--tailored", application / "tailored.yaml")
    assert estimate == analysis["line_estimate"]
    assert (estimate["estimated_lines"], estimate["status"]) == (35, "below_target")
    assert analysis["resume_coverage"]["score"] == 80
    assert analysis["resume_coverage"]["omitted"] == ["r_redis"]
    assert analysis["validation"]["rendercv"] == "not_run"


def test_example_renders_searchable_pdf(tmp_path: Path, render_pdf, pdf_reader) -> None:
    application = _prepare(tmp_path)
    pdf = application / "resume.pdf"
    typst = tmp_path / "resume.typ"
    result = render_pdf(
        application / "tailored.yaml",
        pdf,
        typst,
        "--design",
        PROFILES / "design.yaml",
        "--settings",
        PROFILES / "settings.yaml",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert pdf.is_file(), result.stdout + result.stderr
    assert typst.is_file()
    assert {item.name for item in application.iterdir()} == ARTIFACTS | {"resume.pdf"}
    for name in ARTIFACTS:
        assert (application / name).read_bytes() == (REPO / EXPECTED / name).read_bytes()

    reader = pdf_reader(pdf, strict=True)
    assert len(reader.pages) == 1  # Observed, not inferred from the line estimate.
    page = reader.pages[0]
    assert float(page.mediabox.width) == pytest.approx(595.2756)  # A4 from --design.
    text = " ".join(page.extract_text().split())
    for phrase in (
        "Last updated in July 2030",  # current_date from --settings.
        "Marble Finch Labs, Backend Engineer",
        "Lantern Quay Cooperative, Software Engineering Intern",
        "250 ms to 180 ms in a staging load test",
        "Queue Replay Lab",
        "in Docker for repeatable failure scenarios",
    ):
        assert phrase in text
    for phrase in (
        "Kubernetes",
        "work authorization",
        "production on-call",
        "Redis",
        "Catalog Cache Lab",
    ):
        assert phrase.casefold() not in text.casefold()
