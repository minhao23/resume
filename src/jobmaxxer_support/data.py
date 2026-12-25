"""Strict UTF-8 and plain-data readers; do not expose parser excerpts in errors."""

from __future__ import annotations

import json
import math
import os
import re
import stat
from collections.abc import Hashable
from pathlib import Path
from typing import cast

import yaml
from yaml.events import AliasEvent, CollectionEndEvent, CollectionStartEvent
from yaml.nodes import MappingNode

type Data = None | bool | int | float | str | list[Data] | dict[str, Data]
type Object = dict[str, Data]

_MAX_BYTES = 8 * 1024 * 1024
_MAX_DEPTH = 64


class DataError(ValueError):
    """Invalid input or an unsafe local operation."""


class _SourceLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict[Hashable, object]:
        mapping: dict[Hashable, object] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in mapping:
                raise DataError("YAML mapping keys must be unique strings")
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


# Keep implicit dates literal and do not turn YAML 1.2 strings like 'on' into booleans.
# Also avoid implicit YAML 1.1 octal and sexagesimal values from PyYAML's defaults.
_REVISED_TAGS = {f"tag:yaml.org,2002:{tag}" for tag in (" timestamp bool int float".split())}
_SourceLoader.yaml_implicit_resolvers = {
    key: [(tag, regex) for tag, regex in rules if tag not in _REVISED_TAGS]
    for key, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
for tag, pattern, initials in (
    ("bool", r"^(?:true|True|TRUE|false|False|FALSE)$", "tTfF"),
    ("int", r"^[-+]?(?:0|[1-9][0-9]*)$", "-+0123456789"),
    (
        "float",
        r"^[-+]?(?:(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?|[0-9]+[eE][-+]?[0-9]+)$",
        "-+0123456789.",
    ),
):
    _SourceLoader.add_implicit_resolver(
        f"tag:yaml.org,2002:{tag}", re.compile(pattern), list(initials)
    )


def read_bytes(path: Path, role: str) -> bytes:
    """Read a regular file only; O_NONBLOCK prevents a FIFO open from hanging."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise DataError(f"{role} must be a regular file: {path}")
            content = stream.read(_MAX_BYTES + 1)
    except (OSError, ValueError) as exc:
        if isinstance(exc, DataError):
            raise
        raise DataError(f"cannot read {role}: {path}") from None
    if len(content) > _MAX_BYTES:
        raise DataError(f"{role} exceeds the 8 MiB input limit")
    return content


def utf8(content: bytes, role: str) -> str:
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        raise DataError(f"{role} must use UTF-8") from None


def _plain(value: object, role: str, depth: int = 0) -> Data:
    if depth > _MAX_DEPTH:
        raise DataError(f"{role} exceeds the nesting limit")
    if isinstance(value, str):
        if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise DataError(f"{role} contains an invalid Unicode surrogate")
        return value
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    if isinstance(value, list):
        return [_plain(item, role, depth + 1) for item in cast(list[object], value)]
    if isinstance(value, dict):
        result: Object = {}
        for key, item in cast(dict[object, object], value).items():
            if not isinstance(key, str):
                raise DataError(f"{role} requires string mapping keys")
            checked_key = _plain(key, role)
            assert isinstance(checked_key, str)
            result[checked_key] = _plain(item, role, depth + 1)
        return result
    raise DataError(f"{role} requires plain data and finite numbers")


def parse_yaml(text: str, role: str) -> Data:
    try:
        depth = 0
        for event in yaml.parse(text, Loader=_SourceLoader):
            if isinstance(event, AliasEvent):
                raise DataError(f"{role} does not accept YAML aliases; expand them first")
            if isinstance(event, CollectionStartEvent):
                depth += 1
                if depth > _MAX_DEPTH:
                    raise DataError(f"{role} exceeds the nesting limit")
            elif isinstance(event, CollectionEndEvent):
                depth -= 1
        return _plain(yaml.load(text, Loader=_SourceLoader), role)
    except yaml.MarkedYAMLError as exc:
        mark = exc.problem_mark
        position = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise DataError(f"invalid YAML in {role}{position}") from None
    except DataError:
        raise
    except (yaml.YAMLError, OverflowError, ValueError):
        raise DataError(f"invalid YAML in {role}") from None


def _json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DataError("JSON object keys must be unique")
        result[key] = value
    return result


def parse_json(text: str, role: str) -> Data:
    try:
        return _plain(json.loads(text, object_pairs_hook=_json_object), role)
    except json.JSONDecodeError as exc:
        raise DataError(
            f"invalid JSON in {role} at line {exc.lineno}, column {exc.colno}"
        ) from None
    except DataError:
        raise
    except (ValueError, RecursionError):
        raise DataError(f"invalid JSON in {role}") from None


def mapping(value: Data, label: str) -> Object:
    if not isinstance(value, dict):
        raise DataError(f"{label} must be a mapping")
    return value


def sequence(value: Data, label: str) -> list[Data]:
    if not isinstance(value, list):
        raise DataError(f"{label} must be a list")
    return value


def nonblank(value: Data, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DataError(f"{label} must be a nonempty string")
    return value


def strings(value: Data, label: str, *, unique: bool = False) -> tuple[str, ...]:
    result = tuple(nonblank(item, label) for item in sequence(value, label))
    if unique and len(set(result)) != len(result):
        raise DataError(f"{label} must not contain duplicates")
    return result


def exact_keys(obj: Object, required: set[str], label: str) -> None:
    if missing := required - obj.keys():
        raise DataError(f"{label} missing: {', '.join(sorted(missing))}")
    if obj.keys() - required:
        raise DataError(f"{label} contains unexpected fields")


def pointer(base: str, segment: str | int) -> str:
    return f"{base}/{str(segment).replace('~', '~0').replace('/', '~1')}"
