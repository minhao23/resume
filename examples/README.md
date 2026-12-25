# Synthetic backend application

Every person, organization, and accomplishment is fictional. The master files describe the same history: [`master.example.yaml`](master.example.yaml) has stable record and accomplishment IDs, while [`rendercv_master.example.yaml`](rendercv_master.example.yaml) demonstrates importing an existing RenderCV master with derived IDs. The [posting](job.example.txt) is a local text file; no network access or model calls are needed for replay.

[`assessment.json`](assessment.json) is the **host reasoning snapshot**: it classifies and matches the posting against the full master, chooses what to include, and links every factual draft entry and bullet to source evidence. The checked-in [`tailored.yaml`](expected/tailored.yaml), [`match_report.md`](expected/match_report.md), and derived [`analysis.json`](expected/analysis.json) capture the expected ascend result, before the separate render step.

The candidate has direct Python, PostgreSQL, and testing evidence. Current work authorization without sponsorship remains **unknown**, and production Kubernetes operations are **not evidenced** by local Docker. A local Redis lab supports a preferred requirement and contributes to **Candidate Match (63.89/100)**, but was deliberately left out of the draft in favor of the reliability project, so **Resume Coverage (80%)** differs. The 35-line estimate is below target; don't pad an evidence-limited draft. No credentials, private data, or generated PDF are checked in.

## Replay with the real CLI

From the repository root, use the Python 3.12 environment in [Contributing](../CONTRIBUTING.md). Keep the relative `--master` path shown here: some provenance IDs incorporate that path, and a local `jobmaxx.yaml` is deliberately bypassed by the explicit example configuration.

```sh
jobmaxxer-support validate --config config/jobmaxx.example.yaml \
  --master examples/master.example.yaml --assessment examples/assessment.json \
  --tailored examples/expected/tailored.yaml --report examples/expected/match_report.md \
  --analysis examples/expected/analysis.json

mkdir -p dist
out="$(pwd -P)/dist/example-backend"
jobmaxxer-support prepare --config config/jobmaxx.example.yaml \
  --master examples/master.example.yaml --assessment examples/assessment.json \
  --tailored examples/expected/tailored.yaml --report examples/expected/match_report.md \
  --output-dir "$out"
```

`prepare` refuses to replace an existing directory. Run the next step only if `prepare` succeeds; use a new directory on repeat runs. To see the expected sections and source links without rendering, open the files under `examples/expected/`.

```sh
(
  set -e
  scratch=$(mktemp -d)
  trap 'rm -rf -- "$scratch"' EXIT
  rendercv --version
  rendercv render "$out/tailored.yaml" \
    --pdf-path "$scratch/resume.pdf" --typst-path "$scratch/resume.typ" \
    --dont-generate-markdown --dont-generate-html --dont-generate-png
  python - "$scratch/resume.pdf" "$out/resume.pdf" <<'PY'
import sys
from pathlib import Path
from pypdf import PdfReader

source, destination = map(Path, sys.argv[1:])
assert source.is_file() and not source.is_symlink()
reader = PdfReader(source, strict=True)
text = " ".join("\n".join(page.extract_text() or "" for page in reader.pages).split())
assert "250 ms to 180 ms in a staging load test" in text
assert "Kubernetes" not in text and "Redis" not in text
with destination.open("xb") as pdf:
    pdf.write(source.read_bytes())
print(f"Actual pages: {len(reader.pages)}")
print(text)
PY
)
```

The one-page fixture is checked by parsing the real PDF, **not** by converting 35 estimated lines into a page count. The prepared JSON says `rendercv: not_run` because that field describes the support utility stage only. Watch the separate CLI/inspector output for rendering and actual pages. RenderCV uses Typst as an intermediate; this example cleans up its own scratch directory.

Run the replay test in strict mode to verify deterministic artifacts, traceability, an actual RenderCV PDF, and extracted text without a host account:

```sh
JOBMAXXER_REQUIRE_RENDERCV=1 python -m pytest tests/integration/test_example_workflow.py
```

For live ChatGPT, Codex, or Claude Code behavior see the [manual checklist](../docs/evaluation.md); a fixture replay does not validate any hosted agent or upload.
