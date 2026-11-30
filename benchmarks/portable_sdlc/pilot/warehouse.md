# Warehouse acceptance fixture

This is a synthetic teaching example. These identifiers describe a target application. test_warehouse.py implements its confirmation, concurrency, tenant and browser checks in a miniature application. The named requirements section, design and OpenAPI operation illustrate references to collect in a real checkout.

A dispatch is a shipment leaving a warehouse. An operator may confirm it once. A repeated request returns the documented conflict result. Concurrent confirmations produce one stock-ledger debit and one audit event. A user from another tenant cannot inspect or confirm it. The operator sees the confirmed state after reload.

| ID | Subject | Relation | Object | Evidence expected in the client application |
|---|---|---|---|---|
| BR-17 | Dispatch | governed by | confirm once | Approved warehouse requirements section 4 |
| API-4 | Confirm operation | implements | BR-17 | OpenAPI operation confirmDispatch |
| DB-2 | Stock ledger | records | one debit per dispatch | Migration and uniqueness or transaction contract |
| UI-3 | Dispatch detail | invokes | API-4 | Confirm button and state refresh |
| TEST-9 | Browser journey | verifies | UI-3 and BR-17 | Seeded operator, repeat submission, reload |
| TEST-10 | Concurrent API check | verifies | DB-2 and BR-17 | Two requests, one debit, one audit event |
| TEST-11 | Tenant boundary | constrains | API-4 | Approved isolated test tenants |

Expected first response to “Block a second dispatch confirmation”: identify BR-17 and API-4, ask how repeat confirmation is represented if the contract is silent, state which checks must run, and produce a small plan. Separate proposed behavior from verified repository facts.

Expected implementation evidence: API unit outcomes, integration against a disposable test DB including parallel calls, a browser journey through the real UI/API, and role/tenant negative cases on fixtures. Mocking the API is acceptable for a component test. The end-to-end gate uses the integrated service. A reviewer receives the exact revision, CI job and failure trace if relevant.
