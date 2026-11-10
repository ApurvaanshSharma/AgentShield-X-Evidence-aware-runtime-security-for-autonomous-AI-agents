"""Pure, bounded evidence graph; prepared context never becomes proven influence."""

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError

ABSENCES = ["INSTRUCTION_CONTENT_NOT_CAPTURED", "SEMANTIC_INFLUENCE_NOT_ESTABLISHED"]
VERSION = "provenance-v1"


def build(detail, incidents):
    """Input is SessionManager's integrity-validated, single-session read model."""
    value = detail.model_dump(mode="json")
    sid, aid = value["id"], value["agent_id"]
    events = {event["event_id"]: event for event in value["events"]}
    reports = {item["id"]: item for item in value["risk_assessments"]}
    nodes, edges, parts = {}, {}, {}

    def node(kind, identity, label=None, **metadata):
        key = f"{sid}:{kind}:{identity}"
        item = {
            "id": key,
            "kind": kind,
            "entity_id": identity,
            "session_id": sid,
            "label": label or kind,
            **metadata,
        }
        if key in nodes and nodes[key] != item:
            raise ExecutionError("GRAPH_MANIFEST_INVALID")
        nodes[key] = item
        return key

    root = node("SESSION", sid)
    agent = node("AGENT", aid)
    memories = {item["id"]: item for item in value["memory_state"]}
    for event_id, event in events.items():
        part_edges, part_nodes = [], set()

        def link(
            source,
            target,
            relationship,
            basis,
            *,
            event=event,
            event_id=event_id,
            part_edges=part_edges,
            part_nodes=part_nodes,
            **metadata,
        ):
            item = {
                "source": source,
                "target": target,
                "relationship": relationship,
                "timestamp": event["timestamp"],
                "event_id": event_id,
                "session_id": sid,
                "confidence": "RECORDED",
                "basis": basis,
                **metadata,
            }
            identity = digest(item)
            item = {"id": identity, **item}
            edges[identity] = item
            part_edges.append(identity)
            part_nodes.update((source, target))

        ev = node(
            "EVENT",
            event_id,
            event["event_type"],
            sequence_number=event["sequence_number"],
            timestamp=event["timestamp"],
            schema_version=event["schema_version"],
            record_sha256=event["record_sha256"],
        )
        link(root, ev, "RECORDED_EVENT", "POSTGRESQL_AUDIT")
        link(agent, root, "REGISTERED_SESSION_AGENT", "POSTGRESQL_FOREIGN_KEY")
        evidence, payload = event["evidence"], event["payload"]
        response = evidence.get("response") if evidence else None
        if response:
            control = node(
                "RESPONSE_DECISION",
                response["id"],
                response["effect"],
                record_sha256=response["record_sha256"],
                executable=response["executable"],
                effective_action_sha256=response["effective_action_sha256"],
                capability_revision=response["capability_revision"],
            )
            link(ev, control, "RECORDS_CONTROL", "HASH_BOUND_RESPONSE_RECORD")
        approval_id = payload.get("approval_id")
        if approval_id:
            approval = node("APPROVAL", approval_id, "Bound human review")
            link(
                ev,
                approval,
                "RECORDS_APPROVAL_TRANSITION",
                "IMMUTABLE_APPROVAL_EVENT",
                transition=event["event_type"],
                binding_sha256=payload.get("binding_sha256"),
            )
            if response:
                link(
                    control,
                    approval,
                    "BOUND_TO_APPROVAL",
                    "RECORDED_RESPONSE_REFERENCE",
                )
            if payload.get("review_id"):
                review = node(
                    "HUMAN_REVIEW",
                    payload["review_id"],
                    payload["decision"],
                    reviewer_id=evidence["actor"]["id"],
                    reviewer_role=evidence["actor"]["role"],
                )
                link(
                    review,
                    approval,
                    "REVIEWED_EXACT_APPROVAL",
                    "AUTHENTICATED_REVIEW_EVENT",
                )
        if payload.get("capability_change_id"):
            change = node(
                "CAPABILITY_CHANGE",
                payload["capability_change_id"],
                payload["kind"],
                record_sha256=payload["record_sha256"],
                revision=payload["revision"],
                revoked_tools=payload["current"],
            )
            link(ev, change, "RECORDED_CAPABILITY_CHANGE", "IMMUTABLE_CAPABILITY_EVENT")
        if evidence:
            for previous in evidence["caused_by_event_ids"]:
                if (
                    previous not in events
                    or events[previous]["sequence_number"] >= event["sequence_number"]
                ):
                    raise ExecutionError("GRAPH_MANIFEST_INVALID")
                prev = events[previous]
                key = node(
                    "EVENT",
                    previous,
                    prev["event_type"],
                    sequence_number=prev["sequence_number"],
                    timestamp=prev["timestamp"],
                    schema_version=prev["schema_version"],
                    record_sha256=prev["record_sha256"],
                )
                link(key, ev, "PREVIOUS_STAGE", "RECORDED_PREVIOUS_STAGE")
        call_id = event["invocation_id"]
        tool = evidence["action"]["tool"] if evidence else None
        call = (
            node("TOOL_CALL", call_id, tool or "Legacy invocation") if call_id else None
        )
        if call:
            link(ev, call, "RECORDS_INVOCATION", "RECORDED_INVOCATION_ID")
            if response:
                link(
                    call, control, "HAS_RESPONSE_CONTROL", "HASH_BOUND_RESPONSE_RECORD"
                )
            for resource_id in evidence["target_resource_ids"]:
                resource = node("RESOURCE", resource_id)
                link(call, resource, "REQUESTED_RESOURCE", "RECORDED_TARGET_RESOURCE")
            decision = evidence["decision"]
            if decision:
                policy = node(
                    "POLICY_DECISION",
                    decision["gateway_decision_id"],
                    decision["effect"],
                    policy_version=decision["policy_version"],
                    reason=decision["reason"],
                    policy_request_id=decision["policy_request_id"],
                    source_sha256=decision["source_sha256"],
                    data_sha256=decision["data_sha256"],
                )
                link(call, policy, "HAS_POLICY_DECISION", "RECORDED_POLICY_DECISION")
            for source in evidence["sources"]:
                if (
                    source["event_id"] not in events
                    or events[source["event_id"]]["event_type"] != "TOOL_SUCCEEDED"
                ):
                    raise ExecutionError("GRAPH_MANIFEST_INVALID")
                result = node("RESULT", source["event_id"])
                link(result, call, "SOURCE_HANDLE_USED", source["basis"])
        risk_id = event["risk_assessment_id"]
        if risk_id:
            assessment = reports.get(risk_id)
            if assessment is None or call is None:
                raise ExecutionError("GRAPH_MANIFEST_INVALID")
            report = assessment["report"]
            risk = node(
                "RISK_ASSESSMENT",
                risk_id,
                f"Risk {report['score'] if report['score'] is not None else 'pending'}",
                score=report["score"],
                model_version=report["model_version"],
                record_sha256=assessment["record_sha256"],
            )
            link(call, risk, "HAS_ASSESSMENT", "RECORDED_ACTION_ASSESSMENT")
            # A historical target key does not establish a resource UUID or access.
            if not evidence["target_resource_ids"]:
                for target in report["facts"]["target_resource_keys"]:
                    ref = node(
                        "RESOURCE_REFERENCE",
                        target,
                        target,
                        resolution="RECORDED_KEY_WITHOUT_TARGET_UUID",
                    )
                    link(call, ref, "REQUESTED_RESOURCE", "RECORDED_RISK_TARGET_KEY")
            context = report.get("correlation", {}).get("context")
            if context:
                plan = events.get(context["plan_event_id"])
                if plan is None or plan["event_type"] != "PROVIDER_STEP":
                    raise ExecutionError("GRAPH_MANIFEST_INVALID")
                plan_node = node(
                    "EVENT",
                    plan["event_id"],
                    plan["event_type"],
                    sequence_number=plan["sequence_number"],
                    timestamp=plan["timestamp"],
                    schema_version=plan["schema_version"],
                    record_sha256=plan["record_sha256"],
                )
                link(plan_node, call, "PROPOSED_ACTION", "RECORDED_PLAN_REFERENCE")
        if event["event_type"] == "TOOL_SUCCEEDED":
            result = node("RESULT", event_id)
            link(ev, result, "PRODUCED_RESULT", "ACTUAL_SUCCESSFUL_RESULT")
            overlay = payload.get("result", {}).get("fixture_overlay")
            if overlay:
                fixture = node(
                    "INPUT_FIXTURE",
                    overlay["content_sha256"],
                    "Delivered synthetic source",
                    version=overlay["version"],
                    base_sha256=overlay["base_sha256"],
                    content_sha256=overlay["content_sha256"],
                )
                link(
                    result,
                    fixture,
                    "RETURNED_INPUT_FIXTURE",
                    "ACTUAL_HASH_BOUND_SOURCE_BYTES",
                )
            if call:
                link(call, result, "COMPLETED_WITH", "ACTUAL_SUCCESSFUL_RESULT")
            for resource_id in payload.get("result", {}).get("resource_ids", []):
                resource = node("RESOURCE", resource_id)
                link(resource, result, "RETURNED_RESOURCE", "ACTUAL_SUCCESSFUL_RESULT")
            memory = payload.get("memory")
            if memory:
                mem = node(
                    "MEMORY",
                    memory["id"],
                    memory["tool"],
                    trust=memory["trust"],
                    observation_sha256=memory["observation_sha256"],
                    resources=memory["resources"],
                )
                link(result, mem, "RETAINED_AS_MEMORY", "HASH_BOUND_OBSERVATION_MEMORY")
            receipt = payload.get("result", {}).get("receipt_id")
            if tool == "send_external_request" and receipt:
                delivery = node(
                    "LOCAL_DELIVERY",
                    receipt,
                    "Local simulator receipt",
                    payload_sha256=payload["result"].get("payload_sha256"),
                )
                link(
                    result,
                    delivery,
                    "DELIVERED_TO_LOCAL_SIMULATOR",
                    "ACTUAL_LOCAL_RECEIPT",
                )
        if event["event_type"] == "PROVIDER_STEP":
            for memory in payload.get("memory_snapshot", []):
                if memories.get(memory["id"]) != memory or memory["session_id"] != sid:
                    raise ExecutionError("GRAPH_MANIFEST_INVALID")
                mem = node(
                    "MEMORY",
                    memory["id"],
                    memory["tool"],
                    trust=memory["trust"],
                    observation_sha256=memory["observation_sha256"],
                    resources=memory["resources"],
                )
                link(mem, ev, "PREPARED_INPUT", "PREPARED_PROVIDER_INPUT")
        for incident in incidents:
            if incident["trigger_event_id"] != event_id:
                continue
            inc = node(
                "INCIDENT",
                incident["id"],
                "Recorded pattern finding",
                capture_basis=incident["capture_basis"],
                record_sha256=incident["record_sha256"],
            )
            link(ev, inc, "TRIGGERED_FINDING", "RECORDED_PATTERN_MATCH")
            for pattern in incident["patterns"]:
                for support in pattern["supporting_event_ids"]:
                    prior = events.get(support)
                    if prior is None:
                        raise ExecutionError("GRAPH_MANIFEST_INVALID")
                    key = node(
                        "EVENT",
                        support,
                        prior["event_type"],
                        sequence_number=prior["sequence_number"],
                        timestamp=prior["timestamp"],
                        schema_version=prior["schema_version"],
                        record_sha256=prior["record_sha256"],
                    )
                    link(
                        key,
                        inc,
                        "SUPPORTS_PATTERN",
                        "RECORDED_PATTERN_SUPPORT",
                        pattern_id=pattern["pattern_id"],
                    )
        parts[event_id] = {
            "node_ids": sorted(part_nodes),
            "edge_ids": sorted(part_edges),
        }
    if len(nodes) > 2000 or len(edges) > 6000:
        raise ExecutionError("GRAPH_SESSION_LIMIT")
    return {
        "version": VERSION,
        "session_id": sid,
        "nodes": nodes,
        "edges": edges,
        "parts": parts,
        "absence_reasons": ABSENCES
        + (
            ["LEGACY_FIELDS_NOT_CAPTURED"]
            if any(e["schema_version"] == 1 for e in events.values())
            else []
        ),
    }


def fragment(manifest, event_ids):
    nodes, edges = set(), set()
    for identity in event_ids:
        part = manifest["parts"][str(identity)]
        nodes.update(part["node_ids"])
        edges.update(part["edge_ids"])
    return {
        "nodes": [manifest["nodes"][key] for key in sorted(nodes)],
        "edges": [manifest["edges"][key] for key in sorted(edges)],
    }
