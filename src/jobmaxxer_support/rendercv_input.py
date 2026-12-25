"""Common content shape for import and estimates, not a RenderCV schema validator."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from .data import Data, DataError, Object, mapping, nonblank, pointer, sequence

ROOT_FIELDS = frozenset({"cv", "design", "locale", "settings"})
# Native RenderCV 2.8 routing belongs to the approved invocation, not draft data.
_ROUTING_FIELDS = frozenset({"design", "locale", "output_folder"}) | {
    f"{format}_path" for format in ("typst", "pdf", "markdown", "html", "png")
}


@dataclass(frozen=True)
class TailoredDraft:
    raw: Object
    cv: Object
    sections: dict[str, list[Data]]


def has_unconfirmed_end(entry: Object) -> bool:
    return (
        entry.get("start_date") is not None
        and entry.get("end_date") is None
        and entry.get("date") in (None, "")
    )


def parse_cv(raw: Data, *, tailored: bool = False) -> TailoredDraft:
    root = mapping(raw, "RenderCV input")
    if tailored:
        if root.keys() - ROOT_FIELDS:
            raise DataError(
                "tailored YAML only accepts cv, design, locale and settings at the root"
            )
        settings = root.get("settings")
        command = settings.get("render_command") if isinstance(settings, dict) else None
        if isinstance(command, dict) and (paths := _ROUTING_FIELDS & command.keys()):
            names = ", ".join(sorted(paths))
            raise DataError(
                f"tailored settings.render_command must not include routing fields ({names}); "
                "use approved RenderCV CLI arguments instead"
            )
    cv = mapping(root.get("cv"), "cv")
    if tailored and isinstance(photo := cv.get("photo"), str):
        try:
            remote = urlsplit(photo).scheme in {"http", "https"}
        except ValueError:
            raise DataError("tailored cv.photo must reference an approved local file") from None
        if remote:
            raise DataError("tailored cv.photo cannot reference a remote photo; use a local file")
    sections: dict[str, list[Data]] = {}
    if cv.get("sections") is not None:
        for name, items in mapping(cv["sections"], "cv.sections").items():
            if not name.strip():
                raise DataError("section names must not be empty")
            path = pointer("/cv/sections", name)
            entries = sequence(items, path)
            for index, entry in enumerate(entries):
                label = pointer(path, index)
                if isinstance(entry, str):
                    nonblank(entry, label)
                else:
                    fields = mapping(entry, label)
                    if not fields:
                        raise DataError(f"{label} must not be empty")
                    if tailored and has_unconfirmed_end(fields):
                        raise DataError(
                            f"{label} has a start_date without an end_date; RenderCV would treat it as ongoing"
                        )
                    if fields.get("highlights") is not None:
                        for highlight in sequence(fields["highlights"], f"{label}/highlights"):
                            nonblank(highlight, f"{label}/highlights item")
                    if fields.get("summary") is not None and not isinstance(fields["summary"], str):
                        raise DataError(f"{label}/summary must be a string or null")
            sections[name] = entries
    return TailoredDraft(root, cv, sections)


def entry_items(draft: TailoredDraft) -> list[tuple[str, Data]]:
    return [
        (pointer(pointer("/cv/sections", section), index), entry)
        for section, entries in draft.sections.items()
        for index, entry in enumerate(entries)
    ]
