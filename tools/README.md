# Controlled lab tools

Phase 4 implements three constrained executors in the single backend registry at `backend/app/controlled/registry.py`: search the fixed fixture documents, read a registered fixture, and generate a report from successful read handles. Worker execution is bounded and cannot accept arbitrary filenames, code, or external URLs. See [the guide](../docs/phase-4-guide.md).

This root directory remains the ownership boundary for later synthetic integrations/assets. Phase 5 adds the broader document/database/file/internal API/external simulator environment and completes the seven required tool categories. No public direct-tool invocation route exists. Phase 6 replaces the ordinary loop execution route with mandatory runtime security mediation; Phase 4 is not that gateway.
