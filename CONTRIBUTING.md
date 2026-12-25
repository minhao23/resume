# Contributing to Jobmaxxer

## Local checks

Use Python 3.12 and run from the repository root. These are the checks configured in [CI](.github/workflows/ci.yml):

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]' -r requirements-rendercv.txt
python -m ruff check .
python -m ruff format --check .
python -m mypy
python scripts/build_skill.py
JOBMAXXER_REQUIRE_RENDERCV=1 python -m pytest
```

Strict mode fails if the RenderCV CLI or required PDF inspection is missing. For a quick offline iteration after installing `.[dev]`, run `python -m pytest tests/unit tests/integration/test_skill_packaging.py`. See the [fixture walkthrough](examples/README.md) to replay the checked-in assessment with no LLM. Treat generated ZIPs and PDFs as local build outputs, not source.

## Where changes belong

- Make tailoring policy changes in [`skills/jobmaxx-ascend`](skills/jobmaxx-ascend), not separately for each host. Edit host integrations only for installation, permissions, file handling, or capability-specific fallbacks.
- Add deterministic checks in [`src/jobmaxxer_support`](src/jobmaxxer_support). Keep evidence association checks separate from claims about semantic truth. Avoid external calls, model credentials, and a second RenderCV schema or engine.
- Test changed behavior at its boundary. For a new RenderCV version, verify upstream schema, CLI help, actual renders, and output diagnostics before changing the pin. For behavior that depends on a reasoning host, update or run the [manual evaluations](docs/evaluation.md); a packaging test is not a hosted smoke test.

Use fictional data and reserved example domains for fixtures. Keep real master resumes, local config, job applications, generated outputs, and credentials out of source control. Check `git status` and inspect any diff before sharing; ignore rules cannot identify personal data by content.
