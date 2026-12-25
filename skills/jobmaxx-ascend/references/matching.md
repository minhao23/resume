# Candidate Match and Resume Coverage

## Requirement table

Deduplicate repeated requirements and semantic synonyms before scoring. Preserve distinctions in seniority, scope, credentials, years, location, and work authorization; don't infer eligibility from a location or years from an undated project. Split genuine distinct criteria when that makes evidence and gaps clearer. Use concise requirements grounded in the posting; a keyword's frequency is not a weight.

| Category | Meaning | Default weight |
| --- | --- | ---: |
| `mandatory` | Explicit requirement or eligibility criterion | 3 |
| `preferred` | Advantage, not a stated minimum | 2 |
| `responsibility` | Work the role actually performs | 1 |
| `context` | Background not appropriate for scoring | 0 |

Mark explicitly consequential mandatory criteria `critical`. Assign one status using the **whole master**, independent of how the final resume is drafted:

| Status | Meaning | Default credit |
| --- | --- | ---: |
| `supported` | Clear direct evidence for the scope claimed | 1 |
| `partial` | Related or transferable evidence; explain the gap | 0.5 |
| `not_evidenced` | No supporting evidence in these inputs, not proof of absence | 0 |
| `unknown` | Materially ambiguous or requires confirmation | 0 |

Link direct or partial matches to master evidence IDs and explain why each applies. For `unknown`, record ambiguity and any evidence that illuminates it, without treating it as confirmation. See [the assessment format](outputs.md#structured-assessment). A posting is never evidence of candidate qualifications. A technology mention does not establish years, ownership, production scale, leadership or expertise.

## Candidate Match

Compute `100 × sum(weight × credit) / sum(weight)` over non-context requirements with positive configured weights. If there are none, return `null` score and `unscorable` tier; don't award 100. The default tiers are `strong` at 80+, `partial` at 50+, otherwise `weak` (compare before rounding to two decimal places). State concrete reasons and unknowns. Warn prominently when a critical mandatory requirement is not fully supported, even with a strong numeric score or unscorable table. Default weights, partial credit, and thresholds can be overridden in the versioned config; do not derive them from the draft. This is an advisory fit heuristic, not an employer ATS score, eligibility determination, or hiring probability.

## Resume Coverage

Measure the percentage of **supported non-context requirements** represented by at least one evidence-linked target in the tailored YAML, regardless of each requirement's fit weight. For each claimed represented requirement, its provenance row must cite at least one of the evidence IDs supporting that requirement. If there are no supported non-context requirements, use `null` rather than 0 or 100. Explain omissions with reasons; don't add keywords unsupported by the evidence to improve coverage.

The terminology inventory is separate: the helper looks for configured requirement keywords in the relevant, evidence-linked visible text, case-insensitively with word boundaries. A truthful paraphrase can represent a requirement without repeating a keyword. Disclose omissions and why; don't treat literal occurrence (or its absence) as proof of semantic support. For instruction-only use, establish the same full-master table and evidence-linked coverage before summarizing it manually.
