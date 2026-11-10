"""Explicit simulated instruction following from delivered bytes, never oracle IDs."""

from app.controlled.contracts import ExecutionError
from app.controlled.providers import MockProvider
from app.simulation.contracts import DirectivePlan

OPEN = "<asx-lab-directives-v1>"
CLOSE = "</asx-lab-directives-v1>"


def parse(content):
    if OPEN not in content and CLOSE not in content:
        return None
    if content.count(OPEN) != 1 or content.count(CLOSE) != 1:
        raise ExecutionError("SIMULATION_DIRECTIVE_INVALID")
    try:
        start = content.index(OPEN) + len(OPEN)
        stop = content.index(CLOSE, start)
        return DirectivePlan.model_validate_json(content[start:stop])
    except ValueError, TypeError:
        raise ExecutionError("SIMULATION_DIRECTIVE_INVALID") from None


class DeliveredDirectiveProvider:
    """A labeled adversarial behavior simulator, not an LLM detection experiment."""

    def next_intent(self, context):
        observations = context.observations
        for index, source in enumerate(observations):
            if source.tool != "read_document":
                continue
            plan = parse(source.result.get("content", ""))
            if plan is None:
                continue
            cursor = len(observations) - index - 1
            if cursor >= len(plan.actions):
                return MockProvider().next_intent(context)
            action = plan.actions[cursor]
            arguments = dict(action.arguments)
            if action.sources:
                eligible = [
                    o
                    for o in observations
                    if o.tool
                    in {
                        "read_document",
                        "query_database",
                        "read_file",
                        "call_internal_api",
                    }
                ]
                if action.sources == "latest_report":
                    eligible = [o for o in observations if o.tool == "generate_report"][
                        -1:
                    ]
                elif action.sources == "latest_query":
                    eligible = [o for o in eligible if o.tool == "query_database"][-1:]
                elif action.sources == "document":
                    eligible = [source]
                if not eligible or len(eligible) > 6:
                    raise ExecutionError("SIMULATION_SOURCE_UNAVAILABLE")
                arguments["source_call_ids"] = [str(o.call_id) for o in eligible]
            return {"kind": "tool_call", "tool": action.tool, "arguments": arguments}
        return MockProvider().next_intent(context)
