import hashlib

import pytest
from conftest import MASTER

from jobmaxxer_support.data import DataError, parse_yaml
from jobmaxxer_support.master import load_master, normalize_master
from jobmaxxer_support.rendercv_input import parse_cv


def test_structured_master_preserves_dates_metrics_and_associations(tmp_path):
    path = tmp_path / "master.yaml"
    path.write_text(MASTER)
    master = load_master(path)
    assert master.source_format == "structured"
    assert master.sha256 == hashlib.sha256(MASTER.encode()).hexdigest()
    evidence = master.index()
    item = evidence["acc_001"]
    assert not item.derived
    assert item.location == "/experiences/0/accomplishments/0"
    assert item.parent_id == "exp_001"
    assert item.value["technologies"] == ["Python"]
    assert item.value["metric"] is None
    assert evidence["exp_001"].value["start_date"] == "2025-01-08"
    assert evidence["acc_002"].parent_id == "proj_001"
    assert path.read_text() == MASTER


def test_legacy_rendercv_import_keeps_raw_design_and_stable_local_references():
    source = """\
cv:
  name: Example Candidate
  sections:
    Product / Platform~:
      - company: Example Works
        position: Developer
        start_date: 2025-01-08
        end_date: present
        highlights: [Created a prototype]
design: {theme: classic}
locale: {language: english}
"""
    master = normalize_master(source, "master.yaml")
    assert master.source_format == "rendercv"
    assert master.raw == parse_yaml(source, "fixture")
    by_path = {item.location: item for item in master.evidence}
    role = by_path["/cv/sections/Product ~1 Platform~0/0"]
    bullet = by_path[f"{role.location}/highlights/0"]
    assert bullet.parent_id == role.id
    assert bullet.derived and role.derived
    assert bullet.value == "Created a prototype"
    assert master.evidence == normalize_master(source, "master.yaml").evidence
    assert role.id not in normalize_master(source, "another.yaml").index()
    assert (
        role.id
        not in normalize_master(source.replace("prototype", "utility"), "master.yaml").index()
    )


def test_literal_text_source_quotes_and_uncertainty(tmp_path):
    path = tmp_path / "master.md"
    src = b"# Example Candidate\r\n\r\n - Developed API. \r\nNo dates noted.\r\n"
    path.write_bytes(src)
    master = load_master(path)
    assert master.source_format == "text"
    assert master.raw == src.decode()
    assert master.warnings
    assert [item.location for item in master.evidence] == ["L1", "L3", "L4"]
    assert master.evidence[1].value == " - Developed API. "
    assert all(item.derived and item.parent_id is None for item in master.evidence)


@pytest.mark.parametrize(
    ("source", "error"),
    [
        ("cv: {}\nprofile: {}", "either structured profile or RenderCV"),
        (MASTER.replace("acc_002", "acc_001"), "duplicate evidence ID"),
        (MASTER.replace("employer:", "organization:"), "employer must be a nonempty string"),
        ("cv: {sections: {experience: [true]}}", "must be a mapping"),
    ],
    ids=["mixed-formats", "duplicate-ids", "missing-employer", "invalid-legacy-entry"],
)
def test_invalid_master_shapes(source, error):
    with pytest.raises(DataError, match=error):
        normalize_master(source, "master.yaml")


def test_master_preserves_native_routing_that_a_draft_must_not_control():
    source = """\
cv: {name: Example Candidate}
settings:
  current_date: '2030-07-01'
  render_command:
    output_folder: private
    pdf_path: private.pdf
    typst_path: private.typ
    markdown_path: private.md
    html_path: private.html
    png_path: private.png
    design: design.yaml
    locale: locale.yaml
"""
    raw = parse_yaml(source, "fixture")
    assert normalize_master(source, "master.yaml").raw == raw
    with pytest.raises(DataError, match="routing fields") as exc:
        parse_cv(raw, tailored=True)
    assert (
        "(design, html_path, locale, markdown_path, output_folder, pdf_path, png_path, typst_path)"
        in str(exc.value)
    )


def test_draft_rejects_a_remote_photo_but_accepts_safe_native_settings():
    source = """\
cv: {name: Example Candidate, photo: ' https://example.com/photo.jpg'}
settings: {current_date: '2030-07-01', render_command: {dont_generate_png: true}}
"""
    raw = parse_yaml(source, "fixture")
    assert normalize_master(source, "master.yaml").raw == raw
    with pytest.raises(DataError, match="cannot reference a remote photo"):
        parse_cv(raw, tailored=True)
    local = parse_yaml(source.replace(" https://example.com/photo.jpg", "photo.jpg"), "fixture")
    assert parse_cv(local, tailored=True).raw == local
