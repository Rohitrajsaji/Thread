from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from thread_sdlc.config.models import RulesMap
from thread_sdlc.context.impact import impact

PILOT = Path(__file__).resolve().parents[2] / "benchmarks/portable_sdlc/pilot"


@pytest.mark.parametrize(("question", "expected"), [
    ("Prevent a second shipment confirmation.", {"BR-17", "BR-18"}),
    ("What changes for DISPATCH?", {"BR-17", "BR-18"}),
    ("Please adjust shipmentless reports.", set()),
    ("Explain payroll.", set()),
])
def test_grounding_eval(question, expected):
    mapping = RulesMap.model_validate(yaml.safe_load((PILOT / "rules-map.yaml").read_text()))
    result = impact(question, mapping)
    assert set(result["rules"]) == expected
    assert result["status"] == ("matched" if expected else "no_match")


def test_ambiguous_glossary_abstains():
    concept = {"aliases": ["stock"], "rules": ["R"]}
    mapping = RulesMap.model_validate({"concepts": {"Parts": concept, "Equity": concept}, "rules": {"R": {}}})
    assert impact("explain stock", mapping)["status"] == "clarify"


def test_missing_requirement_rejected():
    with pytest.raises(ValidationError):
        RulesMap.model_validate({"concepts": {"Dispatch": {"rules": ["missing"]}}})


def test_plan_eval_catches_omitted_rules_and_invented_tests():
    from thread_sdlc.context.impact import evaluate_plan

    mapping = RulesMap.model_validate(yaml.safe_load((PILOT / "rules-map.yaml").read_text()))
    wrong = evaluate_plan("confirm shipment", mapping, {"BR-17": ["made_up"], "BR-99": []})
    assert not wrong["passed"]
    assert wrong["missing_rules"] == ["BR-18"]
    assert wrong["unexpected_rules"] == ["BR-99"]
    assert wrong["test_differences"]["BR-17"]["unexpected"] == ["made_up"]
    approved = {k: v.test_nodeids for k, v in mapping.rules.items()}
    assert evaluate_plan("confirm shipment", mapping, approved)["passed"]
    assert not evaluate_plan("payroll", mapping, {})["passed"]
