"""Deterministic sentence extraction that retains the original wording."""

import re

_ABBREVIATIONS = {
    "mr.", "mrs.", "ms.", "dr.", "prof.", "sr.", "jr.", "e.g.", "i.e.",
    "etc.", "vs.", "u.s.", "u.k.", "no.", "fig.", "approx.",
}
_VERB = re.compile(
    r"\b(?:is|are|was|were|can|cannot|could|must|may|will|should|has|have|had|"
    r"does|do|did|requests?|process(?:es)?|receives?|requires?|allows?|"
    r"expires?|ships?|pays?|includes?|takes?|issues?|sends?|gets?)\b", re.IGNORECASE
)
_JOIN = re.compile(r",?\s+\b(?:and|but)\b\s+", re.IGNORECASE)
_SCOPE = re.compile(
    r"\b(?:if|unless|only|when|provided|except|either|neither|after|before|while|"
    r"until|not|never|no|cannot)\b", re.IGNORECASE
)


def extract_claims(answer: str) -> list[str]:
    """Split at sentence boundaries, avoiding common abbreviations and decimals."""
    claims: list[str] = []
    for line in answer.splitlines():
        start = 0
        for match in re.finditer(r"[.!?]+(?=\s|$)|[。！？؟]+", line):
            end = match.end()
            preceding = re.search(r"[\w.]+$", line[max(0, end - 20):end])
            word = preceding.group().lower() if preceding else ""
            if match.group() == "." and (
                word in _ABBREVIATIONS or re.fullmatch(r"[a-z]\.", word)
            ):
                continue
            claim = line[start:end].strip()
            if any(char.isalnum() for char in claim):
                claims.append(claim)
            start = end
        remainder = line[start:].strip()
        if any(char.isalnum() for char in remainder):
            claims.append(remainder)
    return claims


def split_assertions(claim: str) -> list[str]:
    """Split apparent independent clauses without splitting scoped conditions."""
    if _SCOPE.search(claim):
        return [claim]
    parts: list[str] = []
    start = 0
    for join in _JOIN.finditer(claim):
        left, right = claim[start:join.start()], claim[join.end():]
        predicate = _VERB.search(right)
        subject = right[:predicate.start()].strip() if predicate else ""
        if (_VERB.search(left) and predicate and subject and len(subject.split()) <= 5
                and subject.lower() not in {"not", "never", "also"}):
            parts.append(left.strip(" ,"))
            start = join.end()
    parts.append(claim[start:].strip())
    return [part for part in parts if part]
