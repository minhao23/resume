"""Exercise local release artifacts without a host account or RenderCV."""

import os
import re
import shutil
import sys
from pathlib import Path
from subprocess import CompletedProcess, run
from zipfile import ZIP_STORED, ZipFile

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SKILL = "jobmaxx-ascend"
MANIFEST = {
    "SKILL.md",
    "references/evidence-policy.md",
    "references/length-budget.md",
    "references/matching.md",
    "references/outputs.md",
    "references/rendercv.md",
    "references/workflow.md",
}
METADATA = "agents/openai.yaml"
SOURCE = REPO / "skills" / SKILL


@pytest.fixture
def cli(tmp_path: Path):
    def invoke(
        script: str, *args: str | Path, root: Path = REPO, home: Path | None = None
    ) -> CompletedProcess[str]:
        home = home or tmp_path / "unused home"
        return run(
            [sys.executable, root / "scripts" / script, *args],
            cwd=tmp_path,
            env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)},
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    return invoke


@pytest.fixture
def isolated_checkout(tmp_path: Path) -> Path:
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    for name in ("_skill_bundle.py", "build_skill.py", "install_skill.py"):
        shutil.copyfile(REPO / "scripts" / name, root / "scripts" / name)
    for name in MANIFEST | {METADATA}:
        target = root / "skills" / SKILL / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE / name, target)
    return root


def test_zip_is_deterministic_and_uses_allowlist(cli, isolated_checkout: Path) -> None:
    source = isolated_checkout / "skills" / SKILL
    (source / "references" / "unrelated.txt").write_bytes(b"Not part of the skill")
    archive_path = isolated_checkout / "dist" / "skill.zip"
    result = cli("build_skill.py", root=isolated_checkout)
    assert result.returncode == 0, result.stderr

    os.utime(source / "SKILL.md", (1_500_000_000, 1_500_000_000))
    second_path = archive_path.with_name("second.zip")
    result = cli("build_skill.py", "--output", second_path, root=isolated_checkout)
    assert result.returncode == 0, result.stderr
    assert archive_path.read_bytes() == second_path.read_bytes()

    with ZipFile(archive_path) as archive:
        assert archive.namelist() == sorted(f"{SKILL}/{path}" for path in MANIFEST)
        for relative in MANIFEST:
            entry = archive.getinfo(f"{SKILL}/{relative}")
            assert entry.date_time == (1980, 1, 1, 0, 0, 0)
            assert entry.external_attr >> 16 == 0o100644
            assert entry.compress_type == ZIP_STORED
            assert archive.read(entry) == (SOURCE / relative).read_bytes()

        entrypoint = archive.read(f"{SKILL}/SKILL.md").decode("utf-8")
        start, header, body = entrypoint.split("---\n", 2)
        assert not start
        data = yaml.safe_load(header)
        assert set(data) == {"name", "description"} and data["name"] == SKILL
        assert 1 <= len(data["description"]) <= 1024
        assert set(re.findall(r"\]\((references/[^)]+)\)", body)) == MANIFEST - {"SKILL.md"}


@pytest.mark.parametrize(
    ("host", "host_dir", "scope"),
    [("codex", ".agents", "project"), ("claude-code", ".claude", "user")],
    ids=["codex-project", "claude-code-user"],
)
def test_install_canonical_skill(cli, tmp_path: Path, host: str, host_dir: str, scope: str) -> None:
    root = tmp_path / "approved root"
    skills = root / host_dir / "skills"
    skills.mkdir(parents=True)
    neighbor = skills / "unrelated.txt"
    neighbor.write_bytes(b"Leave in place")
    if scope == "project":
        result = cli("install_skill.py", host, "--project", root)
    else:
        result = cli("install_skill.py", host, "--user", home=root)
    assert result.returncode == 0, result.stderr
    destination = skills / SKILL
    assert Path(result.stdout.strip()) == destination.resolve()
    required = MANIFEST | ({METADATA} if host == "codex" else set())
    assert {
        p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()
    } == required
    for relative in required:
        installed = destination / relative
        assert not installed.is_symlink()
        assert installed.read_bytes() == (SOURCE / relative).read_bytes()
    assert neighbor.read_bytes() == b"Leave in place"

    if host == "codex":
        interface = yaml.safe_load((destination / METADATA).read_text())["interface"]
        assert interface["display_name"] == "Jobmaxxer"
        assert 25 <= len(interface["short_description"]) <= 64
        assert f"${SKILL}" in interface["default_prompt"]


def test_zip_rejects_a_symlink_to_private_source(cli, isolated_checkout: Path) -> None:
    ref = isolated_checkout / "skills" / SKILL / "references" / "rendercv.md"
    private = isolated_checkout / "private.txt"
    private.write_bytes(b"Do not package this unrelated file")
    ref.unlink()
    ref.symlink_to(private)
    result = cli("build_skill.py", root=isolated_checkout)
    assert result.returncode == 1
    assert "Required skill file is not a regular file: references/rendercv.md" in result.stderr
    assert not (isolated_checkout / "dist").exists()


def test_zip_never_replaces_a_different_archive(cli, tmp_path: Path) -> None:
    destination = tmp_path / "skill.zip"
    destination.write_bytes(b"Existing artifact")
    result = cli("build_skill.py", "--output", destination)
    assert result.returncode == 1
    assert "Refusing to replace" in result.stderr
    assert destination.read_bytes() == b"Existing artifact"


def test_install_preserves_an_existing_skill(cli, tmp_path: Path) -> None:
    existing = tmp_path / ".claude" / "skills" / SKILL / "SKILL.md"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"User's existing skill")
    result = cli("install_skill.py", "claude-code", "--project", tmp_path)
    assert result.returncode == 1
    assert "refusing to replace" in result.stderr
    assert existing.read_bytes() == b"User's existing skill"
    assert not (existing.parent / "references").exists()


def test_install_refuses_symlinked_discovery_path(cli, tmp_path: Path) -> None:
    outside = tmp_path / "not-the-project"
    outside.mkdir()
    (tmp_path / ".agents").symlink_to(outside, target_is_directory=True)
    result = cli("install_skill.py", "codex", "--project", tmp_path)
    assert result.returncode == 1
    assert "Not a regular directory" in result.stderr
    assert list(outside.iterdir()) == []


def test_install_requires_metadata_for_codex(cli, isolated_checkout: Path, tmp_path: Path) -> None:
    (isolated_checkout / "skills" / SKILL / METADATA).unlink()
    result = cli("install_skill.py", "codex", "--project", tmp_path, root=isolated_checkout)
    assert result.returncode == 1
    assert f"Required skill file is missing: {METADATA}" in result.stderr
    assert not (tmp_path / ".agents").exists()
