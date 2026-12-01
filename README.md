# Thread (`thread-sdlc`)

Thread is a standalone agentic SDLC framework. Developers describe a change in their approved assistant. Thread connects business terms to acceptance rules, coordinates implementation, and presents evidence for human review. The portable profile runs through repository instructions. The managed profile adds persistent orchestration, worker handoffs and review gates.

### Run the engine from Codex, Claude Code, Cursor or Copilot

Install the Python CLI on an approved runner, open the application checkout with a committed base branch, then run:

```sh
thread flow init --dry-run
thread flow init
```

Review the generated .thread configuration and assistant instructions, commit them, and open the checkout in your approved assistant with terminal access. Ask it to start a managed Thread run and deliver your feature. The assistant can invoke `thread flow start`, `status`, `plan`, `checkpoint`, `dispatch`, `verify` and `complete`. Keep the returned thread ID for resumption. Use `thread ui` for human review. Re-run `thread flow init` when refreshing this profile. It preserves existing project configuration. Shell integration requires an installed runtime and does not generate an MCP server configuration.

New shell-based installations default to the host adapter. In an existing project, set `adapter: host` in .thread/config.yaml and commit the configuration before starting the run. After the ticket plan and required approvals, run `thread flow assignment THREAD_ID TICKET_ID` to obtain the approved paths and exact base SHA. For local authoring, create a separate checkout with `git worktree add -b feature/TICKET_ID ../work-TICKET_ID BASE_SHA`. On restricted systems use a separately isolated authoring runner. Have the assistant author one commit in a separate checkout or worktree on the exact prerequisite commit. Keep the controller checkout on the approved base. Use explicit repository-relative file paths in the ticket. Import the candidate with `thread flow submit THREAD_ID TICKET_ID FULL_COMMIT_SHA`. The commit must be available in the controller repository. Thread checks parentage, allowed paths and file types and records a new assignment commit for verification and review. Upstream assistant usage is billed by its host. Configure client-side quotas separately. Use an approved isolated authoring environment with no controller credentials. This mode supports regular file changes and leaves human approval in the review service.

For automatic Copilot dispatch, the interactive assistant is the controller client. Dispatched coding workers use the repository's existing Copilot adapter and entitlement. Run the controller and workers only on an approved host with appropriate isolation. Files alone cannot enforce process isolation or separate operator credentials.

### Evaluate the agent's proposed verification plan

A managed runner can score a plan before dispatch with `thread evaluate-plan "Explain stock reservations" plan.json --revision APPROVED_SHA --repo PATH`. Supply the agent's proposed JSON object mapping rule IDs to lists of test IDs. Thread reports omitted or unexpected rules and incorrect test links. A passing score establishes agreement with the reviewed mapping. Executing those tests still requires CI.

### Follow one change from request to evidence

Ask “Prevent a shipment from being confirmed twice.” The warehouse example maps *shipment* to the Dispatch concept, follows two business rules and selects three checks: concurrent requests, tenant boundaries and the browser reload journey. CI evaluates the vocabulary lookup, runs the mapped checks against the fixture and retains a JUnit report. This demonstrates retrieval and application behavior. Live agent planning and implementation quality require separate evaluations.

In a managed project with a committed `.thread/rules-map.yaml`, run `thread impact "Explain stock reservations" --repo PATH` to see the source revision, concepts, rules and expected tests. The [inventory map](examples/inventory-app/.thread/rules-map.yaml) shows how to register a project's terms. In a restricted IDE the developer can ask the same question directly in chat and the portable workflow reads the approved map.

## Use Thread on a restricted client laptop

Adopt the [portable starter](src/thread_sdlc/compiler/templates/portable) through a normal pull request. It contains repository instructions and a JSON project profile. The export includes `CLAUDE.md`, `.cursor/rules/thread.mdc`, `AGENTS.md` and `.github/copilot-instructions.md`. For an existing app, ask Thread to trace one critical journey, inspect existing E2E coverage and propose the missing check using the project's test fixtures and CI. A developer opens the project in the approved assistant and asks for work in ordinary language. Start with “Show me the business rule, API operation and test that govern dispatch confirmation.”

From the maintainer’s machine, export into a staging directory or directly into a checkout:

```sh
thread export --repo ./client-checkout --dry-run
thread export --repo ./client-checkout
thread export --repo ./client-checkout --check
```

A client with no CLI can import the reviewed files through its Git host. When copying by hand, merge the marked sections into existing instruction files. Review `.thread/portable/project.json` to register permitted source roots, data classification and existing CI jobs. It starts in planning mode. Later exports preserve this project-owned file and text outside the managed Markdown sections.

The portable workflow uses the host’s model and permissions. Existing CI can verify proposed changes and return evidence for the tested revision. Export creates no MCP configuration, executable hooks or CI jobs. Use `thread export` for portable upgrades. Existing runtime installations continue to use `thread init` and `thread compile`. Export into a clean staging directory when preparing a restricted distribution from a runtime-enabled project.

[Architecture and rollout](docs/portable/architecture.md) · [Repository review](docs/portable/repository-review.csv) · [Routing, context and warehouse test pilot](benchmarks/portable_sdlc)

## Install the CLI

Thread requires Python 3.11 or later. Install directly from GitHub with pip or uv.

