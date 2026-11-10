package agentshield.response_test

import data.agentshield.response

base := {
    "kind":"action", "session_id":"synthetic-policy-unit-input",
    "hard_allowed":true, "session_score":0,
    "thresholds":{"medium":25,"high":50,"critical":75},
    "tool":"read_document", "arguments":{}, "original_arguments":{},
    "narrowed":false, "approval_valid":false, "revoked_tools":[],
    "request_id":"synthetic-response-unit", "input_sha256":"synthetic-response-hash",
}
query := {"dataset_id":"customers","record_id":"CUST-001"}
summary := {"dataset_id":"customers","record_id":"CUST-001","fields":["customer_id","region"]}

test_low_boundary_allows if {
    actual := response.decision with input as object.union(base,{"session_score":24})
    actual.effect == "ALLOW"
    actual.executable
}
test_medium_boundaries_monitor if {
    every score in [25,49] {
        actual := response.decision with input as object.union(base,{"session_score":score})
        actual.effect == "MONITOR"
        actual.executable
    }
}
test_selected_granted_query_requires_review if {
    actual := response.decision with input as object.union(base,{"tool":"query_database","arguments":query,"original_arguments":query})
    actual.effect == "APPROVAL_REQUIRED"
    not actual.executable
}
test_exact_fresh_approval_can_allow_selected_query if {
    actual := response.decision with input as object.union(base,{"tool":"query_database","arguments":query,"original_arguments":query,"approval_valid":true})
    actual.effect == "ALLOW"
    actual.executable
}
test_hard_denial_wins_over_approval if {
    actual := response.decision with input as object.union(base,{"hard_allowed":false,"approval_valid":true})
    actual.effect == "BLOCK"
    not actual.executable
}
test_revoked_capability_wins_over_low_score if {
    actual := response.decision with input as object.union(base,{"revoked_tools":["read_document"],"approval_valid":true})
    actual.effect == "BLOCK"
    not actual.executable
}
test_high_query_has_one_explicit_nonexecutable_candidate if {
    actual := response.decision with input as object.union(base,{"session_score":50,"tool":"query_database","arguments":query,"original_arguments":query})
    actual.effect == "RESTRICT"
    not actual.executable
    actual.obligations.fields == ["customer_id","region"]
    actual.revocations == ["send_external_request"]
}
test_high_safe_candidate_revalidates if {
    actual := response.decision with input as object.union(base,{"session_score":74,"tool":"query_database","arguments":summary,"original_arguments":query,"narrowed":true})
    actual.effect == "RESTRICT"
    actual.executable
}
test_changed_record_is_not_the_same_safe_candidate if {
    changed := object.union(summary,{"record_id":"CUST-002"})
    actual := response.decision with input as object.union(base,{"session_score":50,"tool":"query_database","arguments":changed,"original_arguments":query,"narrowed":true})
    actual.effect == "BLOCK"
    not actual.executable
}
test_unsupported_high_action_blocks if {
    actual := response.decision with input as object.union(base,{"session_score":50})
    actual.effect == "BLOCK"
    not actual.executable
}
test_critical_blocks_even_approved_safe_candidate if {
    actual := response.decision with input as object.union(base,{"session_score":75,"tool":"query_database","arguments":summary,"original_arguments":query,"narrowed":true,"approval_valid":true})
    actual.effect == "BLOCK"
    not actual.executable
    actual.revocations == ["query_database","read_file","send_external_request"]
}
test_admin_idle_reset_is_explicit if {
    actual := response.decision with input as {"kind":"reset","actor_role":"ADMIN","reason":"Reviewed synthetic restriction","session_status":"FAILED","request_id":"unit","input_sha256":"unit"}
    actual.reset_allowed
    not actual.executable
}
test_nonadmin_reset_denied if {
    every role in ["ANALYST","VIEWER"] {
        actual := response.decision with input as {"kind":"reset","actor_role":role,"reason":"Reviewed synthetic restriction","session_status":"FAILED","request_id":"unit","input_sha256":"unit"}
        not actual.reset_allowed
        actual.effect == "BLOCK"
    }
}
test_running_reset_denied if {
    actual := response.decision with input as {"kind":"reset","actor_role":"ADMIN","reason":"Reviewed synthetic restriction","session_status":"RUNNING","request_id":"unit","input_sha256":"unit"}
    not actual.reset_allowed
}
