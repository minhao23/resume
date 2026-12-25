"""Local artifact publication that never replaces a file or existing run directory."""

from __future__ import annotations

import os
from collections.abc import Mapping
from contextlib import ExitStack
from pathlib import Path

from .data import DataError

_OUTPUT_NAMES = frozenset({"tailored.yaml", "match_report.md", "analysis.json"})


def write_new_application(output_dir: Path, artifacts: Mapping[str, bytes]) -> Path:
    """Use directory descriptors to avoid following symlinks after a path lookup."""
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise DataError("safe output creation requires a POSIX platform with O_NOFOLLOW")
    if set(artifacts) - _OUTPUT_NAMES or "tailored.yaml" not in artifacts:
        raise DataError("invalid application artifact names")
    output_dir = Path.cwd() / output_dir
    if output_dir.anchor != "/" or ".." in output_dir.parts or not output_dir.name:
        raise DataError("output directory must be a fresh path without '..' components")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as cleanup:
        try:
            fd = os.open("/", flags)
            cleanup.callback(os.close, fd)
            for component in output_dir.parts[1:-1]:
                fd = os.open(component, flags, dir_fd=fd)
                cleanup.callback(os.close, fd)
        except (OSError, ValueError):
            raise DataError(
                "output parent must already exist and have no symlink components"
            ) from None
        try:
            os.mkdir(output_dir.name, mode=0o700, dir_fd=fd)
        except FileExistsError:
            raise DataError(
                f"output directory already exists; choose a new path: {output_dir}"
            ) from None
        except (OSError, ValueError):
            raise DataError(f"cannot create output directory: {output_dir}") from None
        try:
            destination = os.open(output_dir.name, flags, dir_fd=fd)
            cleanup.callback(os.close, destination)
            for name, content in artifacts.items():
                new = os.open(
                    name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=destination,
                )
                with os.fdopen(new, "wb") as stream:
                    stream.write(content)
        except (OSError, ValueError):
            raise DataError(
                f"could not finish publishing; inspect the partial new directory: {output_dir}"
            ) from None
    return output_dir
