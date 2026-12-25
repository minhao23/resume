import os
import shutil
import subprocess
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Never

import pytest


def _unavailable(message: str) -> Never:
    message += "; install requirements-rendercv.txt"
    if os.environ.get("JOBMAXXER_REQUIRE_RENDERCV") == "1":
        pytest.fail(message)
    pytest.skip(message)


@pytest.fixture(scope="session")
def render_pdf():
    executable = shutil.which("rendercv")
    if executable is None:
        _unavailable("RenderCV CLI not on PATH")
    executable = str(Path(executable).resolve())
    version = subprocess.check_output([executable, "--version"], encoding="utf-8", timeout=15)
    assert version.strip() == "RenderCV v2.8"

    def render(source: Path, pdf: Path, typst: Path, *options: str | Path):
        return subprocess.run(
            [
                executable,
                "render",
                source,
                "--pdf-path",
                pdf,
                "--typst-path",
                typst,
                "--dont-generate-markdown",
                "--dont-generate-html",
                "--dont-generate-png",
                *options,
            ],
            cwd=source.parent,
            env={**os.environ, "COLUMNS": "120", "NO_COLOR": "1"},
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )

    return render


@pytest.fixture(scope="session")
def pdf_reader():
    if find_spec("pypdf") is None:
        _unavailable("PDF inspection needs pypdf")
    return import_module("pypdf").PdfReader
