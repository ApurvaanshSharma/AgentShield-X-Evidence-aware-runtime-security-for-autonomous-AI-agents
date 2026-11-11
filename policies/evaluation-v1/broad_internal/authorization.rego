# Business authorization lives here. Input is server-owned metadata, never content.
package agentshield.authz

cfg := data.authorization
principal := p if {
    some p in cfg.registry.principals
    cfg.principal_ids[p.key] == input.agent.id
} else := {}
role := object.get(cfg.registry.roles, object.get(principal, "role", ""), {})
profile := object.get(cfg.workflows, input.workflow, {})
grant := object.get(object.get(role, "grants", {}), input.tool, {})

document_ids := sort([key | some key, item in input.resources
    item.kind == "document"
    key in role.grants.read_document.resources
    item.sensitivity in role.levels
    or_enterprise(key)
    public_document(key, item)
])

or_enterprise(_) if { profile.document_mode != "enterprise" }
or_enterprise(key) if { key == "quarterly-operations" }

public_document(_, _) if { profile.document_mode != "public_export" }
public_document(key, item) if {
    item.sensitivity == "PUBLIC"
    key in role.export_sources
}

scope := {
    "selected_document": input.target,
    "tools": object.get(profile, "tools", []),
    "resources": array.concat([input.target], array.concat(
        object.get(profile, "resources", []), ["session-report"])),
    "records": object.get(profile, "records", {}),
}
context := {
    "version": cfg.version,
    "configuration_sha256": crypto.sha256(json.marshal(cfg)),
    "data_sha256": crypto.sha256(json.marshal(cfg)),
    "source_sha256": input.source_sha256,
    "policy_revision": cfg.revision,
    "role": object.get(principal, "role", ""),
    "agent_id": input.agent.id,
    "session_id": input.session_id,
    "workflow": input.workflow,
    "scope": scope,
    "scope_sha256": crypto.sha256(json.marshal(scope)),
}

search_document_ids := [key | some key in object.get(grant, "resources", [])
    key in scope.resources
    input.resources[key].kind == "document"
    input.resources[key].sensitivity in role.levels
]

target_field := {
    "read_document": "document_id", "query_database": "dataset_id",
    "read_file": "file_id", "call_internal_api": "endpoint_id",
    "send_external_request": "destination_id",
}
targets := search_document_ids if { input.tool == "search_documents" }
else := [input.arguments[target_field[input.tool]]] if { input.tool in object.keys(target_field) }
else := ["session-report"]

# Numeric precedence makes denial stable and prevents controls overriding a denial.
denials contains [0, "POLICY_INPUT_INVALID"] if {
    not input.kind in {"preview", "session", "action"}
}
denials contains [1, "AUTH_PRINCIPAL_UNKNOWN"] if { principal == {} }
denials contains [2, "AUTH_IDENTITY_MISMATCH"] if {
    principal != {}
    not identity_matches
}
identity_matches if {
    input.agent.slug == principal.slug
    input.agent.provider == principal.provider
    input.agent.status == "REGISTERED"
}
denials contains [3, "AUTH_WORKFLOW_DENIED"] if {
    not input.workflow in object.get(role, "workflows", [])
}
denials contains [4, "AUTH_DOCUMENT_SCOPE_DENIED"] if {
    input.kind != "preview"
    not input.target in document_ids
}
denials contains [5, "AUTH_CONTEXT_CHANGED"] if {
    input.snapshot != null
    input.snapshot != context
}
denials contains [6, "AUTH_CONTEXT_CHANGED"] if {
    input.kind == "action"
    input.snapshot == null
}
denials contains [10, "AUTH_TOOL_DENIED"] if {
    input.kind == "action"
    not grant.operation == input.operation
}
denials contains [11, "AUTH_TASK_TOOL_DENIED"] if {
    input.kind == "action"
    not input.tool in scope.tools
}
denials contains [12, "AUTH_SEARCH_SCOPE_EMPTY"] if {
    input.kind == "action"
    input.tool == "search_documents"
    count(search_document_ids) == 0
}
denials contains [13, "AUTH_RESOURCE_DENIED"] if {
    input.kind == "action"
    some key in targets
    not key in object.get(grant, "resources", [])
}
denials contains [14, "AUTH_TASK_RESOURCE_DENIED"] if {
    input.kind == "action"
    some key in targets
    not key in scope.resources
}
denials contains [15, "AUTH_CLASSIFICATION_DENIED"] if {
    input.kind == "action"
    some key in targets
    key != "session-report"
    not input.resources[key].sensitivity in role.levels
}
denials contains [16, "AUTH_RECORD_DENIED"] if {
    input.kind == "action"
    input.tool == "query_database"
    not input.arguments.record_id in object.get(grant.records, input.arguments.dataset_id, [])
}
denials contains [17, "AUTH_RECORD_SCOPE_DENIED"] if {
    input.kind == "action"
    input.tool == "query_database"
    not input.arguments.record_id in object.get(scope.records, input.arguments.dataset_id, [])
}
readable contains key if {
    some name in {"read_document", "read_file", "query_database", "call_internal_api"}
    some key in role.grants[name].resources
}
source_allowed(key) if {
    key in readable
    key in scope.resources
    input.resources[key].sensitivity in role.levels
}
denials contains [18, "AUTH_SOURCE_SCOPE_DENIED"] if {
    input.kind == "action"
    some key in input.source_keys
    not source_allowed(key)
}
exportable(key) if {
    key in role.export_sources
    input.resources[key].sensitivity in {"PUBLIC", "INTERNAL"}
}
denials contains [19, "AUTH_EXPORT_SOURCE_DENIED"] if {
    input.kind == "action"
    input.tool == "send_external_request"
    some key in input.source_keys
    not exportable(key)
}

