"""Versioned options and precedence, with paths anchored at their source."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .data import (
    Data,
    DataError,
    Object,
    mapping,
    nonblank,
    parse_json,
    parse_yaml,
    read_bytes,
    strings,
    utf8,
)

_DEFAULT_FILE = Path("jobmaxx.yaml")


@dataclass(frozen=True)
class LineBudgetConfig:
    min: int = 55
    max: int = 70
    wrap_columns: int = 88
    bullet_indent: int = 4
    section_gap: int = 1
    entry_gap: int = 0


@dataclass(frozen=True)
class MatchWeights:
    mandatory: float = 3
    preferred: float = 2
    responsibility: float = 1


@dataclass(frozen=True)
class MatchConfig:
    weights: MatchWeights = field(default_factory=MatchWeights)
    partial_credit: float = 0.5
    strong_threshold: float = 80
    partial_threshold: float = 50


@dataclass(frozen=True)
class AscendConfig:
    target_lines: LineBudgetConfig = field(default_factory=LineBudgetConfig)
    max_bullets_per_experience: int = 4
    max_bullets_per_project: int = 3
    section_priority: tuple[str, ...] = ("experience", "projects", "education", "skills")
    match: MatchConfig = field(default_factory=MatchConfig)
    emit_analysis_json: bool = True
    emit_match_report: bool = True


@dataclass(frozen=True)
class RenderCVFiles:
    design_file: str | None = None
    settings_file: str | None = None


@dataclass(frozen=True)
class TopdfConfig:
    rendercv: RenderCVFiles = field(default_factory=RenderCVFiles)
    generate_pdf: bool = True
    output_dir: str = "./output"


@dataclass(frozen=True)
class JobmaxxConfig:
    version: int = 1
    ascend: AscendConfig = field(default_factory=AscendConfig)
    topdf: TopdfConfig = field(default_factory=TopdfConfig)


_PATH_KEYS = {"topdf.output_dir", "topdf.rendercv.design_file", "topdf.rendercv.settings_file"}


def _path_string(value: Data, label: str, base: Path) -> str | None:
    if value is None and label != "topdf.output_dir":
        return None
    path = nonblank(value, label)
    if "\0" in path:
        raise DataError(f"{label} must be a valid path")
    try:
        return str(base / Path(path).expanduser())
    except RuntimeError:
        raise DataError(f"cannot expand home in {label}") from None


def _merge(target: Object, incoming: Object, base: Path, prefix: str = "") -> None:
    for key, value in incoming.items():
        label = f"{prefix}{key}"
        if key not in target:
            raise DataError(f"unknown config key: {label}")
        if isinstance(target[key], dict):
            _merge(mapping(target[key], label), mapping(value, label), base, f"{label}.")
        else:
            target[key] = _path_string(value, label, base) if label in _PATH_KEYS else value


def _override(target: Object, expression: str, cwd: Path) -> None:
    key, sep, raw = expression.partition("=")
    if not sep:
        raise DataError("overrides use dotted.key=JSON")
    parts = key.split(".")
    cursor = target
    for part in parts[:-1]:
        cursor = mapping(cursor.get(part), f"override path for {key}")
    leaf = parts[-1]
    if leaf not in cursor or isinstance(cursor[leaf], dict):
        raise DataError(f"override must name a config leaf: {key}")
    _merge(
        cursor,
        {leaf: parse_json(raw, f"override {key}")},
        cwd,
        ".".join(parts[:-1]) + "." if len(parts) > 1 else "",
    )


def _int(obj: Object, key: str, minimum: int = 0) -> int:
    value = obj[key]
    if type(value) is not int or value < minimum:
        raise DataError(f"{key} must be an integer >= {minimum}")
    return value


def _number(obj: Object, key: str, maximum: float = math.inf) -> float:
    value = obj[key]
    if type(value) not in (int, float):
        raise DataError(f"{key} must be a number between 0 and {maximum:g}")
    assert isinstance(value, (int, float))
    try:
        result = float(value)
    except OverflowError:
        result = math.inf
    if not math.isfinite(result) or not 0 <= result <= maximum:
        raise DataError(f"{key} must be finite and between 0 and {maximum:g}")
    return result


def _bool(obj: Object, key: str) -> bool:
    value = obj[key]
    if not isinstance(value, bool):
        raise DataError(f"{key} must be true or false")
    return value


def _line_config(obj: Object) -> LineBudgetConfig:
    minimum, maximum = _int(obj, "min", 1), _int(obj, "max", 1)
    columns, indent = _int(obj, "wrap_columns", 1), _int(obj, "bullet_indent")
    if minimum > maximum:
        raise DataError("ascend.target_lines.min cannot exceed max")
    if indent >= columns:
        raise DataError("ascend.target_lines.bullet_indent must be below wrap_columns")
    return LineBudgetConfig(
        minimum, maximum, columns, indent, _int(obj, "section_gap"), _int(obj, "entry_gap")
    )


def _match_config(obj: Object) -> MatchConfig:
    weights = mapping(obj["weights"], "ascend.match.weights")
    strong = _number(obj, "strong_threshold", 100)
    partial = _number(obj, "partial_threshold", 100)
    if strong <= partial:
        raise DataError("ascend.match.strong_threshold must exceed partial_threshold")
    return MatchConfig(
        MatchWeights(
            *(_number(weights, key) for key in ("mandatory", "preferred", "responsibility"))
        ),
        _number(obj, "partial_credit", 1),
        strong,
        partial,
    )


def _native_file(obj: Object, key: str) -> str | None:
    if obj[key] is None:
        return None
    path = Path(nonblank(obj[key], key))
    try:
        if path.is_file():
            return str(path.resolve(strict=True))
    except (OSError, RuntimeError):
        pass
    raise DataError(f"configured topdf.rendercv.{key} is not a regular file: {path}")


def load_config(path: Path | None = None, overrides: Sequence[str] = ()) -> JobmaxxConfig:
    cwd = Path.cwd()
    defaults: Object = asdict(JobmaxxConfig())
    ascend_defaults = mapping(defaults["ascend"], "ascend")
    ascend_defaults["section_priority"] = list(AscendConfig().section_priority)
    topdf_defaults = mapping(defaults["topdf"], "topdf")
    topdf_defaults["output_dir"] = _path_string(
        topdf_defaults["output_dir"], "topdf.output_dir", cwd
    )
    config_file = path if path is not None else _DEFAULT_FILE
    if path is not None or config_file.exists(follow_symlinks=False):
        content = utf8(read_bytes(config_file, "config"), "config")
        try:
            base = config_file.resolve(strict=True).parent
        except (OSError, RuntimeError):
            raise DataError(f"cannot resolve config path: {config_file}") from None
        _merge(defaults, mapping(parse_yaml(content, "config"), "config"), base)
    for override in overrides:
        _override(defaults, override, cwd)
    if _int(defaults, "version", 1) != 1:
        raise DataError("unsupported config version; expected 1")
    ascend = mapping(defaults["ascend"], "ascend")
    topdf = mapping(defaults["topdf"], "topdf")
    native = mapping(topdf["rendercv"], "topdf.rendercv")
    return JobmaxxConfig(
        ascend=AscendConfig(
            _line_config(mapping(ascend["target_lines"], "ascend.target_lines")),
            _int(ascend, "max_bullets_per_experience", 1),
            _int(ascend, "max_bullets_per_project", 1),
            strings(ascend["section_priority"], "ascend.section_priority", unique=True),
            _match_config(mapping(ascend["match"], "ascend.match")),
            _bool(ascend, "emit_analysis_json"),
            _bool(ascend, "emit_match_report"),
        ),
        topdf=TopdfConfig(
            RenderCVFiles(
                _native_file(native, "design_file"), _native_file(native, "settings_file")
            ),
            _bool(topdf, "generate_pdf"),
            nonblank(topdf["output_dir"], "topdf.output_dir"),
        ),
    )
