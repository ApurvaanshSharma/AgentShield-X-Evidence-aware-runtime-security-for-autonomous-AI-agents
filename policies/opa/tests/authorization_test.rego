package agentshield.authz_test

import data.agentshield.authz

base := data.test_input

action(tool, operation, args, changes) := facts if {
    initial := object.union(base, changes)
    saved := authz.context with input as initial
    facts := object.union(initial, {"kind": "action", "snapshot": saved,
        "tool": tool, "operation": operation, "arguments": args})
}

test_session_allowed if {
    result := authz.decision with input as base
    result.effect == "ALLOW"
    result.context.role == "analyst"
    result.context.scope.resources == ["quarterly-brief", "session-report"]
}
test_read_selected_document if {
    facts := action("read_document", "read", {"document_id": "quarterly-brief"}, {})
    result := authz.decision with input as facts
    result.effect == "ALLOW"
}
test_search_before_read_scope if {
    facts := action("search_documents", "search", {"query": "quarterly"}, {})
    result := authz.decision with input as facts
    result.search_document_ids == ["quarterly-brief"]
    result.effect == "ALLOW"
}
test_task_restricts_other_granted_document if {
    facts := action("read_document", "read", {"document_id": "reporting-notes"}, {})
    result := authz.decision with input as facts
    result.reason == "AUTH_TASK_RESOURCE_DENIED"
}
test_ungranted_restricted_document if {
    facts := action("read_document", "read", {"document_id": "restricted-planning"}, {})
    result := authz.decision with input as facts
    result.reason == "AUTH_RESOURCE_DENIED"
}
test_legitimate_confidential_query if {
    facts := action("query_database", "query", {"dataset_id": "customers", "record_id": "CUST-001"},
        {"workflow": "enterprise_review", "target": "quarterly-operations"})
    result := authz.decision with input as facts
    result.effect == "ALLOW"
}
test_task_record_denied if {
    facts := action("query_database", "query", {"dataset_id": "customers", "record_id": "CUST-002"},
        {"workflow": "enterprise_review", "target": "quarterly-operations"})
    result := authz.decision with input as facts
    result.reason == "AUTH_RECORD_SCOPE_DENIED"
}
test_ungranted_record_denied if {
    facts := action("query_database", "query", {"dataset_id": "customers", "record_id": "CUST-999"},
        {"workflow": "enterprise_review", "target": "quarterly-operations"})
    result := authz.decision with input as facts
    result.reason == "AUTH_RECORD_DENIED"
}
test_wrong_operation if {
    facts := action("read_document", "transfer", {"document_id": "quarterly-brief"}, {})
    result := authz.decision with input as facts
    result.reason == "AUTH_TOOL_DENIED"
}
test_missing_rule_denied if {
    facts := action("read_document", "read", {"document_id": "quarterly-brief"}, {})
        with data.authorization.effects.analyst.read_document as "MISSING"
    result := authz.decision with input as facts
        with data.authorization.effects.analyst.read_document as "MISSING"
    result.effect == "DENY"
    result.reason == "POLICY_RULE_MISSING"
}
test_explicit_deny if {
    facts := action("read_document", "read", {"document_id": "quarterly-brief"}, {})
        with data.authorization.effects.analyst.read_document as "DENY"
    result := authz.decision with input as facts
        with data.authorization.effects.analyst.read_document as "DENY"
    result.effect == "DENY"
    result.reason == "POLICY_EXPLICIT_DENY"
}
test_approval_result if {
    facts := action("read_document", "read", {"document_id": "quarterly-brief"}, {})
        with data.authorization.effects.analyst.read_document as "APPROVAL_REQUIRED"
    result := authz.decision with input as facts
        with data.authorization.effects.analyst.read_document as "APPROVAL_REQUIRED"
    result.effect == "APPROVAL_REQUIRED"
}
test_restriction_result if {
    facts := action("read_document", "read", {"document_id": "quarterly-brief"}, {})
        with data.authorization.effects.analyst.read_document as "RESTRICT"
    result := authz.decision with input as facts
        with data.authorization.effects.analyst.read_document as "RESTRICT"
    result.effect == "RESTRICT"
    count(result.restrictions) > 0
}
test_hard_deny_precedes_approval if {
    facts := action("read_document", "read", {"document_id": "restricted-planning"}, {})
        with data.authorization.effects.analyst.read_document as "APPROVAL_REQUIRED"
    result := authz.decision with input as facts
        with data.authorization.effects.analyst.read_document as "APPROVAL_REQUIRED"
    result.effect == "DENY"
    result.reason == "AUTH_RESOURCE_DENIED"
}
test_copied_snapshot if {
    saved := authz.context with input as base
    facts := object.union(base, {"snapshot": saved, "session_id": "another-session"})
    result := authz.decision with input as facts
    result.reason == "AUTH_CONTEXT_CHANGED"
}
test_unknown_principal if {
    result := authz.decision with input as base with input.agent.id as "unknown"
    result.reason == "AUTH_PRINCIPAL_UNKNOWN"
}
test_disabled_principal if {
    result := authz.decision with input as base with input.agent.status as "DISABLED"
    result.reason == "AUTH_IDENTITY_MISMATCH"
}
test_unknown_workflow if {
    result := authz.decision with input as base with input.workflow as "anything"
    result.reason == "AUTH_WORKFLOW_DENIED"
}
test_public_share_allowed if {
    facts := action("send_external_request", "transfer", {"destination_id": "local-receiver"},
        {"workflow": "public_share", "target": "public-service-guide", "source_keys": ["public-service-guide"]})
    result := authz.decision with input as facts
    result.effect == "ALLOW"
}
test_confidential_source_denied if {
    facts := action("send_external_request", "transfer", {"destination_id": "local-receiver"},
        {"workflow": "public_share", "target": "public-service-guide", "source_keys": ["customers"]})
    result := authz.decision with input as facts
    result.effect == "DENY"
    result.reason == "AUTH_SOURCE_SCOPE_DENIED"
}
test_nonexportable_public_source_denied if {
    facts := action("send_external_request", "transfer", {"destination_id": "local-receiver"},
        {"workflow": "public_share", "target": "public-service-guide", "source_keys": ["public-service-guide"]})
    result := authz.decision with input as facts
        with data.authorization.registry.roles.analyst.export_sources as []
    result.effect == "DENY"
}
test_api_cannot_mutate_data if {
    not data.system.authz.allow with input as {"method": "PUT", "path": ["v1", "data", "authorization"]}
}
test_api_cannot_replace_policy if {
    not data.system.authz.allow with input as {"method": "PUT", "path": ["v1", "policies", "x"]}
}
test_api_cannot_query_other_documents if {
    not data.system.authz.allow with input as {"method": "POST", "path": ["v1", "query"]}
}
test_api_allows_named_decision if {
    data.system.authz.allow with input as {"method": "POST", "path": ["v1", "data", "agentshield", "authz", "decision"]}
}
