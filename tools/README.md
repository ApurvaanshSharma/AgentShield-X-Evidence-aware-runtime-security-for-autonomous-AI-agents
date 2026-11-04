# Controlled lab tools

Phase 5 implements all seven constrained tool categories through `backend/app/controlled/registry.py`, delegating actual integrations to `backend/app/lab/executors.py`. They search/read documents, perform fixed parameterized synthetic queries, read registered files, call the internal loopback API, deliver actual content to the local receiver, and generate reports. Worker inputs never accept arbitrary host filenames, code, SQL or URLs. See [the guide](../docs/phase-5-guide.md).

`fixtures/lab-v1` contains the explicit enterprise catalog and fictional data across all six required groups. Runtime-generated database/receipts remain ignored under `.local-data`. No public direct-tool invocation route exists. Phase 6 will replace ordinary loop execution with mandatory runtime security mediation; Phase 5 classification/containment is not that gateway.
