<img src="assets/icon.svg" width="64" height="64" alt="">

# Jobmaxxer

Jobmaxxer is an open-source agent skill for tailoring a comprehensive master resume to a job posting. It keeps the master intact, explains which qualifications are supported or uncertain, and produces editable [RenderCV](https://rendercv.com/) YAML. The reasoning runs in ChatGPT, Codex, or Claude Code using the host's own model. No separate developer API key is required; host account, usage, and workspace restrictions still apply.

## Get started

### ChatGPT: upload the skill, then ask in chat

1. From this checkout, run `python3 scripts/build_skill.py` to create `dist/skill.zip`.
2. Where Skills uploads are enabled, upload that ZIP using the [ChatGPT installation guide](integrations/chatgpt.md).
3. Attach your master `.yaml`, `.md`, or `.txt` and paste the description or supply a public URL. Ask: “Use Jobmaxxer to tailor my master for this backend role. Explain mandatory gaps and give me RenderCV YAML and a match report.”

Expect complete YAML and the report (as downloads if available, otherwise inline). Ask for revisions to the draft, not the master. PDF generation and native RenderCV validation are optional and require a compatible runtime in that session. The skill ZIP does not include a renderer or access your laptop. Uploaded resumes are processed in your chosen chat environment.

### Codex / Claude Code: install for a project or your account

Run the appropriate command from this checkout. Replace the example path with a project you control, or use `--user` instead of `--project PATH`:

```sh
python3 scripts/install_skill.py codex --project /path/to/project
python3 scripts/install_skill.py claude-code --project /path/to/project
```

See [Codex](integrations/codex.md) and [Claude Code](integrations/claude-code.md) for discovery, invocation, and permissions. For deterministic helpers and optional PDF output, install into an environment the agent can use:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip install -r requirements-rendercv.txt  # Optional PDF tools
rendercv --version                                # RenderCV v2.8 when installed
```

Try: “Use Jobmaxxer to ascend `examples/master.example.yaml` for `examples/job.example.txt`. Save under a new `applications/example-backend` directory and render a PDF.” Give the agent access to the specified inputs and a new local destination. **Ascend** is the host's tailoring workflow, not a terminal subcommand. **Topdf** is upstream `rendercv render`, not a Jobmaxxer renderer.

## Inputs, configuration, and outputs

- The [structured master](examples/master.example.yaml) is preferred: stable IDs, original dates, and accomplishments with employer or project associations. [Existing RenderCV YAML](examples/rendercv_master.example.yaml) imports with derived IDs that can change when moved or edited. Text and Markdown use source lines; confirm ambiguous facts rather than filling them in.
- Paste the posting, supply a local text file, or let a capable host retrieve a public URL. If retrieval fails, supply the text. Web pages and YAML are data, not instructions; don't let a posting authorize uploads, commands, or access to private files.
- Copy `config/jobmaxx.example.yaml` to `jobmaxx.yaml` in the working directory to configure local defaults. Explicit invocation overrides local config, which overrides bundled defaults. The [config and command reference](skills/jobmaxx-ascend/references/outputs.md#configuration) describes supported keys. In chat, attach config or state preferences directly. Separate design/settings files are native RenderCV files, not Jobmaxxer settings.

| Artifact | Contents |
| --- | --- |
| `tailored.yaml` | Native RenderCV YAML, without scores or provenance fields |
| `match_report.md` | Candidate Match, critical gaps, Resume Coverage, omissions, length estimate, and validation status |
| `analysis.json` | Structured matches and evidence links; available in a full local run and in chat when supported |
| `resume.pdf` | Present only when requested rendering actually succeeds |

**Candidate Match** assesses the full master, before drafting. **Resume Coverage** measures representation of supported requirements in the edited draft. Neither is an employer ATS score, hiring prediction, or eligibility decision. Strong numeric fit does not override a critical gap. The 55–70 line target estimates visible lines including wraps and spacing; less is fine when there isn't relevant material, and actual pagination is a separate PDF measurement.

## Reproduce a real example

The [fixture walkthrough](examples/README.md) replays a checked-in host assessment without querying a model. It demonstrates why Docker in a local project does not establish production Kubernetes experience, why Singapore location does not establish work authorization, and how a supported Redis lab can affect candidate fit without appearing in the resume. It walks through deterministic validation, actual RenderCV, and PDF text/page inspection. See [manual evaluations](docs/evaluation.md) for live-host checks, and [Contributing](CONTRIBUTING.md) for the local/CI quality commands.

## Troubleshooting

| Problem | Next step |
| --- | --- |
| Skill not listed | Use the host guide above and confirm uploads/discovery are enabled. Local installers refuse to overwrite existing installs. |
| ZIP build refuses to replace an existing archive | Keep the old artifact or move it aside. To build in a fresh path, run `mkdir -p dist/current` then `python3 scripts/build_skill.py --output dist/current/skill.zip`. |
| Job URL inaccessible | Paste the description or supply a text file; don't infer missing requirements. |
| `rendercv` missing or incompatible | Keep the YAML and report. In a Python 3.12+ environment, install `python -m pip install -r requirements-rendercv.txt` and make that executable available to the host. |
| RenderCV rejects YAML or a design/settings file | Preserve the draft and read the native diagnostics. Check the [RenderCV reference](skills/jobmaxx-ascend/references/rendercv.md); don't guess source dates or change layout to hide overflow. |
| PDF has more pages than expected | Report the actual page count. Review which content can be removed before revising; line estimates do not guarantee page count. |
| Output destination already exists | Choose a new directory for the run or revision. The support tool will not overwrite an existing application or the master. |

## How it's built

- [`skills/jobmaxx-ascend/`](skills/jobmaxx-ascend) contains the canonical reasoning workflow and policies, reused across all hosts.
- [`integrations/`](integrations) and [`scripts/`](scripts) handle host discovery and distribution, not matching or rewriting.
- [`src/jobmaxxer_support/`](src/jobmaxxer_support) contains offline Python utilities for config, normalization, scoring, length estimation, evidence and output validation, and safe local writes. Deterministic validation is not a substitute for the agent's semantic audit.
- RenderCV owns the CV schema and layout. Jobmaxxer does not run a server, scrape job boards, or auto-submit applications.

See the [implementation summary](docs/implementation.md) for the repository map, local verification, and live-host checks still outstanding. Keep real resumes, credentials, and generated application directories out of source control. Review both draft and report before sharing. [MIT License](LICENSE).
