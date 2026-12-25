# Implementation summary

```text
README.md / CONTRIBUTING.md         setup, workflow and quality commands
config/                           versioned defaults and example overrides
skills/jobmaxx-ascend/             canonical entry point and six shared references
integrations/                     ChatGPT, Codex and Claude Code host instructions
scripts/                          deterministic skill ZIP and local installation
src/jobmaxxer_support/            offline validation, scoring, estimation and safe writes
requirements-rendercv.txt         external renderer and PDF inspection pins
examples/                         synthetic masters, posting, assessment and outputs
tests/{unit,integration,fixtures}/ core, packaging and actual RenderCV checks
.github/workflows/ci.yml          Python 3.12 checks with mandatory RenderCV
```

## Design choices

- The reasoning host reads the posting and master, decides statuses, chooses and audits claims, and records provenance. The Python support package checks explicit contracts but cannot establish semantic truth from strings or verify real-world qualifications. Neither the skill ZIP nor the local utilities require a separate developer API key.
- The full-master weighted fit and draft coverage are separate measurements. The example shows both a critical unknown and an unsupported mandatory technology, as well as a documented preferred qualification left out of the draft. It preserves the measurement environment and role/project associations.
- The RenderCV CLI is the sole renderer. Structural YAML checking, visible-line estimation and observed PDF pages are separate checks. Source fixtures are text only; `dist/` artifacts are local and ignored.

## Final local verification

On macOS arm64, a fresh CPython **3.12.14** environment installed with `python -m pip install -e '.[dev]' -r requirements-rendercv.txt` resolved RenderCV **2.8** and pypdf **7.4.2**. `python -m pip check` found no broken requirements.

| Check | Observed result |
| --- | --- |
| `python -m ruff check .` | Passed. |
| `python -m ruff format --check .` | All 41 files formatted. |
| `python -m mypy` | No issues in 12 source files. |
| `JOBMAXXER_REQUIRE_RENDERCV=1 python -m pytest` | 76 passed, no skips, including fixture replay, skill packaging/installation, native PDF rendering and error cases. |
| `python scripts/build_skill.py` and `python -m zipfile -t dist/skill.zip` | The default archive was built, rebuilt identically, and compared byte for byte with all seven canonical ChatGPT content files. SHA-256: `6413abfb5ab71f554f037d473577c10579cc0ca69c96f955177783adf0be1c6c`. The earlier default ZIP was preserved as `dist/skill-pre-audit-d59525133ed4.zip`; only `dist/skill.zip` is current. |
| [Example replay commands](../examples/README.md), using a fresh `dist/example-backend-audit` | YAML, report, and analysis matched their snapshots; both source masters stayed unchanged. Strict `pypdf` inspection found one searchable page and preserved the 250 ms to 180 ms staging measurement, without Redis, Kubernetes, or unsupported eligibility/on-call claims. |

The final audit added structural checks for provenance of changed visible header fields and for RenderCV's embedded file routing and automatic remote photo downloads. These checks don't replace the semantic audit or native validation.

Hosted GitHub Actions and live skill discovery, installation and inference behavior in ChatGPT, Codex and Claude Code were not run. Archive integrity and installation layout checks exercise local files only. The [host checklist and conversational simulation notes](evaluation.md) distinguish these from a live run.
