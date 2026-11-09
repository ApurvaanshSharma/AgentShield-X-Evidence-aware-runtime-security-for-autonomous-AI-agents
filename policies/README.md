# Policy assets

`static-authorization-v1.json` is the Phase 7 reviewed static lab baseline: principal bindings, explicit role/tool/operation/resource/record grants and export sources. `backend/app/authorization` validates and enforces it through the mandatory gateway and server-defined task scopes. It contains no credentials and has no public editing endpoint. See [the guide](../docs/phase-7-guide.md).

OPA/Rego evaluation and versioned policy-as-code remain Phase 8. This static Python/JSON baseline is not being presented as an implemented OPA engine or remote-user authentication.