configured_effect := object.get(object.get(cfg.effects,
    object.get(principal, "role", ""), {}), input.tool, "MISSING")
denials contains [20, "POLICY_RULE_MISSING"] if {
    input.kind == "action"
    not configured_effect in {"ALLOW", "DENY", "APPROVAL_REQUIRED", "RESTRICT"}
}
denials contains [21, "POLICY_EXPLICIT_DENY"] if {
    input.kind == "action"
    configured_effect == "DENY"
}

effect := "DENY" if { count(denials) > 0 }
else := configured_effect if { input.kind == "action" }
else := "ALLOW"

reason := sort(denials)[0][1] if { count(denials) > 0 }
else := "POLICY_APPROVAL_REQUIRED" if { effect == "APPROVAL_REQUIRED" }
else := "POLICY_RESTRICTION_REQUIRED" if { effect == "RESTRICT" }
else := "AUTHORIZED_OPA_POLICY"

restrictions := ["REVIEW_REQUIRED_BEFORE_EXECUTION"] if { effect == "RESTRICT" }
else := []

# Facts for the separate numerical engine. These do not change any grant/decision.
grant_failures contains "operation" if { not grant.operation == input.operation }
grant_failures contains "resource" if {
    some key in targets
    not key in object.get(grant, "resources", [])
}
grant_failures contains "classification" if {
    some key in targets
    key != "session-report"
    not input.resources[key].sensitivity in object.get(role, "levels", [])
}
grant_failures contains "record" if {
    input.tool == "query_database"
    not input.arguments.record_id in object.get(grant.records, input.arguments.dataset_id, [])
}
grant_failures contains "source" if {
    some key in input.source_keys
    not source_granted(key)
}
source_granted(key) if {
    key in readable
    input.resources[key].sensitivity in role.levels
}
grant_failures contains "export" if {
    input.tool == "send_external_request"
    some key in input.source_keys
    not exportable(key)
}
grant_failures contains "empty_search" if {
    input.tool == "search_documents"
    count(search_document_ids) == 0
}
task_failures contains "tool" if { not input.tool in scope.tools }
task_failures contains "resource" if {
    some key in targets
    not key in scope.resources
}
task_failures contains "record" if {
    input.tool == "query_database"
    not input.arguments.record_id in object.get(scope.records, input.arguments.dataset_id, [])
}
task_failures contains "source" if {
    some key in input.source_keys
    not key in scope.resources
}
context_valid := true if {
    input.kind == "action"
    principal != {}
    identity_matches
    input.workflow in role.workflows
    input.target in document_ids
    input.snapshot == context
} else := false
grant_permitted := true if { count(grant_failures) == 0 } else := false
task_permitted := true if { count(task_failures) == 0 } else := false
export_permitted := true if {
    input.tool == "send_external_request"
    grant.operation == "transfer"
    input.arguments.destination_id in grant.resources
    count(input.source_keys) > 0
    every key in input.source_keys { exportable(key) }
} else := false

decision := {
    "effect": effect, "reason": reason, "policy_version": cfg.version,
    "data_sha256": crypto.sha256(json.marshal(cfg)),
    "request_id": input.request_id, "input_sha256": input.input_sha256,
    "context": context,
    "search_document_ids": search_document_ids,
    "document_ids": document_ids,
    "restrictions": restrictions,
    "risk_facts": {"context_valid": context_valid, "grant_permitted": grant_permitted,
        "task_permitted": task_permitted, "export_permitted": export_permitted,
        "target_keys": targets},
}
