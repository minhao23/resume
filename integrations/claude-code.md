# Claude Code

Run one of these from the Jobmaxxer checkout with Python 3:

```bash
python3 scripts/install_skill.py claude-code --project /path/to/your/project
# Or install for your account:
python3 scripts/install_skill.py claude-code --user
```

The project install copies the canonical skill to `.claude/skills/jobmaxx-ascend/` under the selected project. The user install copies it to `~/.claude/skills/jobmaxx-ascend/` using Claude Code's default configuration directory. For a custom `CLAUDE_CONFIG_DIR`, use the configured `skills/` directory as described in [Claude Code skills](https://code.claude.com/docs/en/skills). The installer does not replace existing files. To update, inspect and move the old skill outside the discovery folders, then reinstall. This local install does not use Claude's Skills API.

The installer does not install dependencies. Optionally install deterministic helpers with `python -m pip install .` from the Jobmaxxer checkout in a permitted Python 3.12+ environment. For PDF output, install the version in the [RenderCV reference](../skills/jobmaxx-ascend/references/rendercv.md) in that environment and make `rendercv` available to the session. Keep the session's filesystem, terminal, and network permissions scoped to the requested task. If public job retrieval is disallowed or fails, supply a local copy; use the [canonical skill](../skills/jobmaxx-ascend/SKILL.md) for all tailoring decisions.

**Manual smoke test:**

1. Start Claude Code in the target project, with permission to read the synthetic master/job text and write to a new application directory. Type `/jobmaxx-ascend` to invoke the skill.
2. Ask it to tailor `master.example.yaml` against `job.example.txt`, save under `applications/smoke`, and render a PDF. Confirm that the untouched master and generated artifacts are in separate paths and that the report and analysis include evidence IDs and gaps.
3. With RenderCV available, confirm an actual PDF and accurately reported inspection status. Without RenderCV, confirm the core artifacts still appear and there is a clear PDF skip message. The local install test does not launch Claude Code.
