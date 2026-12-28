"""Find relevant sentences and compare their ordered factual wording."""

from dataclasses import dataclass
from difflib import SequenceMatcher

from .claim_extractor import split_assertions
from .text_processor import content_tokens

_NEGATION = {"not", "never", "no", "cannot", "nonrefundable"}
_QUALIFIERS = _NEGATION | {"without", "must", "may", "can", "will"}
_STOP = {"be", "of", "to", "in", "on", "for", "and", "or", "by", "can", "is"}
_PREDICATES = {"be", "was", "can", "cannot", "have", "ship", "pay", "request",
               "process", "close", "cost", "receive", "allow", "require", "issue",
               "send", "arrive", "charge", "take", "expire"}
_IDENTIFIERS = {"product", "plan", "tier", "model", "version", "order", "account",
                "invoice", "ticket", "case", "item", "grade", "sku", "id"}


@dataclass(frozen=True)
class Match:
    evidence: str | None
    kind: str
    reason: str
    score: float = 0.0


def _values(tokens: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(token for token in tokens if any(char.isdigit() for char in token))


def _without_negation(tokens: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(token for token in tokens if token not in _NEGATION)


def _expand_polarity(tokens: tuple[str, ...]) -> tuple[str, ...]:
    replacements = {"cannot": ("can", "not"), "nonrefundable": ("not", "refundable")}
    return tuple(part for token in tokens for part in replacements.get(token, (token,)))


def _is_fact_value(tokens: tuple[str, ...], index: int) -> bool:
    """Avoid treating numbers identifying different entities as conflicting values."""
    return (any(token in _PREDICATES for token in tokens[:index])
            and (index == 0 or tokens[index - 1] not in _IDENTIFIERS))


def compare_sentence(claim: str, evidence: str) -> Match:
    """Compare ordered tokens; similarity ranks candidates but cannot prove support."""
    left, right = content_tokens(claim), content_tokens(evidence)
    if not left or not right:
        return Match(None, "none", "No meaningful comparison text.")
    ratio = SequenceMatcher(None, left, right, autojunk=False).ratio()
    common = (set(left) & set(right)) - _STOP
    if left == right:
        return Match(evidence, "direct", "The ordered wording and factual details match.", 1.0)
    polarity_left, polarity_right = _expand_polarity(left), _expand_polarity(right)
    if (_without_negation(polarity_left) == _without_negation(polarity_right)
            and set(polarity_left) & _NEGATION != set(polarity_right) & _NEGATION):
        return Match(evidence, "conflict", "The reference and claim disagree on negation.", ratio)
    if _values(left) != _values(right) and len(common) >= 2:
        # Compare wording with values masked to distinguish a changed fact from an added detail.
        def mask(tokens: tuple[str, ...]) -> tuple[str, ...]:
            return tuple("<value>" if any(c.isdigit() for c in token) and _is_fact_value(tokens, index)
                         else token for index, token in enumerate(tokens))

        if mask(left) == mask(right):
            return Match(evidence, "conflict", "A number, date, percentage, or amount differs from the reference.", ratio)
    # A complete reference statement followed by an extra detail is only partial.
    if len(right) >= 4 and left[:len(right)] == right:
        extra = left[len(right):]
        if not set(extra) & _QUALIFIERS:
            return Match(evidence, "partial", "The reference establishes the opening statement, but the added detail is unverified.", ratio)
    if len(left) >= 4 and right[:len(left)] == left and right[len(left):][:1] == ("of",):
        return Match(evidence, "partial", "The wording matches, but the claim omits context supplied by the reference.", ratio)
    if len(common) < 2 or ratio < 0.35:
        return Match(None, "none", "No sufficiently related reference sentence.")
    if bool(set(left) & _NEGATION) != bool(set(right) & _NEGATION):
        reason = "The related reference uses different negation; the claim is not established."
    elif _values(left) != _values(right):
        reason = "The related reference has different or missing factual values."
    else:
        reason = "Related words occur, but the reference does not establish the same ordered fact."
    return Match(evidence, "related", reason, ratio)


def find_evidence(claim: str, sentences: list[str]) -> Match:
    """Prefer direct evidence, then partial evidence, then the closest related sentence."""
    matches = []
    for sentence in sentences:
        for clause in dict.fromkeys([sentence, *split_assertions(sentence)]):
            match = compare_sentence(claim, clause)
            matches.append(Match(sentence if match.evidence else None, match.kind, match.reason, match.score))
    if any(match.kind == "direct" for match in matches) and any(match.kind == "conflict" for match in matches):
        conflict = max((match for match in matches if match.kind == "conflict"), key=lambda match: match.score)
        return Match(conflict.evidence, "conflict", "Related reference sentences conflict on this fact. " + conflict.reason, conflict.score)
    priority = {"direct": 3, "partial": 2, "conflict": 1, "related": 1, "none": 0}
    return max(matches, key=lambda match: (priority[match.kind], match.score),
               default=Match(None, "none", "The reference contains no evidence sentences."))
