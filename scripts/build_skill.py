"""Build the self-contained, instruction-only ChatGPT skill ZIP."""

import argparse
import io
import stat
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from _skill_bundle import REPO_ROOT, SKILL_NAME, BundleError, child_directory, read_skill


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with ZipFile(buffer, mode="w") as archive:
        for relative_path, content in sorted(files.items()):
            entry = ZipInfo(f"{SKILL_NAME}/{relative_path}", date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3  # Unix file mode, independent of the build platform.
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content, compress_type=ZIP_STORED)
    return buffer.getvalue()


def _write_archive(destination: Path, payload: bytes) -> None:
    try:
        stream = destination.open("xb")
    except FileExistsError as exc:
        existing = destination.lstat()
        if (
            stat.S_ISREG(existing.st_mode)
            and existing.st_size == len(payload)
            and destination.read_bytes() == payload
        ):
            return
        raise BundleError(
            f"Refusing to replace {destination}; move it aside or choose --output"
        ) from exc

    try:
        with stream:
            stream.write(payload)
    except OSError:
        destination.unlink(missing_ok=True)
        raise


def build_skill(output: Path | None = None) -> Path:
    payload = _zip_bytes(read_skill())
    if output is None:
        destination = child_directory(REPO_ROOT, "dist") / "skill.zip"
    else:
        if output.suffix.lower() != ".zip":
            raise BundleError("--output must be a .zip file")
        destination = output.parent.resolve(strict=True) / output.name
    _write_archive(destination, payload)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="ZIP path with an existing parent (default: dist/skill.zip)"
    )
    args = parser.parse_args()
    try:
        result = build_skill(args.output)
    except (BundleError, OSError) as exc:
        parser.exit(1, f"Build failed: {exc}\n")
    print(result)


if __name__ == "__main__":
    main()
