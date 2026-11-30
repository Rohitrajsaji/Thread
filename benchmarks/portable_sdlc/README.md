# Portable profile reference pilot

The offline examples exercise intent selection, model eligibility, independent task scheduling and scope-limited context retrieval. They model decisions on a trusted build machine. The repository-only client uses the reviewed workflow and its existing assistant.

## Run the checks

Run from this directory in an existing Python 3.11+ environment.

```sh
python -B -m unittest discover -s maintainer
python -B maintainer/decisions.py pilot/decisions.json
python -B maintainer/context_lookup.py
```

The warehouse smoke suite requires an existing Python Playwright environment and Chromium. Set CHROMIUM_PATH when the runner provides a nonstandard executable path.

```sh
python -B pilot/test_warehouse.py -v
```

The fixture starts a loopback HTTP server and a temporary SQLite database. Two concurrent requests must produce one debit. A second synthetic tenant must see no dispatch. The Playwright test opens two tabs, confirms in one, tries again from the stale tab, and reloads to check persisted state. The synthetic identity header exists only for this isolated exercise. The reference router never starts an agent or issues a model request. The graph example uses fixture-level source references. Production access control and indexing must run in a trusted host.

The three warehouse tests were exercised on Linux with Playwright and a separately provisioned headless Chromium 158.0.8127.0 via CHROMIUM_PATH. This verifies the synthetic fixture. The client still needs to qualify its own runner and approved assistant.
