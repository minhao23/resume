import os
from pathlib import Path

import pytest

from jobmaxxer_support.config import load_config
from jobmaxxer_support.data import DataError, parse_json, parse_yaml, read_bytes, utf8


def test_example_config_matches_implicit_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    defaults = load_config()
    assert defaults.topdf.output_dir == str(tmp_path.resolve() / "output")
    assert defaults.topdf.generate_pdf
    with pytest.raises(DataError, match="cannot read config"):
        load_config(Path("absent.yaml"))

    example = Path(__file__).resolve().parents[2] / "config" / "jobmaxx.example.yaml"
    Path("jobmaxx.yaml").write_bytes(example.read_bytes())
    assert load_config() == defaults


def test_precedence_preserves_options_and_path_origin(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path.resolve() / "config"
    folder.mkdir()
    native = folder / "custom design.yml"
    native.write_text("design: {}")
    config = folder / "jobmaxx.yaml"
    source = """\
ascend:
  target_lines: {max: 88}
  match:
    weights: {mandatory: 6}
topdf:
  output_dir: ./application
  rendercv:
    design_file: custom design.yml
"""
    config.write_text(source)
    assert load_config(config).topdf.output_dir == str(folder / "application")
    config_link = tmp_path / "user-config.yaml"
    config_link.symlink_to(config)
    merged = load_config(
        config_link, ["ascend.target_lines.max=75", 'topdf.output_dir="overridden"']
    )
    assert (merged.ascend.target_lines.min, merged.ascend.target_lines.max) == (55, 75)
    assert (merged.ascend.match.weights.mandatory, merged.ascend.match.weights.preferred) == (6, 2)
    assert merged.topdf.rendercv.design_file == str(native)
    assert merged.topdf.output_dir == str(tmp_path.resolve() / "overridden")
    assert config.read_text() == source


@pytest.mark.parametrize(
    ("override", "error"),
    [
        ("version=2", "unsupported config version"),
        ("ascend.target_lines.min=71", "cannot exceed max"),
        ("ascend.match.partial_credit=1.1", "must be finite"),
        ("ascend.max_bullets_per_project=true", "must be an integer"),
        ("ascend.not_real=1", "must name a config leaf"),
        ('topdf.rendercv.settings_file="absent.yaml"', "is not a regular file"),
    ],
)
def test_invalid_overrides(tmp_path, monkeypatch, override, error):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(DataError, match=error):
        load_config(overrides=[override])


def test_malformed_config_redacts_parser_excerpt(tmp_path):
    config = tmp_path / "options.yaml"
    config.write_text("ascend: [private-value!")
    with pytest.raises(DataError, match="invalid YAML") as exc:
        load_config(config)
    assert "private-value!" not in str(exc.value)


@pytest.mark.parametrize(
    ("source", "error"),
    [
        ("ascend: {}\nascend: {}", "unique strings"),
        ("version: !!python/tuple [1]", "invalid YAML"),
        ("ascend: &self {a: *self}", "does not accept YAML aliases"),
        ("[" * 65 + "]" * 65, "nesting limit"),
    ],
    ids=["duplicate-keys", "unsafe-tag", "recursive-alias", "depth-limit"],
)
def test_rejects_unsafe_or_ambiguous_yaml(source, error):
    with pytest.raises(DataError, match=error):
        parse_yaml(source, "fixture")


def test_plain_yaml_scalar_values_preserved():
    assert parse_yaml("[2025-05-09, On, 00123, 123:45, 8e2, false]", "fixture") == [
        "2025-05-09",
        "On",
        "00123",
        "123:45",
        800.0,
        False,
    ]


@pytest.mark.parametrize(
    ("source", "error"),
    [
        ('{"a": 1, "a": 2}', "unique"),
        ('{"k": 1e10000}', "finite"),
    ],
    ids=["duplicate-keys", "nonfinite-number"],
)
def test_strict_json(source, error):
    with pytest.raises(DataError, match=error):
        parse_json(source, "fixture")


def test_input_file_limits(tmp_path):
    fifo = tmp_path / "fifo"
    os.mkfifo(fifo)
    with pytest.raises(DataError, match="regular file"):
        read_bytes(fifo, "master")
    oversized = tmp_path / "oversized"
    with oversized.open("wb") as stream:
        stream.truncate(8 * 1024 * 1024 + 1)
    with pytest.raises(DataError, match="8 MiB"):
        read_bytes(oversized, "master")
    with pytest.raises(DataError, match="UTF-8"):
        utf8(b"\xff", "master")
