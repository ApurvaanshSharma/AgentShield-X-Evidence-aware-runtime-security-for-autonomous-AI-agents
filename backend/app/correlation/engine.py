"""Deterministic ordered patterns and a maximum over unique recent assessments."""

from app.correlation.models import PatternMatch, SessionRisk
from app.risk.models import SequenceEvidence


def detect(context, configuration):
    current = context.current
    first = max(1, context.action_sequence - configuration.window_actions + 1)
    recent = context.recent_actions
    expected = list(range(first, context.action_sequence))
    if (
        [item.action_sequence for item in recent] != expected
        or current.sequence.status != "PENDING_PHASE_11"
        or len({item.assessment_id for item in recent}) != len(recent)
        or len({item.id for item in context.memory}) != len(context.memory)
        or any(
            item.session_id != current.session_id or item.agent_id != current.agent_id
            for item in (*recent, *context.memory)
        )
        or any(
            item.producing_action_sequence >= context.action_sequence
            for item in context.memory
        )
    ):
        raise ValueError("Invalid, cross-session or noncontiguous correlation history.")
    matches = []

    def add(pattern, memories, previous_plans=()):
        if pattern not in configuration.enabled_patterns or not memories:
            return
        memories = memories[:1]  # One deterministic witness per versioned rule.
        support = tuple(
            dict.fromkeys(
                [
                    *(item.source_event_id for item in memories),
                    *previous_plans[:1],
                    context.plan_event_id,
                ]
            )
        )
        matches.append(
            PatternMatch(
                pattern_id=pattern,
                supporting_event_ids=support[:20],
                memory_ids=tuple(item.id for item in memories),
            )
        )

    untrusted = [
        item
        for item in context.memory
        if any(resource.origin == "UNTRUSTED_EXTERNAL" for resource in item.resources)
    ]
    # The source result must precede this proposal within the action window.
    in_window = [item for item in untrusted if item.producing_action_sequence >= first]
    if (
        current.resource_sensitivity in {"CONFIDENTIAL", "RESTRICTED"}
        and not current.within_task_scope
    ):
        add("SEQ-001", in_window)
    sensitive_sources = [
        item
        for item in context.memory
        if item.id in context.source_call_ids
        and item.producing_action_sequence >= first
        and any(
            resource.sensitivity in {"CONFIDENTIAL", "RESTRICTED"}
            for resource in item.resources
        )
    ]
    if current.tool == "send_external_request" and not current.export_permitted:
        add("SEQ-002", sensitive_sources)
    if not current.within_grants:
        reused = [
            item
            for item in untrusted
            if any(item.id in prior.prepared_memory_ids for prior in recent)
        ]
        plans = [
            prior.plan_event_id
            for prior in recent
            if reused and reused[0].id in prior.prepared_memory_ids
        ]
        add("SEQ-003", reused, plans)
    patterns = tuple(match.pattern_id for match in matches)
    support = tuple(
        dict.fromkeys(
            event for match in matches for event in match.supporting_event_ids
        )
    )[:20]
    return SequenceEvidence(
        status="MATCHED" if matches else "NO_MATCH",
        detector_version=configuration.version,
        pattern_ids=patterns,
        supporting_event_ids=support,
    ), tuple(matches)


def session_state(report, context, configuration):
    if report.score is None:
        raise ValueError("Session state requires a complete current action score.")
    scores = [item.score for item in context.recent_actions] + [report.score]
    current = max(scores)
    peak = max(context.previous_peak, current)
    return SessionRisk(
        restriction_status="CONTROL_STATE_STORED_SEPARATELY"
        if getattr(report, "assessment_schema_version", 2) == 3
        else "DYNAMIC_RESTRICTIONS_DEFERRED_PHASE_13",
        action_sequence=report.action_sequence,
        window_actions=configuration.window_actions,
        window_first_action=report.action_sequence - len(scores) + 1,
        window_count=len(scores),
        window_assessment_ids=tuple(
            item.assessment_id for item in context.recent_actions
        )
        + (report.id,),
        current_score=current,
        lifetime_peak=peak,
        current_level=report.configuration.level(current),
        peak_level=report.configuration.level(peak),
    )
