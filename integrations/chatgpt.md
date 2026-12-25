# ChatGPT

## Install the skill where uploads are enabled

1. From the Jobmaxxer checkout, run `python3 scripts/build_skill.py`. It writes `dist/skill.zip`, containing one `jobmaxx-ascend/` skill folder with `SKILL.md` and its references. If the file already contains a different build, move it aside or use `--output` to select a new `.zip` path. Python is only needed to build the ZIP, not to use the instructions in ChatGPT.
2. In ChatGPT, open **Plugins → Skills → Add → Upload from your computer** and choose `dist/skill.zip`. Wait for the review/scan and confirm the skill is installed. Availability and uploads depend on account eligibility and workspace settings. If the tab or upload action is missing, check [OpenAI's Skills in ChatGPT help](https://help.openai.com/en/articles/20001066-skills-in-chatgpt); do not assume the feature is enabled.
3. Start a chat and ask for Jobmaxxer by name, or select the skill with `@` where the picker is available. Attach a master `.yaml`, `.md`, or `.txt`, and paste the posting or provide its public URL. Use a pasted description if retrieval fails. An attached config or explicit request can override defaults. ChatGPT does not read your workstation's configuration or run its binaries.

Example: “Use Jobmaxxer to tailor my attached master resume to this backend job. Target about 55–70 visible lines. Explain the gaps and give me RenderCV YAML and a match report.”

The [canonical skill](../skills/jobmaxx-ascend/SKILL.md) defines the same workflow as the local adapters. If chat can't create attachments, expect the full YAML and report inline, with provenance where feasible. A PDF and genuine RenderCV validation require an available, compatible RenderCV runtime; the ZIP does not supply one. Ask for subsequent edits to the draft, not the master. Uploaded inputs are processed in your ChatGPT environment; only share data you're comfortable putting there. Jobmaxxer does not call a separate developer API.

**Manual smoke test (requires an eligible workspace):** install the ZIP, use the repository's synthetic master and pasted job text, and check that YAML, a fit/coverage report, and evidence are returned. Ask for a revision and confirm that it affects only the draft. With no RenderCV runtime, confirm that the response does not claim a PDF or real RenderCV validation. Local archive checks do not exercise the hosted upload scan or chat behavior.
