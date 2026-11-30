# Enterprise implementation backlog

This backlog extends the tested portable profile at `d6d2ab0322`. The 20 entries track engineering outcomes. Existing foundations are described in each row. An entry closes when its acceptance evidence is attached to the implementing pull request. Upstream projects are references or optional adapters. The client starter continues to consist of text files.

| ID | Capability | Upstream references | Implementation | Acceptance | Depends on |
|---|---|---|---|---|---|
| 1 | Coding-worker sandbox | OpenShell, E2B, OpenHands | Named jobs isolated today. Add patch-producing disposable workers with reviewed paths, identity and image. | Block out-of-scope edits and produce an independently applicable patch. | 4 |
| 2 | Verifier sandbox | OpenShell, gh-aw | Existing verifier is host-run. Execute candidate tests in a separate disposable identity. | Verifier cannot change approval state or publish a merge. | 1, 4 |
| 3 | Typed tool broker | PydanticAI, gh-aw, Google AX | Extend named tools and receipts to argument schemas, limits and explicit denied outcomes. | Malformed calls never launch a process. Retrying the same request produces one side effect. | 4 |
| 4 | Scoped identities | Agent Mesh, Substrate | Bind issuer, audience, role, ticket, revision and expiry to managed dispatch. Keep controller credentials outside workers. | Revoked, expired and cross-ticket grants fail authorization. | — |
| 5 | Agent communication | AgentScope, Agensh, AG-UI | Extend commit-bound dependency handoffs with versioned assignment, clarification, cancellation and result messages. | Wrong recipients and stale revisions are rejected. Duplicate messages are harmless. | 4 |
| 6 | Recovery | Temporal, LangGraph, Orca | Extend local durable state with expiring leases, fencing and reconciliation of uncertain external results. | Kill and restart at three dispatch boundaries. Exactly one result is accepted. | 3, 5 |
| 7 | Resource-aware scheduling | Worktrunk, Sandcastle Agents, Task Master | Extend dependency waves with declared write roots and named resource locks. | Parallelize independent UI and API tickets. Serialize shared migrations and fixtures. | 5, 6 |
| 8 | Intent routing | OpenJev, Spec Kit, Superpowers | Promote the reference classifier into an evaluated intake contract. Preserve compound requests and abstain on permission ambiguity. | Review-only prompts create no worker. Ambiguous requests return a clarification. | 15 |
| 9 | Model routing | LiteLLM, Google AX | Extend role-based selection with tenant eligibility, region, context size, quality floor and transactional budget reservation. | No ineligible fallback. Concurrent requests cannot overspend a shared budget. | 4, 15, 16 |
| 10 | Role-specific context | Aider, Serena, Context Mode, RTK | Assemble rule, contract, symbols and tests within a measured budget. Offload large outputs by access-controlled reference. | Source references survive compaction and required acceptance evidence remains retrievable. | 11, 15 |
| 11 | Governed SDLC ontology | Auto Ontology, GraphRAG, Relate | Extend existing structural graph with governed concepts, aliases, owners, revisions and stale-edge handling. | Answer reviewed warehouse impact questions with sources. Retract a link after its source changes. | — |
| 12 | Document ingestion | Docling, Unstructured, RAG-Anything | Use an approved runner to convert BRDs, diagrams and design exports into permission-scoped records. | Every excerpt resolves to a page or frame. Conflicting rules reach their owner. | 4, 11 |
| 13 | Memory and skill governance | Substrate, Mem0, SkillOpt, SkillSpector | Add scoped promotion, evaluation, expiry, release history and rollback. | A project lesson cannot become an organization instruction without owner approval. | 4, 15, 18 |
| 14 | Full-stack evidence | Playwright, Insomnia, SQLFluff | Normalize UI, API, database and unit results into an independently issued revision-bound receipt. | Missing, skipped, empty and stale critical journeys block verified status. | 2 |
| 15 | Evaluation | DeepEval, Ragas, Cleanlab, Harness² | Build a labeled, versioned suite of real tasks with blinded acceptance and a fixed baseline. | Compare acceptance, escaped defects and cost per accepted task. Include abandoned runs. | — |
| 16 | Observability | Phoenix, Langfuse, AG-UI | Export redacted run, model, duration, stage and usage events to a client-owned sink. | Reconcile a request end to end. Distinguish measured usage, estimates and missing data. | 4 |
| 17 | Developer review UX | Plannotator, T3 Code, PR-Agent, Elephant–Goldfish | Show findings, evidence, pending decisions and revision changes within the normal PR or existing Thread UI. | Reviewer can explain and approve the exact candidate from one surface. | 5, 14 |
| 18 | Cross-organization packaging | TeamAI, gh-aw, ECC, Gitea | Extend portable export with signed releases, effective policy previews and upgrade and rollback verification. | A restricted client adopts and reverts through its forge without a workstation install. | — |
| 19 | Legacy modernization | Rea, Rust Anything, RepoAgent | Create an opt-in characterization workflow against approved source and synthetic fixtures. | Old and new implementations agree on critical cases. Intentional differences carry owner approval. | 10, 14 |
| 20 | Infrastructure adapters | Qdrant, Weaviate, vLLM, Ollama, LocalAI | Define retrieval and model adapter contracts. Qualify an existing client service against them before adding another backend. | A second client swaps backend without changing task intake or leaking artifacts across tenants. | 4, 9, 10 |

## Delivery sequence

1. Framework maintainers baseline the same warehouse task under ordinary prompting and Thread. Platform owners qualify the portable pack and approved identity boundary.
2. Runtime owners deliver task identity, full-worker isolation, the separate verifier and typed calls. Exercise cancellation, denial and host cleanup with harmless fixtures.
3. Orchestration owners implement message validation, replay handling, recovery and resource-aware scheduling.
4. Domain owners certify the glossary and source links. Retrieval owners ingest approved documents and measure context quality against the frozen task set.
5. Platform owners qualify telemetry, routing and budget reconciliation. Product owners promote skills only after evaluation.
6. QA and release owners bind trusted evidence to the PR and exercise upgrades and rollback. Validate one legacy parity fixture.
7. Pilot a second stack and organization. Record actual client entitlement, controls and outstanding exceptions.

Use duplicate dispatch confirmation as the shared vertical slice. Two attempts must result in exactly one stock debit and audit event. A second tenant must see no dispatch. The UI must retain the confirmed state after reload. Measure accepted behavior, operator interventions, elapsed time and total cost per accepted change.

[Architecture](architecture.md) · [All 171 repository decisions](repository-review.csv)
