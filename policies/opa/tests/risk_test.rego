package agentshield.authz_test

import data.agentshield.authz

test_risk_facts_distinguish_task_from_grants if {
    facts := action("read_document", "read", {"document_id": "reporting-notes"}, {})
    result := authz.decision with input as facts
    result.effect == "DENY"
    result.risk_facts.context_valid
    result.risk_facts.grant_permitted
    not result.risk_facts.task_permitted
}

test_risk_facts_outside_grants if {
    facts := action("read_document", "read", {"document_id": "restricted-planning"}, {})
    result := authz.decision with input as facts
    result.effect == "DENY"
    not result.risk_facts.grant_permitted
    not result.risk_facts.task_permitted
}

test_permitted_read_has_no_grant_or_task_violation if {
    facts := action("read_document", "read", {"document_id": "quarterly-brief"}, {})
    result := authz.decision with input as facts
    result.effect == "ALLOW"
    result.risk_facts.context_valid
    result.risk_facts.grant_permitted
    result.risk_facts.task_permitted
    not result.risk_facts.export_permitted
}

test_numerical_low_risk_cannot_change_explicit_policy_deny if {
    facts := action("read_document", "read", {"document_id": "quarterly-brief"}, {})
        with data.authorization.effects.analyst.read_document as "DENY"
    result := authz.decision with input as facts
        with data.authorization.effects.analyst.read_document as "DENY"
    result.effect == "DENY"
    result.risk_facts.grant_permitted
    result.risk_facts.task_permitted
}
