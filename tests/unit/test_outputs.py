import hashlib

import pytest
from conftest import MASTER, REPORT, ROLE, TAILORED, provenance

from jobmaxxer_support.config import JobmaxxConfig, load_config
from jobmaxxer_support.data import DataError, parse_yaml
from jobmaxxer_support.master import normalize_master
from jobmaxxer_support.outputs import compile_analysis, validate_analysis
from jobmaxxer_support.rendercv_input import parse_cv


def build(assessment, *, master=MASTER, yaml=TAILORED, report=REPORT, config=None):
    return compile_analysis(
        assessment,
        normalize_master(master, "master.yaml"),
        parse_cv(parse_yaml(yaml, "fixture"), tailored=True),
        report,
        config or JobmaxxConfig(),
    )


def test_candidate_match_coverage_and_keyword_visibility_are_separate(assessment):
    result = build(assessment)
    coverage = result["resume_coverage"]
    assert result["candidate_match"]["score"] == 60
    assert coverage["score"] == 50
    assert coverage["represented"] == ("api",)
    assert coverage["omitted"] == ("tests",)
    assert coverage["covered_keywords"] == ("Python", "API")
    assert coverage["unsupported_keywords"] == ("authorization", "AWS")

    paraphrase = build(assessment, yaml=TAILORED.replace("REST API", "REST interface"))
    assert paraphrase["candidate_match"] == result["candidate_match"]
    assert paraphrase["resume_coverage"]["score"] == coverage["score"]
    assert paraphrase["resume_coverage"]["unrepresented_keywords"] == ("API", "pytest")


def test_changed_header_needs_evidence_and_only_visible_caption_counts(assessment):
    draft = TAILORED.replace(
        "  sections:",
        "  custom_connections:\n"
        "    - placeholder: Python demos\n"
        "      url: https://example.com/API\n"
        "  sections:",
    ).replace("REST API", "REST interface")
    assessment["provenance"][1]["requirement_ids"] = []
    with pytest.raises(DataError, match="new or changed header fields"):
        build(assessment, yaml=draft)

    assessment["provenance"].append(
        provenance("/cv/custom_connections", "exp_001", "acc_001", "api")
    )
    coverage = build(assessment, yaml=draft)["resume_coverage"]
    assert coverage["represented"] == ("api",)
    assert coverage["covered_keywords"] == ("Python",)


def test_photo_path_cannot_be_a_visible_provenance_target(assessment):
    draft = TAILORED.replace("  sections:", "  photo: Python-API.png\n  sections:")
    assessment["provenance"].append(provenance("/cv/photo", "exp_001", "acc_001", "api"))
    with pytest.raises(DataError, match="unique visible draft target"):
        build(assessment, yaml=draft)


def test_empty_requirements_have_no_match_or_coverage_score(assessment):
    assessment.update(requirements=[], omissions=[])
    assessment["provenance"][1]["requirement_ids"] = []
    result = build(assessment)
    assert result["resume_coverage"]["score"] is None
    assert result["candidate_match"]["tier"] == "unscorable"
    assert result["candidate_match"]["score"] is None


