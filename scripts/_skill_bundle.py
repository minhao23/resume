"""Manifest and filesystem checks shared by the skill distribution scripts."""

import json
import stat
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = "jobmaxx-ascend"
SHARED_FILES = (
    "SKILL.md",
    "references/evidence-policy.md",
    "references/length-budget.md",
    "references/matching.md",
    "references/outputs.md",
    "references/rendercv.md",
    "references/workflow.md",
)
OPENAI_METADATA = "agents/openai.yaml"


class BundleError(ValueError):
    """A source file or package destination does not meet the bundle contract."""


def _check_entrypoint(content: bytes) -> None:
    # The canonical YAML uses two single-line keys and a JSON-quoted string
    # (a YAML-compatible scalar). Keep the release scripts dependency-free.
    lines = content.decode("utf-8").splitlines()
    prefix = "description: "
    if (
        len(lines) < 5
        or lines[:2] != ["---", f"name: {SKILL_NAME}"]
        or not lines[2].startswith(prefix)
        or lines[3] != "---"
        or not any(line.strip() for line in lines[4:])
    ):
        raise BundleError("SKILL.md must have canonical name/description frontmatter and a body")
    try:
        description = json.loads(lines[2].removeprefix(prefix))
    except json.JSONDecodeError as exc:
        raise BundleError("SKILL.md description must be a double-quoted string") from exc
    if (
        not isinstance(description, str)
        or not description.strip()
        or len(description) > 1024
        or any(char in description for char in "<>\r\n")
    ):
        raise BundleError(
            "SKILL.md description must be 1–1024 characters without line breaks or tags"
        )


def read_skill(*, codex_metadata: bool = False) -> dict[str, bytes]:
    """Read only the allowlisted canonical files, not private or generated extras."""
    root = REPO_ROOT / "skills" / SKILL_NAME
    names = (*SHARED_FILES, OPENAI_METADATA) if codex_metadata else SHARED_FILES
    bundle: dict[str, bytes] = {}
    for name in sorted(names):
        path = root / name
        directories = (root.parent, root, path.parent)
        if any(parent.is_symlink() for parent in directories):
            raise BundleError(f"Symlinked skill source is not allowed: {name}")
        try:
            mode = path.lstat().st_mode
        except (FileNotFoundError, NotADirectoryError) as exc:
            raise BundleError(f"Required skill file is missing: {name}") from exc
        if not stat.S_ISREG(mode):
            raise BundleError(f"Required skill file is not a regular file: {name}")
        content = path.read_bytes()
        if not content.strip():
            raise BundleError(f"Required skill file is empty: {name}")
        bundle[name] = content
    try:
        _check_entrypoint(bundle["SKILL.md"])
    except UnicodeDecodeError as exc:
        raise BundleError("SKILL.md must be UTF-8") from exc
    return bundle


def child_directory(parent: Path, name: str) -> Path:
    """Create or reuse a real directory immediately below the approved parent."""
    directory = parent / name
    if directory.is_symlink():
        raise BundleError(f"Not a regular directory: {directory}")
    try:
        directory.mkdir(exist_ok=True)
    except FileExistsError as exc:
        raise BundleError(f"Not a regular directory: {directory}") from exc
    return directory
