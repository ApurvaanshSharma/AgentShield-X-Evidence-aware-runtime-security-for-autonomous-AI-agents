"""Exact normalized contributions and half-up rounding with explicit coverage gaps."""

from decimal import Decimal, localcontext
from fractions import Fraction
from uuid import uuid4

from app.authorization.static import digest
from app.risk.calculators import CALCULATORS
from app.risk.models import FEATURES, Assessment, Contribution, Rational


def rounded(value):
    return max(
        0,
        min(
            100,
            (value + Fraction(1, 2)).numerator // (value + Fraction(1, 2)).denominator,
        ),
    )


def components(facts, configuration):
    total = sum(Fraction(value) for value in configuration.weights.values())
    result, known, missing = {}, Fraction(0), Fraction(0)
    for name in FEATURES:
        feature, reason = CALCULATORS[name].calculate(facts)
        weight = Fraction(configuration.weights[name])
        points = 100 * weight * feature / total if feature is not None else None
        if points is None:
            missing += 100 * weight / total
            display = "NOT_EVALUATED"
        else:
            known += points
            with localcontext() as context:
                context.prec = 40
                display = format(
                    Decimal(points.numerator) / Decimal(points.denominator), ".3f"
                )
        result[name] = Contribution(
            feature=Rational.of(feature) if feature is not None else None,
            weight=configuration.weights[name],
            points=Rational.of(points) if points is not None else None,
            display_points=display,
            reason=reason,
        )
    return result, rounded(known), rounded(known + missing)


def validate_assessment(value):
    expected, lower, upper = components(value.facts, value.configuration)
    complete = value.facts.sequence.status != "PENDING_PHASE_11"
    if (
        value.contributions != expected
        or value.facts_sha256 != digest(value.facts.model_dump(mode="json"))
        or value.configuration_sha256
        != digest(
            {
                "configuration": value.configuration.model_dump(mode="json"),
                "model_source_sha256": value.model_source_sha256,
                "provenance_sha256": value.provenance_sha256,
            }
        )
        or value.score_lower != lower
        or value.score_upper != upper
        or value.provisional_score != lower
        or value.score != (lower if complete else None)
        or value.completeness != ("COMPLETE" if complete else "SEQUENCE_PENDING")
        or value.provisional_level != value.configuration.level(lower)
        or value.upper_level != value.configuration.level(upper)
    ):
        raise ValueError("Risk assessment cannot be reproduced from its contributions.")


def assess(
    facts,
    configuration,
    *,
    action_sequence,
    configuration_sha256,
    model_source_sha256,
    provenance_sha256,
):
    contributions, lower, upper = components(facts, configuration)
    complete = facts.sequence.status != "PENDING_PHASE_11"
    return Assessment(
        id=uuid4(),
        action_sequence=action_sequence,
        facts=facts,
        configuration=configuration,
        configuration_sha256=configuration_sha256,
        model_source_sha256=model_source_sha256,
        provenance_sha256=provenance_sha256,
        facts_sha256=digest(facts.model_dump(mode="json")),
        completeness="COMPLETE" if complete else "SEQUENCE_PENDING",
        score=lower if complete else None,
        provisional_score=lower,
        score_lower=lower,
        score_upper=upper,
        provisional_level=configuration.level(lower),
        upper_level=configuration.level(upper),
        contributions=contributions,
    )
