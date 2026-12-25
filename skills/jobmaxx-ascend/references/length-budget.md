# Soft visible-line budget

Target **55–70 estimated visible lines**, not YAML source lines or guaranteed PDF pages. It is fine to come in under the minimum for a concise, truthful draft. Above the soft maximum, first remove low-relevance/redundant evidence, then tighten wording, while preserving critical truthful coverage. Treat `max_bullets_per_experience` (4) and `max_bullets_per_project` (3) as soft preferences, not deletion thresholds. Honor `section_priority` when it helps the reader; place the strongest supported material first.

With local tools, run `jobmaxxer-support estimate --tailored <path>`; final output validation also computes the estimate. Tune `ascend.target_lines` in [the effective config](outputs.md#configuration) or with conversational overrides. The estimator uses `wrap_columns: 88`, `bullet_indent: 4`, `section_gap: 1`, `entry_gap: 0` by default. It counts:

- Name, headline and combined contact text as separate header blocks.
- Each nonempty section heading and its spacing from the preceding block; optional spacing between entries.
- Visible entry text (e.g. role/employer/title together, a separate estimated date/location row, label/details together, plain text, publication titles/authors/venue), plus summaries and each highlight. Bullet/numbered text gets reduced wrap width.
- Wrapped text at the configured character width, splitting long words if necessary. Hard newlines separate blocks, blank text contributes zero, and simple Markdown markup/link destinations do not count as visible text.

The output object contains `estimated_lines`, `target_min`, `soft_max`, `status` (`below_target`, `within_target`, or `above_target`), and integer components `header_lines`, `heading_lines`, `entry_lines`, `highlight_lines`, and `spacing_lines`. If tools are unavailable, apply those same rough rules manually and label the result as a manual estimate. Font metrics, scripts with wider glyphs, template columns, photos, complex Markdown, custom entry fields, exact whitespace and themes vary. This is not a recreation of [RenderCV's input or layout rules](https://docs.rendercv.com/user_guide/yaml_input_structure/) and **does not render during `ascend`**. Report actual inspected pagination separately; do not automatically shrink typography or repeat tailoring to force a page count.
