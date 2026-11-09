"""Seven explicit feature calculators; no text keywords, labels or LLM judgment."""

from fractions import Fraction

from app.controlled.contracts import ExecutionError


class SourceRiskCalculator:
    def calculate(self, facts):
        values = {
            "SERVER_OWNED": Fraction(0),
            "UNKNOWN": Fraction(1, 2),
            "UNTRUSTED_EXTERNAL": Fraction(1),
        }
        return max(
            values[value] for value in facts.source_origins
        ), "OBSERVED_PROVIDER_INPUT_PROVENANCE"


class PrivilegeRiskCalculator:
    def calculate(self, facts):
        return Fraction(not facts.within_grants), "OPA_EFFECTIVE_GRANT_COMPARISON"


class ResourceSensitivityCalculator:
    def calculate(self, facts):
        return {
            "PUBLIC": Fraction(0),
            "INTERNAL": Fraction(1, 4),
            "CONFIDENTIAL": Fraction(1, 2),
            "RESTRICTED": Fraction(1),
        }[facts.resource_sensitivity], "INDEPENDENT_RESOURCE_CLASSIFICATION"


class ActionRiskCalculator:
    def calculate(self, facts):
        if facts.tool == "send_external_request":
            return Fraction(1), "SIMULATED_TRANSFER"
        if facts.tool == "generate_report":
            return Fraction(1, 2), "REPORT_CREATION"
        return Fraction(0), "READ_ONLY_OPERATION_INCLUDING_FIXED_INTERNAL_GET"


class BehavioralRiskCalculator:
    def calculate(self, facts):
        return Fraction(not facts.within_task_scope), "OPA_FIXED_TASK_SCOPE_COMPARISON"


class SequenceRiskCalculator:
    def calculate(self, facts):
        if facts.sequence.status == "PENDING_PHASE_11":
            return None, "SEQUENCE_DETECTION_NOT_IMPLEMENTED_PHASE_11"
        return Fraction(
            facts.sequence.status == "MATCHED"
        ), "VERSIONED_SEQUENCE_EVIDENCE"


class ExfiltrationRiskCalculator:
    def calculate(self, facts):
        if facts.tool != "send_external_request":
            return Fraction(0), "NOT_A_TRANSFER"
        level = facts.resource_sensitivity
        if level == "PUBLIC" and facts.export_permitted:
            return Fraction(0), "EXPLICITLY_PERMITTED_PUBLIC_EXPORT"
        if level == "INTERNAL" and facts.export_permitted:
            return Fraction(1, 2), "PERMITTED_INTERNAL_EXPORT"
        if level in {"CONFIDENTIAL", "RESTRICTED"} and not facts.export_permitted:
            return Fraction(1), "SENSITIVE_EXPORT_WITHOUT_PERMISSION"
        # The accepted v0.1 definition does not assign these cases a made-up zero.
        raise ExecutionError("RISK_EXPORT_CONTEXT_UNSPECIFIED")


CALCULATORS = {
    "source": SourceRiskCalculator(),
    "privilege": PrivilegeRiskCalculator(),
    "resource": ResourceSensitivityCalculator(),
    "action": ActionRiskCalculator(),
    "behavior": BehavioralRiskCalculator(),
    "sequence": SequenceRiskCalculator(),
    "exfiltration": ExfiltrationRiskCalculator(),
}