```bash
python -m pip install "git+https://github.com/Rohitrajsaji/Thread.git"
# Or install the CLI in an isolated uv tool environment.
uv tool install "git+https://github.com/Rohitrajsaji/Thread.git"
```

If you have a release wheel URL, install that artifact directly.

```bash
python -m pip install "<wheel-url>"
```

After building the wheel locally, install it from `dist/`.

```bash
python -m pip install ./dist/thread_sdlc-0.1.0-py3-none-any.whl
thread --help
thread doctor
```

## Develop locally

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/thread --help
.venv/bin/thread doctor --spike
```

### Optional Copilot SDK

To probe or run the live GitHub Copilot SDK adapter:

```bash
uv pip install --python .venv/bin/python -e ".[copilot]"
```

## Architecture

- **Canonical Repository Core (`.thread/`)**: `config.yaml`, `policy.yaml`, `scope.yaml`, `rules-map.yaml`, `constitution.md`
- **Durable Local State (`.thread-state/`)**: SQLite WAL database (`thread.db`), isolated worktrees (`.thread-state/worktrees/<ticket_id>`), and pre-storage secret-redacted logs (`.thread-state/redacted-logs/`)
- **Worker Adapters & Permissions**: `CopilotSdkAdapter`, `CopilotCliSubprocessAdapter`, and `MockWorkerAdapter` with fail-closed `RolePolicy` pre-write scope checks (`reviewer_readonly`, path/shell containment) and zero-retry `PausedQuota` handling

## Managed worker tools and handoffs

A completed dependency hands its ticket ID and immutable result commit to each dependent worker. Workers also receive a bounded list of the acceptance test IDs mapped to their ticket at the approved base revision. Existing scope checks, review gates and credit limits still apply.

The trusted controller can run `thread tool THREAD_ID TICKET_ID NAME --repo PATH` after a ticket completes. Set named tools in the protected base revision of `.thread/policy.yaml`. The controller derives the role and input revision from its own ticket records. The caller supplies only a tool name. Configure the optional role-to-model mapping here as well.

```yaml
models_by_role:
  backend: client-approved-coding-model
sandbox_tools:
  check-api:
    roles: [backend]
    image: registry.example.test/qa/python@sha256:<replace-with-64-hex-digest>
    inputs: [app, tests]
    argv: [/usr/local/bin/python, -m, pytest, -q, tests]
    timeout_seconds: 60
```

Provision the image on a dedicated rootless Linux Podman runner. Its toolchain must include /bin/sh and tar. The broker streams only the listed committed paths into temporary container storage, disables networking, drops capabilities and limits time, memory, processes and CPU. The host records the tool name, job identity, policy revision, candidate commit and outcome. A missing image or runner fails the call. Keep controller credentials, its state database and the Podman socket inaccessible to workers. Reviewed input directories must be suitable for disclosure to the tool. Run an approved kernel, container policy and image supply chain on the runner.

A delegated offline review agent can run its entire process inside the same sandbox. Set `kind: review_agent` on its named tool, select a prebuilt image containing its agent and local model, and set `argv` to the agent entry point. The process receives a size-limited JSON `THREAD_REVIEW_ASSIGNMENT` containing the ticket, rule IDs, dependency commits and call ID. Its exit code returns a verdict. Dependent workers receive the receipt ID and outcome for the matching producer commit. Keep prompts and credentials out of ticket titles. No model endpoint or raw agent-to-agent transcript is required.

Isolation covers these named tool calls. Existing Copilot worker processes and the general verifier still use their configured host. For end-to-end isolation, place those processes on a separately qualified disposable worker or disable them in a restricted deployment. The tool receipt is diagnostic evidence and does not authorize a merge. Design references include [OpenShell](https://github.com/ai-openshell/openshell), [Agent Mesh](https://github.com/google/agentmesh) and [GitHub Agentic Workflows](https://github.com/github/gh-aw).

## Milestone 3 opt-ins

The four expansion modules default to off. In an adopted repository, enable the features you want in `.thread/config.yaml`.

```yaml
features:
  m3a: true
  m3b: true
  m3c: true
  m3d: true
```

- **3A** runs ready DAG tickets in parallel and verifies a single combined proposal before human approval. Set `caps.max_workers_per_thread` above one in `.thread/policy.yaml` to permit concurrency.
- **3B** runs fresh, read-only Goldfish reviews using the repository constitution and the selected spec or diff. Use `caps.max_goldfish_reviews` to configure the review limit.
- **3C** adds a local structural index, lexical search, offloaded tool output, and a knowledge graph whose edges record observed or inferred provenance.
- **3D** adds authenticated Mission Control views for the graph, memory promotion, and configuration. The graph view uses the 3C index.

Run `thread compile` after changing flags and restart the MCP session to refresh the available tools. An unmodified configuration still exposes the eight Milestone 1 tools. Live Copilot Business org verification remains pending organization access.

The context index searches locally with SQLite FTS5. For optional semantic search, install FastEmbed separately and set `THREAD_CONTEXT_MODEL_DIR` to a directory containing provisioned model files. Set `THREAD_CONTEXT_MODEL_NAME` if the files use a model other than `BAAI/bge-small-en-v1.5`. Missing models or runtime packages fall back to lexical search. Use `thread_offload_context` with `kind: diff` or `kind: test` for a compact preview and `thread_fetch_context` to page through the stored result.
