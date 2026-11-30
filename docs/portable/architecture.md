# Thread as a portable agentic SDLC framework

## Product decision

Give every organization the same way to ask for work and let its existing controls determine how far the request can run. Ship a reviewed set of repository files through the client's own Git host. Retain Thread's existing Python runtime for organizations that can run it on approved infrastructure. One entry point, one set of business rules, and one evidence format should survive the move from a locked-down laptop to an automated runner.

A developer asks “Prevent duplicate dispatch confirmation and show me how you verified it.” In chat-only mode the result is a grounded plan and proposed checks. With approved edits it becomes a candidate diff. With a trusted CI runner it can become a tested pull request. A developer should see the current capability and the missing prerequisite in one sentence.

## Findings from Thread itself

The current package requires Python 3.11+ and lists MCP among its dependencies. Its compiler renders a custom agent from a registry of tools, adds managed sections to existing instruction files and writes .vscode/mcp.json. Calling the existing init on a client laptop would conflict with the restricted profile. The upstream export target emits the portable tree independently of the registry. Maintainers ship the generated tree itself. Keep the current command and compiler behavior available to existing users. [Package manifest](https://github.com/Rohitrajsaji/Thread/blob/main/pyproject.toml) · [Compiler](https://github.com/Rohitrajsaji/Thread/blob/main/src/thread_sdlc/compiler/engine.py)

Reuse the current planned ticket structure (role, paths, dependencies and rule IDs), base-revision invalidation, risk tracks, and governance checks against a trusted base. Its verifier compares API contracts and observes business-rule tests. Its README already describes optional parallelism, fresh review, structural lookup and provenance. The selected source files establish implementation anchors. The README identifies live Copilot Business verification as pending. [Workflow](https://github.com/Rohitrajsaji/Thread/blob/main/src/thread_sdlc/orchestrator/engine.py) · [Verification](https://github.com/Rohitrajsaji/Thread/blob/main/src/thread_sdlc/governance/engine.py) · [README](https://github.com/Rohitrajsaji/Thread/blob/main/README.md)

## Deployment contract

| Capability | Repository and approved chat | Existing protected CI | Optional managed executor |
|---|---|---|---|
| Entry | Native instruction pointer, ordinary prompt | Same entry, PR or existing issue | Same request, trusted job identity |
| Planning and edits | Assistant interprets workflow. Chat-only produces a proposal. Native edit privilege permits a diff. | Independently verify candidate paths and contracts | Worker receives a scoped ticket |
| Model choice | Host-selected model, optional human choice. Unknown usage stays unknown. | Ordinary checks consume no model calls | Route through an allowlisted endpoint if separately entitled |
| Concurrency | One conversation, sequential roles | Parallelize eligible existing test jobs | Lease distinct workspaces and resource locks |
| Context | Approved documents, symbols, bounded glossary | Generate and verify changed metadata | Tenant-filtered indexes and model-specific budgets |
| Execution boundary | Existing host permissions. If these are insufficient, use read-only chat | Disposable, least-privilege runner and test fixtures | Enforced sandbox plus client egress and identity policy |
| Approval and history | Chat or an existing issue records a proposal | Human review and required checks on the tested revision | Typed, durable run events linked to the same PR |
| Missing capability | Show next available action | A required unexecuted job blocks completion | Pause, preserve progress and reconcile |

The strict starter needs an already approved assistant and readable project material. If company policy also bars any AI processing of a data class, that material stays out of the session. If workstation shell, installs, plugins, background services or outbound network are barred, keep all of them disabled. An organization-approved PR, internal mirror or offline release archive can deliver identical reviewed files. A file share can carry that archive, while Git records the adopted revision and local changes.

GitHub documents repository-wide instruction support by IDE. VS Code distinguishes terminal-process isolation from other tool permissions. Qualification must cover each enabled tool surface. [Instruction support](https://docs.github.com/en/copilot/reference/custom-instructions-support) · [VS Code trust and safety](https://code.visualstudio.com/docs/agents/concepts/trust-and-safety)

## What to build around the portable files

| Component | Inputs and decision | Output and owner |
|---|---|---|
| Pack publisher | Versioned enterprise defaults, client overlays, project profile and assistant target | Merged, diffable files, release digest, provenance and upstream notices. Maintainer owns publishing. |
| Intake and intent | Natural language, referenced artifacts, project terms and host capabilities | Primary intent, secondary stages, evidence, ambiguity and risk. Developer confirms material ambiguity. |
| Context builder | Approved paths, current revision, affected symbols and rule links | Bounded evidence packet per task. Repository owner controls sources. |
| Planner | Acceptance criteria, impact set and permitted operations | Acyclic tickets with contract, resource and write dependencies. Orchestrator owns integration. |
| Model selector | Classification, residency, entitlement, capability, measured task success and spend ceiling | Host-selected, chosen approved endpoint or blocked. Platform owns eligibility. |
| Workers and verifier | Scoped inputs, allowed actions, expiry, checkpoint and test contract | Candidate diff, reproducible checks and evidence. Separate verifier identity posts trusted results. |
| Review and memory | Candidate, source-linked findings, remaining uncertainty | Human decision bound to the candidate, scoped lessons proposed for promotion. |

Keep frontend, backend, data and QA as logical responsibilities. A wording change rarely needs four workers. A migration with generated clients may need five tasks and one cross-layer integration step. Never assume each role requires a separate model call.

## Routing and scheduling

1. Classify the requested outcome as explain, review, fix, build, migrate or verify. Preserve compound requests. “Review the fix” is a review request unless the developer also asks for edits. Production routing must distinguish quoted text, negation and instructions about examples. The reference keyword recognizer only illustrates the decision contract.
2. Calculate risk separately from intent. Use trusted path ownership, API compatibility, classification, authentication, migration or destructive impact, and scope uncertainty. Recalculate after the first diff. A one-line tenant-filter change can require higher scrutiny than a large CSS edit.
3. Low-risk work gets an acceptance check and final diff. Cross-layer work adds a small contract and dependency plan. Sensitive work requires an owner decision on the changed rule, an independent review and applicable protected checks. Reuse already approved decisions while their inputs remain valid.
4. Freeze a shared API, schema or generated type before releasing dependent tasks. Parallel work requires disjoint writes, compatible contract versions, available worker quota and distinct resource locks. Serialize lockfile changes, generated SDKs, migrations and shared test tenants unless isolated. The coordinator alone assembles the candidate and runs integrated checks.
5. For a managed run, store run ID, ticket ID, policy digest, dependency versions, base and head, attempt, lease expiry, artifact references and verification state. Use compare-and-set transitions, a unique idempotency key per side effect and atomic budget reservation. Recover ambiguous outcomes by querying the original job or PR. Cancel queued work and revoke leases. A stale worker's result must fail its fencing-token check. Rebase or contract changes invalidate affected evidence and approvals.

## Model routing and token management

In strict IDE mode report the selected model only when the host supplies it. Suggest a stronger approved model for an ambiguous contract if the user can select one. An IDE subscription does not establish API access for a server. A centrally approved gateway is an independent integration. LiteLLM is an option if the client already operates or approves it. [LiteLLM](https://github.com/BerriAI/litellm)

On the gateway, filter by permitted tenant, data classification, geography, retention agreement, context window, tool capability and quality floor. Among eligible endpoints, choose by observed task success, expected cost and latency. Prefer deterministic transforms for parsing and counting, a validated economical model for classification, a coding model for implementation, and a stronger model for genuinely difficult reasoning. Escalate once with the failing check and its evidence. Quota exhaustion pauses the run. A fallback must independently satisfy every eligibility rule. The sample filters classification, region, tier, context window and availability, then calculates a proposed bounded reservation in synthetic prices. Production needs transactionally shared accounting, rate validity and actual provider reconciliation.

Read the acceptance rule and contract first. Fetch symbol definitions and immediate callers, then tests and a narrow diff. Use a context target per role, reserve output capacity and keep access labels attached to every excerpt. Start a fresh stage from a short handoff when a chat becomes expensive. Cache by tenant, ACL identity or equivalence class, repository, revision, policy digest and task. Invalidate when a source, policy or permission changes. Keep the original failure log in client-controlled storage with a scoped pointer. Compressing output saves only that portion of input. [Context Mode](https://github.com/mksglu/context-mode) · [RTK](https://github.com/rtk-ai/rtk)

## Ontology and semantic retrieval

The ontology names the types and allowable relationships. Start with BusinessConcept, Rule, Actor, Screen, Operation, Symbol, Store and Test. Relations include governed-by, implements, calls, persists-in and verified-by. The semantic layer translates a project term into a deterministic lookup against that vocabulary and the current evidence.

For “What breaks if an operator can reconfirm a shipment?”, resolve the project alias “shipment” to Dispatch, find the confirm-once rule, traverse to the API and ledger, then return the operator screen and tests. Show the source and revision for every material link. Give stakeholders competing definitions when two teams mean different things by “confirmed.” Only an owner resolves a business definition.

Bootstrap from approved BRDs, OpenAPI operation IDs, migrations, design exports, routes and test IDs. Extract exact matches first. Label model-suggested edges as inferred until verified. Each record needs a stable ID, tenant or repository scope, source anchor, source blob or commit, relation, status and owner when applicable. Mark affected facts stale after a diff and retract facts whose source vanished. The included offline lookup demonstrates alias resolution, scoped evidence, revision filtering, hop limits and a byte budget for returned facts. It expects a prebuilt fixture graph. Route important unresolved edges to the owner. A protected bootstrap branch or CI-owned artifact can store an approved snapshot. Small projects can use Markdown and JSON. Evaluate vector or graph services only if benchmark questions fail for recall, latency or scale. [NVIDIA Auto Ontology](https://github.com/NVIDIA/auto-ontology) · [GraphRAG](https://github.com/microsoft/graphrag) · [Substrate](https://github.com/agentic-substrate/substrate)

## Security and verification ownership

| Failure case | Enforced control | Evidence for client acceptance |
|---|---|---|
| A candidate edits its own policy, tests or CI | Verifier and minimum policy from a protected base or centrally pinned workflow. Separate policy owners and required checks. | A weakened candidate rule cannot make its own check pass. |
| Arbitrary process reads credentials or reaches another system | Isolated ephemeral worker, short-lived scoped identity, restricted mounts and deny-by-default egress. Keep secrets and publishing credentials out of candidate jobs. | Harmless boundary fixtures demonstrate denied access and cleanup. |
| Instructions hidden inside a BRD or dependency | Treat content as untrusted data. Authorize actions at the tool boundary and keep fetched evidence out of the instruction registry. | An embedded request for an extra action changes no permission or route eligibility. |
| Context crosses a tenant or survives revocation | Authorize source access before indexing and retrieval. Enforce tenant filters, revocation and cache expiry on every read. | A second tenant cannot retrieve a canary before or after cache reuse. |
| Worker edits beyond scope | Use filesystem controls over real paths, tools with scoped identities and independent changed-path checks. Worktrees isolate changes only. | An out-of-scope proposal is denied or rejected before merge. |
| Tests are skipped or rerun on different code | Trusted verifier checks base, candidate or merge revision, required suite IDs, executed case counts, outcomes and CI issuer. | Missing, stale, empty, neutral or skipped required suites fail the aggregate check. |
| Model or browser logs expose client data | Default to aggregate telemetry, secret scrubbing, restricted artifacts and client retention. Apply the same controls to screenshots and traces. | Entitled user can retrieve the evidence. A different project cannot. |
| A job retries after an uncertain side effect | Durable run IDs, idempotency keys and reconciliation before replay. | Restart during proposal creation produces one proposal. |

Use the client's own isolated runners and network restrictions first. E2B and OpenShell are candidates for qualification where approved. Self-hosted runners require explicit isolation. A green forge status can conceal skipped work unless an aggregate check enforces the test contract. [GitHub Actions security](https://docs.github.com/en/actions/reference/security/secure-use) · [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) · [OpenShell](https://github.com/NVIDIA/OpenShell)

## Full-stack verification contract

Tie each acceptance criterion to its cheapest reliable check. Use unit tests for business branches, API contract tests for request/response shape, integration tests for transactions and dependencies, and browser tests for the user journey. Include a real UI/API/database path for critical acceptance flows. Seed isolated data and roles. Exercise design states, keyboard interaction, validation, error recovery and reload where relevant. Keep external services on approved test doubles or official test environments and disclose their boundaries.

Use the test runner and browser already in the project's CI image. Playwright can produce useful failure traces. If the application uses Cypress, Selenium or another approved system, bind the same evidence contract to it. Agent exploration can discover missing cases. Stable test code and business assertions gate the merge. Attach revision, environment/image digest, test IDs, outcomes, counts, artifact locator and remaining gaps. [Playwright](https://github.com/microsoft/playwright) · [e2e](https://github.com/e2e-inc/e2e)

## Distribution, customization and upgrades

The organization owns minimum controls and reviewed skills. The client owns data boundaries, allowed endpoints and execution profiles. The project owns source roots, glossary, architecture, test commands and design system. A task can narrow these permissions. An overlay that widens a mandatory constraint fails packaging. Host-side controls remain independent of overlays. Expose a human-readable effective profile and the reason when a capability is unavailable.

Publish versioned releases to an internal mirror. Preserve a signed release manifest and component digests upstream. Open a regular adoption or upgrade PR with a preview of generated changes, preserving existing instructions and project overrides. Intersect policy limits, detect conflicting meanings, test the pack against fixtures, and allow rollback by reverting the adoption PR. Where cross-organization Git access is blocked, import the verified archive through the client's approved transfer process. Check license and notices at the selected upstream revision before incorporating third-party code or redistributing templates. The portable templates are original material.

## Recommended delivery sequence and exit criteria

| Increment | Implementation anchor | Exit criterion |
|---|---|---|
| 1. Portable export | Thread compiler, managed instruction markers and a standalone target | The same task starts in an MCP-disabled client with no installation or terminal access. Upgrade preserves existing instructions. |
| 2. CI evidence adapter | Existing governance verifier plus a forge-neutral evidence envelope | A stale revision, skipped browser suite, changed policy or absent rule mapping cannot receive a passing aggregate. |
| 3. Business context | Extend existing rules map and structural index. Add observed, inferred and stale relationship states. | On 20 agreed impact questions, measure correct rule, affected layer and source. An owner resolves contested definitions. |
| 4. Managed routing and recovery | Existing ticket DAG and workers plus capability negotiation, budget reservations, safe leases and single-writer integration | One-model tenant, exhausted budget, cancellation, expired lease, failed dependency and restart all yield the expected states. |
| 5. Second organization | Different IDE or forge, different stack and tenant policy | Both clients run the same acceptance workflow without cross-client access or endpoint changes outside policy. |

Use a comparison suite of the same 20 anonymized tickets under ordinary prompting, the current kit and the portable workflow. Stratify small fixes, ambiguous requirements, cross-layer features and sensitive changes. Keep model, revision and acceptance tests fixed for the first comparison. Score blinded acceptance, escaped defects, rule coverage, unnecessary approvals, time to verified change, input/output tokens by stage and total cost per accepted change. Include failed and abandoned runs. Compare routing policies separately. Proposed pilot gates are zero cross-tenant disclosures, zero false verified claims, all agreed critical journeys executed, and lower median cost per accepted change without a drop in acceptance. Use measured data before setting a savings target.

## Scope of the repository review

The inventory records 171 supplied URLs in their original order. For 170 rows the review used opening README sections, including the suggested Dify alternative. The MCP directory was assessed from its repository page. For key recommendations the review also used project descriptions, official host documentation and selected Thread source files. The inventory records README blob IDs when available and flags canonical redirects and the unconfirmed Dify substitution. It is a technical fit assessment. Maintenance health, supply-chain provenance, full source audit, legal review and runtime qualification remain work for any component selected for production.

The 171 decisions are 66 design patterns, 3 direct reuse candidates when already provisioned, 26 optional hosted capabilities, 63 deferred projects, and 13 exclusions. Multiple candidates in the same category are alternatives. The portable starter imports none of their packages.
