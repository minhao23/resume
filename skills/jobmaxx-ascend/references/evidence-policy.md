# Evidence and truthful rewriting

## What counts as evidence

| Source | Preserve |
| --- | --- |
| Structured master YAML | Retain user-controlled IDs. Require unique accomplishment IDs; link each to its actual parent experience or project. Cite precise factual fields for evidence such as degree, dates, or a listed skill. |
| RenderCV master YAML | Extract entries and highlights from `cv` without rewriting the input. Identify each by source, section/entry position, and fingerprint. Preserve its parent and the original text. |
| Markdown/text | Identify the source and bullet or source span; retain a short supporting quotation. Do not assign an employer, role, date, or proficiency if the text does not establish it. |

Use the deterministic normalizer if available. For legacy sources, derive source-local IDs from the source path or attachment label, the section/entry position or span, and a fingerprint of the source text. Mark these as **derived** and not stable across all edits. If the host cannot compute a hash, use traceable spans and labeled provisional references rather than pretending to have produced deterministic IDs. Do not cite job text as candidate evidence. A skills list can support a listed skill, not its use in a specific role, degree of expertise, or years of experience.

## Audit each selected claim

1. Record the selected entry/bullet, source ID or precise field/span, and its parent before rewriting. For compound claims, account for every factual part; don't combine unrelated facts into a new association.
2. Compare the final wording to source evidence in context. Preserve exact employer, job title, dates, metric values and units, explicitly named technologies, scope, and attribution when retained. Shorten wording or omit nonessential details; do not broaden what the evidence says.
3. Check for strengthened claims: assisting is not leading, prototyping is not operating in production, and a technology mention is not scale, ownership, proficiency, or certification. For example, evidence of Docker can be transferable to a Kubernetes requirement; it does not justify adding Kubernetes to the resume.
4. If evidence is ambiguous or contradictory, ask for clarification when material. Only use a newly confirmed fact if it can be traced to approved evidence for this run; otherwise omit it and record the uncertainty. Never persist newly asserted facts to the master automatically. Preserve critical unknowns in the report, even if no clarification is available.
5. Keep provenance and any supported-but-omitted evidence in the analysis/report. Run structural checks when possible, but perform this semantic audit separately: valid IDs and text similarity do not prove factual fidelity. For revisions, repeat the audit on changed claims and update their provenance; leave source files unchanged.
