"""Probe native failures that must not be mistaken for a fresh PDF."""

import shutil
from pathlib import Path

import pytest

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "rendercv" / "tailored.yaml"


@pytest.fixture
def tailored(tmp_path: Path) -> Path:
    return Path(shutil.copyfile(FIXTURE, tmp_path / "tailored.yaml"))


def test_native_schema_error_preserves_input_and_generates_no_pdf(
    render_pdf, tailored: Path
) -> None:
    bad_date = tailored.read_text().replace("'2024-01'", "'2024-99'")
    tailored.write_text(bad_date)
    pdf, typst = tailored.with_suffix(".pdf"), tailored.with_suffix(".typ")
    result = render_pdf(tailored, pdf, typst)
    assert result.returncode != 0
    assert "cv.sections.experience.0.start_date" in result.stdout + result.stderr
    assert not pdf.exists() and not typst.exists()
    assert tailored.read_text() == bad_date


def test_failed_render_leaves_a_stale_pdf_untouched(render_pdf, tailored: Path) -> None:
    pdf = tailored.with_suffix(".pdf")
    # Seed an existing artifact; the successful native render is covered by the example.
    stale = b"%PDF-1.7\nPrevious output\n"
    pdf.write_bytes(stale)
    blocked_typst = tailored.with_suffix(".typ")
    blocked_typst.mkdir()
    failed = render_pdf(tailored, pdf, blocked_typst)
    assert failed.returncode != 0
    assert "OS Error" in failed.stdout + failed.stderr
    assert pdf.read_bytes() == stale  # Existence alone is not evidence of success.


def test_zero_exit_can_leave_no_pdf(render_pdf, tailored: Path) -> None:
    pdf, typst = tailored.with_suffix(".pdf"), tailored.with_suffix(".typ")
    result = render_pdf(tailored, pdf, typst, "--dont-generate-typst")
    assert result.returncode == 0, result.stdout + result.stderr
    assert not pdf.exists() and not typst.exists()
