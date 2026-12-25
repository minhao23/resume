from dataclasses import replace

import pytest
from conftest import MASTER

from jobmaxxer_support.config import LineBudgetConfig, MatchConfig, MatchWeights
from jobmaxxer_support.data import DataError, parse_yaml
from jobmaxxer_support.line_budget import estimate_visible_lines
from jobmaxxer_support.master import normalize_master
from jobmaxxer_support.rendercv_input import parse_cv
from jobmaxxer_support.scoring import parse_matches, score_candidate


def test_weight_changes_score_without_clearing_critical_gap(assessment):
    matches = parse_matches(assessment, normalize_master(MASTER, "master.yaml"))
    default = score_candidate(matches, MatchConfig())
    weighted = score_candidate(matches, MatchConfig(MatchWeights(0, 1, 1), partial_credit=0.9))
    assert (default.score, default.tier) == (60, "partial")
    assert (weighted.score, weighted.tier) == (95, "strong")
    assert default.weights == {"api": 3, "auth": 3, "cloud": 2, "tests": 2, "context": 0}
    assert (
        weighted.critical_gaps == default.critical_gaps == default.unknown_requirements == ("auth",)
    )


@pytest.mark.parametrize(
    ("mutation", "error"),
    [
        ({"text": "  BUILD  PYTHON APIs. "}, "duplicate requirement"),
        ({"category": "context"}, "only mandatory"),
        ({"status": "partial"}, "needs evidence IDs"),
        ({"status": "not_evidenced", "evidence_ids": ["acc_001"]}, "must not claim evidence"),
    ],
    ids=["same-requirement", "invalid-critical-category", "unsubstantiated", "unsupported"],
)
def test_invalid_matches(assessment, mutation, error):
    assessment["requirements"][1].update(mutation)
    with pytest.raises(DataError, match=error):
        parse_matches(assessment, normalize_master(MASTER, "master.yaml"))


def test_estimate_wrapping_spacing_header_and_bullets():
    draft = parse_cv(
        parse_yaml(
            """\
cv:
  name: Avery Smith
  email: a@example.com
  sections:
    Off: []
    Experience:
      - company: Example Labs
        position: Analyst
        date: '2026'
        summary: |-
          Tooling

          [Docs](https://example.com/long-url-that-is-not-displayed)
        highlights:
          - '**Created** internal tests for application builds.'
    Notes: [A short entry., Another entry.]
""",
            "fixture",
        ),
        tailored=True,
    )
    config = LineBudgetConfig(
        min=8, max=14, wrap_columns=22, bullet_indent=4, section_gap=1, entry_gap=1
    )
    estimate = estimate_visible_lines(draft, config)
    assert estimate.header_lines == 2
    assert estimate.heading_lines == 2
    assert estimate.entry_lines == 6
    assert estimate.highlight_lines == 4
    assert estimate.spacing_lines == 3
    assert (estimate.estimated_lines, estimate.status) == (17, "above_target")
    assert estimate_visible_lines(draft, replace(config, max=17)).status == "within_target"
    assert not hasattr(estimate, "page_count")


def test_long_unbroken_numbered_text_wraps_without_counting_hidden_metadata():
    draft = parse_cv(
        {"cv": {"sections": {"Steps": [{"number": "x" * 40, "invisible": "x" * 400}]}}}
    )
    result = estimate_visible_lines(draft, LineBudgetConfig(wrap_columns=20, bullet_indent=4))
    assert result.estimated_lines == 4  # Heading + three content lines.
