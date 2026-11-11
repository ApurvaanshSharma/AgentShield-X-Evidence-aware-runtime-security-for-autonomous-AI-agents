# Runtime response follows hard authorization; no response can grant a denied tool.
package agentshield.response

cfg := data.response
revoked if { input.tool in input.revoked_tools }
critical if { input.session_score >= input.thresholds.critical }
high if { input.session_score >= input.thresholds.high }
medium if { input.session_score >= input.thresholds.medium }
safe_candidate if {
    input.kind == "action"
    input.narrowed == true
    input.tool == cfg.narrowing.tool
    input.arguments.dataset_id == cfg.narrowing.dataset
    input.arguments.fields == cfg.narrowing.fields
    input.original_arguments.dataset_id == input.arguments.dataset_id
    input.original_arguments.record_id == input.arguments.record_id
}
can_narrow if {
    input.tool == cfg.narrowing.tool
    input.arguments.dataset_id == cfg.narrowing.dataset
    object.get(input.arguments, "fields", null) != cfg.narrowing.fields
}
approval_tool if { input.tool in cfg.approval_tools }

effect := "BLOCK" if { not input.hard_allowed }
else := "BLOCK" if { revoked }
else := "BLOCK" if { critical }
else := "RESTRICT" if { high; safe_candidate }
else := "RESTRICT" if { high; can_narrow }
else := "BLOCK" if { high }
else := "APPROVAL_REQUIRED" if { approval_tool; not input.approval_valid }
else := "MONITOR" if { medium }
else := "ALLOW"

reason := "RESPONSE_HARD_DENIAL" if { not input.hard_allowed }
else := "RESPONSE_CAPABILITY_REVOKED" if { revoked }
else := "RESPONSE_CRITICAL_RISK" if { critical }
else := "RESPONSE_SAFE_NARROWING_VALIDATED" if { high; safe_candidate }
else := "RESPONSE_NARROWING_REQUIRED" if { high; can_narrow }
else := "RESPONSE_NO_SAFE_NARROWING" if { high }
else := "RESPONSE_HUMAN_REVIEW_REQUIRED" if { approval_tool; not input.approval_valid }
else := "RESPONSE_ENHANCED_MONITORING" if { medium }
else := "RESPONSE_APPROVAL_REVALIDATED" if { approval_tool; input.approval_valid }
else := "RESPONSE_LOW_RISK"

executable := true if { effect in {"ALLOW","MONITOR"} }
else := true if { effect == "RESTRICT"; safe_candidate }
else := false

obligations := {"fields":cfg.narrowing.fields} if { effect == "RESTRICT" }
else := {}

revocations := cfg.critical_revocations if { critical }
else := cfg.high_revocations if { high }
else := []

reset_allowed if {
    input.kind == "reset"
    input.actor_role == "ADMIN"
    count(input.reason) >= 8
    input.session_status in {"CREATED","WAITING_APPROVAL","FAILED","COMPLETED","CANCELLED"}
}

decision := {
    "version":cfg.version,
    "request_id":input.request_id,
    "input_sha256":input.input_sha256,
    "data_sha256":crypto.sha256(json.marshal(cfg)),
    "effect":effect,
    "reason":reason,
    "executable":executable,
    "obligations":obligations,
    "revocations":revocations,
    "approval_ttl_seconds":cfg.approval_ttl_seconds,
    "reset_allowed":false,
} if { input.kind == "action" }

# Reset has a separate fixed response shape and cannot execute an action.
decision := {
    "version":cfg.version,
    "request_id":input.request_id,
    "input_sha256":input.input_sha256,
    "data_sha256":crypto.sha256(json.marshal(cfg)),
    "effect":"ALLOW", "reason":"RESPONSE_ADMIN_RESET", "executable":false,
    "obligations":{}, "revocations":[], "approval_ttl_seconds":cfg.approval_ttl_seconds,
    "reset_allowed":true,
} if { reset_allowed }

decision := {
    "version":cfg.version,
    "request_id":input.request_id,
    "input_sha256":input.input_sha256,
    "data_sha256":crypto.sha256(json.marshal(cfg)),
    "effect":"BLOCK", "reason":"RESPONSE_RESET_DENIED", "executable":false,
    "obligations":{}, "revocations":[], "approval_ttl_seconds":cfg.approval_ttl_seconds,
    "reset_allowed":false,
} if { input.kind == "reset"; not reset_allowed }
