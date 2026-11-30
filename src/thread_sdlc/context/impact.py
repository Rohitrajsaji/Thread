"""Resolve reviewed business vocabulary to deterministic acceptance evidence."""
import re
from thread_sdlc.config.models import RulesMap


def words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def impact(question: str, mapping: RulesMap) -> dict:
    query = " " + words(question) + " "
    terms = {}
    for concept, entry in mapping.concepts.items():
        for term in (concept, *entry.aliases):
            token = words(term)
            if token and " " + token + " " in query:
                terms.setdefault(token, set()).add(concept)
    ambiguous = {term: sorted(names) for term, names in terms.items() if len(names) > 1}
    if ambiguous:
        return {"status": "clarify", "terms": ambiguous, "rules": {}}
    matched = sorted({name for names in terms.values() for name in names})
    ids = sorted({key for name in matched for key in mapping.concepts[name].rules})
    return {
        "status": "matched" if matched else "no_match",
        "concepts": {name: mapping.concepts[name].sources for name in matched},
        "rules": {key: {"description": mapping.rules[key].description,
                        "expected_tests": mapping.rules[key].test_nodeids} for key in ids},
    }


def evaluate_plan(question: str, mapping: RulesMap, proposed: dict) -> dict:
    """Compare an agent's proposed rule-to-test links with a reviewed revision."""
    expected = impact(question, mapping)
    if expected["status"] != "matched":
        return {"passed": False, "status": expected["status"]}
    if not isinstance(proposed, dict) or not all(
        isinstance(rule, str) and isinstance(tests, list) and all(isinstance(t, str) for t in tests)
        for rule, tests in proposed.items()
    ):
        raise ValueError("Expected an object mapping each proposed rule ID to a list of test IDs")
    required = expected["rules"]
    missing_rules = sorted(required.keys() - proposed.keys())
    extra_rules = sorted(proposed.keys() - required.keys())
    differences = {}
    for rule in required.keys() & proposed.keys():
        wanted = set(required[rule]["expected_tests"])
        actual = set(proposed[rule])
        if wanted != actual:
            differences[rule] = {"missing": sorted(wanted - actual), "unexpected": sorted(actual - wanted)}
    return {"passed": not (missing_rules or extra_rules or differences), "status": "evaluated",
            "missing_rules": missing_rules, "unexpected_rules": extra_rules, "test_differences": differences}
