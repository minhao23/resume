# Codex

Run one of these from the Jobmaxxer checkout with Python 3:

```bash
python3 scripts/install_skill.py codex --project /path/to/your/project
# Or install for your account:
python3 scripts/install_skill.py codex --user
```

The repository install copies the canonical skill to `.agents/skills/jobmaxx-ascend/` under the selected project. The user install copies it to `~/.agents/skills/jobmaxx-ascend/`. `agents/openai.yaml` is included for Codex UI metadata. Restart Codex if a new install does not appear. Do not keep both installs at the same name unless you intend to see both; Codex does not merge their instructions. The installer does not replace existing files. To update, inspect and move the old skill outside the discovery folders, then reinstall. See [Codex Agent Skills](https://developers.openai.com/codex/skills) for discovery and invocation.

The installer does not install dependencies. Optionally install deterministic helpers with `python -m pip install .` from the Jobmaxxer checkout in a permitted Python 3.12+ environment. To render, install and check the version in the [RenderCV reference](../skills/jobmaxx-ascend/references/rendercv.md); make `rendercv` and any enabled helper commands available in the Codex session's executable environment. The [canonical skill](../skills/jobmaxx-ascend/SKILL.md) also works without these helpers. Use local read/write access only for the authorized master/config and application directory; retrieve only via approved host tools, or supply a local job description. Jobmaxxer uses Codex reasoning without a separate API key.

**Manual smoke test:**

1. Start Codex in the target project (or use the user install). Confirm the skill appears via `/skills`, or select it with `$jobmaxx-ascend`.
2. With copies of the synthetic master and job description in the authorized area, ask: “Use $jobmaxx-ascend with `master.example.yaml` and `job.example.txt`. Save results under `applications/smoke` and render a PDF.”
3. Check that the master is unchanged, the output directory contains the requested artifacts, and verification status is accurate. If available, check actual PDF text/page count. Try without RenderCV and confirm YAML, report, and analysis are retained and no PDF is claimed. The local install test does not launch Codex.
