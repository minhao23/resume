# Morgan Vale — Kite Harbor Systems, Backend Engineer, Reliability

## Critical gaps

- **Work authorization without sponsorship: unknown.** A listed location of Singapore is not evidence of current authorization. Confirm with the candidate before treating this requirement as met.
- **Production Kubernetes operations: not evidenced.** A local Docker lab does not establish production Kubernetes experience. No Kubernetes claim was added.

## Candidate Match

**Partial, 63.89/100** (11.5 of 18 weighted points). This advisory assessment uses the entire synthetic master before drafting. API work, database tuning, and repeatable tests align with the role. The numerical tier does not resolve either critical gap; it is not an ATS score or eligibility decision.

| ID | Requirement | Status | Weight | Master evidence |
| --- | --- | --- | ---: | --- |
| `r_python_api` | Python REST APIs | Supported | 3 | `acc_returns_api` |
| `r_postgres` | PostgreSQL query tuning | Supported | 3 | `acc_refund_query` (staging measurement) |
| `r_kubernetes` | Production Kubernetes operations | Not evidenced | 3 | — |
| `r_authorization` | Current work authorization, no sponsorship | Unknown | 3 | — |
| `r_pytest` | pytest integration tests | Supported | 2 | `acc_returns_ci` |
| `r_redis` | Familiarity with Redis caching | Supported | 2 | `acc_redis_cache` (local lab only) |
| `r_ci` | Backend test CI on pull requests | Supported | 1 | `acc_returns_ci` |
| `r_on_call` | Production on-call and incident investigation | Partial | 1 | `acc_returns_triage` (staging logs and handoff only) |
| `r_team_context` | Team and service scope | Context, not scored | 0 | — |

## Resume Coverage

**80% (4 of 5 supported requirements).** The draft represents Python, REST API, PostgreSQL, pytest, and continuous integration. Redis is supported by the source but not represented. The partial on-call match and unresolved mandatory requirements do not count as covered.

## Evidence and omissions

- Kept work ascribed to the employer that documented it: returns APIs, latency, test CI, and staging triage at Marble Finch Labs; import retries and operator logs at Lantern Quay Cooperative. The 250 ms to 180 ms latency result is labeled as a staging test, not a production metric.
- Kept Queue Replay Lab for its local replay and failure diagnosis work. Its Docker evidence stays in the project, not in either employment record. See `analysis.json` for the exact entry and bullet pointers.
- Omitted Catalog Cache Lab and its supported Redis term to feature the more directly relevant reliability project. Omitted the timetable exporter, training videos, catalog-page work, and class archive as off-target for this draft. All remain in the master.
- Did not insert Kubernetes, work authorization, or production on-call experience. The truthful staging triage bullet remains without implying production ownership.

## Length and validation

**35 estimated visible lines**, below the soft 55–70 target. No filler was added and no page count is inferred. The fixture replay verifies structure, evidence IDs, parent associations, and report sections. The synthetic claims were manually compared to the master. This report captures the pre-render assessment; the later RenderCV invocation and PDF inspection are separate checks.

## Uncertainties

Confirm authorization and sponsorship needs directly. Ask for documented production Kubernetes and production on-call experience, if any. No such experience can be established from this master alone.