def test_saved_analysis_records_native_config_and_detects_changed_artifacts(
    assessment, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    native = tmp_path / "render.yml"
    native.write_text("design: {theme: classic}\n")
    config = load_config(overrides=[f'topdf.rendercv.design_file="{native}"'])
    saved = build(assessment, config=config)
    assert saved["rendercv_files"]["design_file"] == {
        "path": str(native.resolve()),
        "sha256": hashlib.sha256(native.read_bytes()).hexdigest(),
    }
    validate_analysis(saved, build(assessment, config=config))
    with pytest.raises(DataError, match="does not equal"):
        validate_analysis(
            saved, build(assessment, report=REPORT + "Still unknown.\n", config=config)
        )


@pytest.mark.parametrize(
    ("index", "mutation", "error"),
    [
        (1, {"target": ROLE}, "unique visible"),
        (1, {"evidence_ids": ["not-a-source-id"]}, "unknown evidence ID"),
        (1, {"evidence_ids": ["acc_002"]}, "different source association"),
        (
            1,
            {"parent_id": "proj_001", "evidence_ids": ["acc_002"], "requirement_ids": []},
            "child association",
        ),
        (1, {"requirement_ids": ["cloud"]}, "share matching evidence"),
        (0, {"parent_id": "proj_001", "evidence_ids": ["proj_001"]}, "type disagrees"),
    ],
    ids=[
        "duplicate-target",
        "unknown-id",
        "wrong-evidence-parent",
        "wrong-draft-parent",
        "unsupported-requirement",
        "wrong-record-type",
    ],
)
def test_invalid_provenance(assessment, index, mutation, error):
    assessment["provenance"][index].update(mutation)
    with pytest.raises(DataError, match=error):
        build(assessment)


@pytest.mark.parametrize(
    ("edited", "error"),
    [
        (TAILORED.replace("Example Works", "Different Employer"), "company disagrees"),
        (
            TAILORED.replace(
                "        highlights:", "        summary: New claim.\n        highlights:"
            ),
            "provenance missing",
        ),
        (TAILORED + "provenance: {}\n", "only accepts"),
    ],
    ids=["changed-employer", "uncited-claim", "extra-root-field"],
)
def test_draft_requires_source_facts_and_keeps_internal_data_separate(assessment, edited, error):
    with pytest.raises(DataError, match=error):
        build(assessment, yaml=edited)


def test_incomplete_dates_may_be_omitted_but_not_promoted_to_ongoing(assessment):
    master = MASTER.replace("    end_date: 2025-07\n", "")
    draft = TAILORED.replace("        end_date: 2025-07\n", "")
    with pytest.raises(DataError, match="would treat it as ongoing"):
        build(assessment, master=master, yaml=draft)

    omitted = draft.replace("        start_date: 2025-01-08\n", "")
    result = build(assessment, master=master, yaml=omitted)
    assert any("without an explicit end" in warning for warning in result["master"]["warnings"])
    with pytest.raises(DataError, match="must preserve the source date"):
        build(assessment, master=master, yaml=TAILORED.replace("2025-07", "present"))


def test_combined_degree_can_be_split_without_inventing_qualification(assessment):
    master = (
        MASTER + "education: [{id: edu_1, institution: Example U, degree: BSc Computer Science}]\n"
    )
    assessment["provenance"].append(provenance("/cv/sections/Education/0", "edu_1", "edu_1"))
    draft = (
        TAILORED
        + "    Education: [{institution: Example U, degree: BSc, area: Computer Science}]\n"
    )
    assert build(assessment, master=master, yaml=draft)["validation"]["evidence"] == "passed"
    with pytest.raises(DataError, match="degree/area disagrees"):
        build(assessment, master=master, yaml=draft.replace("BSc", "MSc"))


def test_critical_gaps_must_be_visible_not_fenced(assessment):
    hidden = REPORT.replace("## Critical gaps", "```md\n## Critical gaps").replace(
        "## Resume Coverage", "```\n\n## Resume Coverage"
    )
    with pytest.raises(DataError, match="Critical gaps"):
        build(assessment, report=hidden)


def test_omissions_must_explain_missing_supported_requirements(assessment):
    assessment["omissions"] = []
    with pytest.raises(DataError, match="omissions must explain exactly"):
        build(assessment)


def test_limited_audit_requires_uncertainty_and_cannot_be_reported_as_complete(assessment):
    assessment["semantic_audit"] = "limited"
    assert build(assessment)["validation"]["semantic_audit"] == "limited"
    assessment["uncertainties"] = []
    with pytest.raises(DataError, match="needs an explanation"):
        build(assessment)


def test_required_assessment_field_cannot_be_omitted(assessment):
    del assessment["warnings"]
    with pytest.raises(DataError, match="missing: warnings"):
        build(assessment)


@pytest.mark.parametrize(
    ("reference", "error"),
    [
        ("file:///tmp/synthetic", "HTTP"),
        ("https://user@example.com/", "without credentials"),
    ],
    ids=["local-scheme", "credentials"],
)
def test_job_url_rejects_unsafe_references(assessment, reference, error):
    assessment["job"].update(kind="url", status="retrieved", reference=reference)
    with pytest.raises(DataError, match=error):
        build(assessment)


def test_failed_url_needs_fallback_before_assessment(assessment):
    job = assessment["job"]
    job.update(kind="url", status="failed", reference="https://example.com/backend")
    with pytest.raises(DataError, match="must be retrieved or fallback"):
        build(assessment)
    job.update(status="fallback", retrieved_at="2026-12-22T12:34:56Z")
    assert build(assessment)["job"] == job
