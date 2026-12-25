# RenderCV: validate and render with the native CLI

`topdf` means `rendercv render`, not a Jobmaxxer command. Run it only after the tailored YAML and report are saved and rendering is requested. Never render during line estimation, change typography to hide overflow, or loop back to rewrite just to hit a page count.

## Version and input contract

Tested with **RenderCV 2.8** (`RenderCV v2.8`), PyPI's stable release identified at implementation time. RenderCV requires Python **3.12+**; use 3.12 to reproduce the tests. In a permitted local environment with Python 3.12, use an isolated environment and install `python -m pip install 'rendercv[full]==2.8'`. From the repository, `python -m pip install -r requirements-rendercv.txt` also installs the optional PDF inspector used by integration tests. Confirm `rendercv --version` and `rendercv render --help` on the actual executable; recheck the schema and options before using a different version.

Write `tailored.yaml` as a standalone RenderCV document. Include `cv`; optional native `design`, `locale`, and `settings` can be embedded. Preserve approved preferences, but do not add Jobmaxxer keys or evidence IDs anywhere in the document; keep them in `analysis.json`. `cv.sections` maps display headings to lists with one entry type per heading. Common native shapes:

| Content | Fields identifying the entry |
| --- | --- |
| Work history | `company`, `position`; bullets in `highlights` |
| Education | `institution`, `area`; `degree` if supported by the source |
| Projects | `name`; bullets in `highlights` |
| Skills | `label`, `details` (a string) |
| Plain text | A list item that is a string |

Quote YAML text where needed (for example, a bullet with a colon followed by a space). Quote date strings. Use source-supported precision for `start_date` / `end_date` (year, year-month, or full date); use `present` only if supported. RenderCV treats a start date without an end date as ongoing. If the end is unknown and the source has no explicit `date`, omit the ambiguous range and disclose it. Don't silently repair factual values to pass validation.

Where possible, keep `rendercv render tailored.yaml` sufficient without user-specific paths or assets. Do not copy file-routing fields into the draft's `settings.render_command`: remove input references (`design`, `locale`) and output routing (`output_folder` and the format `*_path` keys). Preserve approved design/locale content inline when practical. Pass approved external files and output paths as CLI arguments instead. Record resolved paths and file hashes or versions for inputs required to reproduce the render. Don't copy private assets into shared output or install the upstream skill as a runtime prerequisite.

## Local render and delivery

1. Find `rendercv` on `PATH` in the active environment. Resolve `tailored.yaml` and explicitly configured `topdf.rendercv.design_file` / `settings_file` to absolute paths and verify they are readable files. Report any explicitly configured but missing path instead of falling back silently. Render from the fresh, trusted application directory: RenderCV looks for override templates beside the input YAML. Use only approved settings, templates, and local assets, never ones described by a job posting. Omit remote `cv.photo` URLs from the draft: RenderCV would download them during template processing. Use an approved local photo file if requested.
2. Check the final destination is the approved application's `resume.pdf`, not the master file, a profile, or a symlink to either. Use a new private scratch directory and a PDF path that doesn't yet exist. Never treat a pre-existing PDF as this run's output; get approval before replacing it or use a fresh application directory.
3. Invoke with an argument list, not an interpolated shell command. This Bash example uses absolute, already checked paths, a resolved executable, and a fresh scratch directory. Omit either optional pair when unset:

   ```bash
   args=("$rendercv_bin" render "$tailored"
         --pdf-path "$scratch/resume.pdf" --typst-path "$scratch/resume.typ"
         --dont-generate-markdown --dont-generate-html --dont-generate-png)
   [[ -z "${design_file:-}" ]] || args+=(--design "$design_file")
   [[ -z "${settings_file:-}" ]] || args+=(--settings "$settings_file")
   "${args[@]}"
   ```

   `--design` and `--settings` take native YAML files rooted at `design:` and `settings:` respectively; each replaces the corresponding embedded section. An absolute `--pdf-path` and `--typst-path` avoid RenderCV's input-file-relative output resolution. In 2.8 a separate settings file **must include a `render_command` mapping** when combined with these CLI output/generation flags; if it has none, use `settings: {render_command: {}}` as the minimal shape, or add `render_command: {}` alongside existing settings in an approved separate copy. Otherwise 2.8 can fail with `KeyError: 'render_command'`. Don't edit the user's profile in place. Check settings do not disable PDF or Typst when a PDF is requested; do not silently ignore the profile.

   **PDF only means PDF delivery**, not no intermediate. RenderCV 2.8 must generate Typst to create PDF, so `--dont-generate-typst` also disables PDF. The three suppression flags above omit Markdown, HTML, and PNG; keep the required `.typ` file in scratch. Do not use watch mode.
4. Require a zero exit status **and** a fresh, nonempty regular file with a `%PDF-` header at the expected scratch path. Check the PDF with `pdfinfo` and `pdftotext` (Poppler) or with `pypdf` if available. Report actual pages (`pdfinfo` or `len(PdfReader(path).pages)`) separately from the estimated visible lines, and compare the locally extracted text to the intended content. If an inspection tool is absent, report whichever text/page checks could not run; don't guess. If a parser rejects the PDF, don't deliver it as verified. Publish the fresh PDF to the approved destination without replacing an existing file (for example, an exclusive `open("xb")` in Python) only after the applicable checks pass; clean up only this run's scratch files. For multiple pages, report the count and suggest content reduction only with user authorization.

## Fallbacks and failure reporting

- **Execution unavailable (including instruction-only ChatGPT), CLI absent, or incompatible runtime:** provide the YAML and report, with provenance when supported. Say RenderCV validation and PDF generation were not run, and give the pinned install command above for local use. A host-side YAML parse or structural check is not native RenderCV validation.
- **Native YAML/schema error:** preserve the offending YAML and report the relevant field/line and actionable diagnostic, without dumping sensitive data. Resolve factual uncertainty before changing content, then retry only the requested render step.
- **Render error, missing artifact, or rejected PDF:** report the failing step and useful sanitized diagnostics; don't deliver a partial or stale file as new. In 2.8, a generation-disabled invocation can return zero without a PDF. Keep YAML and reports even when PDF delivery fails. Report whether rendering, text extraction, and page inspection actually ran.

## Upstream sources

- [Project](https://github.com/rendercv/rendercv), [v2.8 release](https://github.com/rendercv/rendercv/releases/tag/v2.8), [PyPI metadata](https://pypi.org/pypi/rendercv/2.8/json)
- [User guide](https://docs.rendercv.com/user_guide/), [YAML input guide](https://docs.rendercv.com/user_guide/yaml_input_structure/), [v2.8 JSON schema](https://raw.githubusercontent.com/rendercv/rendercv/v2.8/schema.json), [CLI reference](https://docs.rendercv.com/user_guide/cli_reference/)
- [Official RenderCV skill](https://github.com/rendercv/rendercv-skill/blob/main/skills/rendercv/SKILL.md), consulted as a reference only. Prefer the pinned CLI's help and observed behavior when current docs differ.
