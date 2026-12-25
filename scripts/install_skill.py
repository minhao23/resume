"""Install the canonical Jobmaxxer skill into a local agent's discovery directory."""

import argparse
import shutil
from pathlib import Path

from _skill_bundle import SKILL_NAME, BundleError, child_directory, read_skill

HOST_DIRECTORIES = {"codex": ".agents", "claude-code": ".claude"}


def install_skill(host: str, root: Path) -> Path:
    files = read_skill(codex_metadata=host == "codex")
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise BundleError(f"Install root must be an existing directory: {root}")
    host_dir = child_directory(root, HOST_DIRECTORIES[host])
    destination = child_directory(host_dir, "skills") / SKILL_NAME
    try:
        destination.mkdir()
    except FileExistsError as exc:
        raise BundleError(
            f"Skill destination already exists; refusing to replace {destination}"
        ) from exc

    try:
        # Publish the entrypoint last so discovery cannot load an incomplete skill.
        for name in sorted(files, key=lambda name: (name == "SKILL.md", name)):
            path = destination / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(files[name])
    except OSError:
        shutil.rmtree(destination)
        raise
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=tuple(HOST_DIRECTORIES))
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument(
        "--project", type=Path, metavar="ROOT", help="existing target project directory"
    )
    scope.add_argument("--user", action="store_true", help="install under your home directory")
    args = parser.parse_args()
    try:
        result = install_skill(args.host, Path.home() if args.user else args.project.expanduser())
    except (BundleError, OSError) as exc:
        parser.exit(1, f"Install failed: {exc}\n")
    print(result)


if __name__ == "__main__":
    main()
