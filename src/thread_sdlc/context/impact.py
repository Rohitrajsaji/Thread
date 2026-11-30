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
