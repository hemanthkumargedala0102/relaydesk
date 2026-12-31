"""Conservative extraction. Every accepted field points into the raw message."""
from __future__ import annotations

import re
from collections import defaultdict

from .domain import Candidate, Evidence

REFERENCE = re.compile(r"\bSV[- ]?\d{4}\b", re.I)
SITES = ("Indiranagar", "Whitefield", "Koramangala", "HSR Layout", "Jayanagar")
SYMPTOMS = {
    "not cooling": r"not cooling|no cooling|isn't cooling|not getting cold|stopped cooling|warm fridge|fridge is warm",
    "water leakage": r"leak(?:ing|age|s)?|water dripping|dripping water",
    "no power": r"no power|won't (?:start|turn on)|not turning on|dead unit|doesn't start|not switching on|not powering on",
    "noise": r"loud noise|rattling|buzzing|strange noise|making noise",
    "overheating": r"overheat(?:ing|s)?|too hot|getting hot",
    "smoke": r"\bsmoke\b|\bsmoking\b",
    "sparks": r"\bsparks?\b|\bsparking\b",
    "burning smell": r"burning smell|smell of burning|smells burnt",
    "electric shock": r"electric shock|got a shock|gave (?:me|us) a shock",
    "fire": r"\b(?:caught fire|on fire|flames)\b",
    "error code": r"\berror(?: code)?\s+[A-Z0-9]{2,8}\b",
}
HAZARDS = {"smoke", "sparks", "burning smell", "electric shock", "fire"}
INTENTS = {
    "repair": r"repair|fix(?: it)?|technician|service visit|send someone",
    "reschedule": r"reschedul(?:e|ing)|move (?:the )?(?:visit|appointment)|change (?:the )?(?:visit|appointment)",
    "status": r"status|any update|when will|follow up|follow-up",
    "cancel": r"cancel(?: the visit| appointment)?",
}
WINDOW = re.compile(
    r"\b(?:today|tomorrow|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
    r"(?:\s+(?:morning|afternoon|evening|after\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?|before\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?))?"
    r"|\b(?:after|before)\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)\b", re.I
)
# Negations are intentionally narrow; ambiguity should be reviewed, not silently fixed.
NEGATION = re.compile(r"(?:\bno\s+|\bnot\s+|\bwithout\s+|\bnever\s+|\bno signs? of\s+)$", re.I)


def normalize_reference(quote: str) -> str:
    return "SV-" + re.sub(r"\D", "", quote)


def mentions(text: str) -> list[Evidence]:
    found: list[Evidence] = []

    def add(field, value, match):
        found.append(Evidence(field=field, value=value, quote=match.group(),
                              start=match.start(), end=match.end(), origin="rules"))

    for match in REFERENCE.finditer(text):
        add("reference", normalize_reference(match.group()), match)
    for field, terms in (("symptom", SYMPTOMS), ("intent", INTENTS)):
        for label, pattern in terms.items():
            for match in re.finditer(pattern, text, re.I):
                if field == "symptom" and label in HAZARDS and NEGATION.search(text[max(0, match.start()-25):match.start()]):
                    continue
                add(field, label, match)
    for site in SITES:
        for match in re.finditer(r"\b" + re.escape(site) + r"\b", text, re.I):
            add("site", site, match)
    for match in WINDOW.finditer(text):
        add("window", match.group().strip().lower(), match)
    return sorted(found, key=lambda e: (e.start, e.field, e.end))


def ground(text: str, candidates: list[Candidate], rules: list[Evidence]) -> tuple[list[Evidence], int]:
    """Verify exact quote and canonical mapping; reject model guesses, not just bad JSON."""
    accepted: list[Evidence] = []
    rejected = 0
    for candidate in candidates:
        # Free-text context is retained verbatim as untrusted customer context.
        if candidate.field == "context":
            offset = text.find(candidate.quote)
            if candidate.value == candidate.quote and offset >= 0 and 8 <= len(candidate.quote) <= 120:
                accepted.append(Evidence(**candidate.model_dump(), start=offset,
                                         end=offset+len(candidate.quote), origin="model"))
            else:
                rejected += 1
            continue
        # All accepted canonical mappings must have independently supported source spans.
        matches = [e for e in rules if e.field == candidate.field and e.value == candidate.value
                   and e.quote == candidate.quote and text[e.start:e.end] == candidate.quote]
        if not matches:
            rejected += 1
            continue
        e = matches[0]
        accepted.append(e.model_copy(update={"origin": "model"}))
    return accepted, rejected


def merge(rule_evidence: list[Evidence], model_evidence: list[Evidence]) -> list[Evidence]:
    # The independently extracted conflict/hazard evidence must never be suppressed by a model.
    key = lambda e: (e.field, e.value, e.start, e.end)
    all_evidence = {key(e): e for e in rule_evidence}
    all_evidence.update({key(e): e for e in model_evidence})
    return sorted(all_evidence.values(), key=lambda e: (e.start, e.field, e.end))


def group(evidence: list[Evidence]) -> dict[str, list[str]]:
    fields: dict[str, list[str]] = defaultdict(list)
    for e in evidence:
        if e.value not in fields[e.field]:
            fields[e.field].append(e.value)
    return dict(fields)
