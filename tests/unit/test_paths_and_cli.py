import json
import os

import pytest

from jobmaxxer_support.cli import main
from jobmaxxer_support.data import DataError
from jobmaxxer_support.paths import write_new_application

ARTIFACTS = {"tailored.yaml": b"synthetic candidate output"}


def test_cli_reports_invalid_data_without_leaking_or_writing(tmp_path, prepare_args, capsys):
    destination = tmp_path / "will not exist"
    (tmp_path / "assessment.json").write_text('{"secret content": [')
    assert main([*prepare_args, "--output-dir", str(destination)]) == 1
    result = capsys.readouterr()
    assert not result.out
    assert "invalid JSON" in result.err
    assert "secret content" not in result.err
    assert not destination.exists()


def test_prepare_emit_toggles_and_configured_destination(tmp_path, prepare_args, capsys):
    destination = tmp_path.resolve() / "new"
    assert (
        main(
            [
                *prepare_args,
                "--set",
                "ascend.emit_analysis_json=false",
                "--set",
                "ascend.emit_match_report=false",
                "--set",
                f'topdf.output_dir="{destination}"',
            ]
        )
        == 0
    )
    assert set(json.loads(capsys.readouterr().out)["files"]) == {"tailored.yaml"}
    assert {path.name for path in destination.iterdir()} == {"tailored.yaml"}


def test_output_refuses_existing_destination_even_if_symlink_is_dangling(tmp_path):
    destination = tmp_path.resolve() / "new"
    target = tmp_path / "missing"
    destination.symlink_to(target)
    with pytest.raises(DataError, match="already exists"):
        write_new_application(destination, ARTIFACTS)
    assert destination.is_symlink() and not target.exists()


def test_output_refuses_symlinked_parent(tmp_path):
    target = tmp_path.resolve() / "private"
    target.mkdir()
    alias = tmp_path.resolve() / "alias"
    alias.symlink_to(target, target_is_directory=True)
    with pytest.raises(DataError, match="output parent"):
        write_new_application(alias / "new", ARTIFACTS)
    assert not (target / "new").exists()


def test_output_rejects_path_traversal(tmp_path):
    root = tmp_path.resolve()
    with pytest.raises(DataError, match=r"without '\.\.'"):
        write_new_application(root / "scratch" / ".." / "new", ARTIFACTS)
    with pytest.raises(DataError, match="invalid application artifact names"):
        write_new_application(root / "new", {"../master.yaml": b"bad"})
    assert not (root / "new").exists()


def test_exclusive_write_cannot_truncate_master_through_late_hardlink(tmp_path, monkeypatch):
    destination = tmp_path.resolve() / "new"
    master = tmp_path / "master.yaml"
    original = b"Private master fixture"
    master.write_bytes(original)
    real_open = os.open

    def race(path, flags, mode=0o777, *, dir_fd=None):
        if path == "tailored.yaml" and flags & os.O_CREAT:
            (destination / path).hardlink_to(master)
        return real_open(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(os, "open", race)
    with pytest.raises(DataError, match="partial new directory"):
        write_new_application(destination, ARTIFACTS)
    assert master.read_bytes() == original
    assert (destination / "tailored.yaml").samefile(master)
