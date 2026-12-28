"""Comparison tokens with conservative word-form normalization."""

from functools import lru_cache
import re

_TOKEN = re.compile(
    r"(?:[+-]?\s*[$£€¥]\s*[+-]?|[+-]?)\s*\d+(?:[,:/.-]\d+)*"
    r"(?:\s*%|(?:st|nd|rd|th)\b)?|<=|>=|[<>=]|[^\W\d_]+(?:'[^\W\d_]+)?"
)
_FORMS = {
    "is": "be", "are": "be", "were": "was",
    "has": "have", "does": "do", "processed": "process", "processing": "process",
    "requested": "request", "requests": "request", "refunded": "refund",
    "refunding": "refund", "paid": "pay", "pays": "pay", "received": "receive",
    "receives": "receive", "allowed": "allow", "allows": "allow",
    "required": "require", "requires": "require",
    "issued": "issue", "sent": "send", "shipped": "ship", "ships": "ship",
    "non-refundable": "nonrefundable",
}
_PLURALS = {
    word + "s": word for word in (
        "customer", "refund", "day", "week", "month", "year", "hour", "fee",
        "payment", "order", "item", "service", "subscription", "merchant",
        "receipt", "employee", "account", "price", "discount", "application",
        "plan", "invoice", "method", "approval", "reason", "return", "unit",
        "dollar", "euro", "option", "term", "product", "card",
    )
}
_PLURALS.update({"policies": "policy", "companies": "company", "deliveries": "delivery"})
_CONTRACTIONS = {
    "can't": "cannot", "won't": "will not", "isn't": "is not",
    "aren't": "are not", "wasn't": "was not", "weren't": "were not",
    "doesn't": "does not", "don't": "do not", "didn't": "did not",
    "couldn't": "could not", "shouldn't": "should not",
}


def normalize_tokens(text: str) -> tuple[str, ...]:
    """Keep factual values and negation while normalizing common inflections."""
    text = (text.lower().replace("’", "'").replace("−", "-").replace("–", "-")
            .replace("non-refundable", "nonrefundable"))
    text = re.sub(r"\b(?:is|are) (?:allowed|permitted) to\b", "can", text)
    for contraction, expansion in _CONTRACTIONS.items():
        text = re.sub(r"\b" + re.escape(contraction) + r"\b", expansion, text)
    tokens = []
    for word in _TOKEN.findall(text):
        word = re.sub(r"\s+", "", word)
        if word in _FORMS:
            word = _FORMS[word]
        else:
            word = _PLURALS.get(word, word)
        tokens.append(word)
    return tuple(tokens)


@lru_cache(maxsize=16384)
def content_tokens(text: str) -> tuple[str, ...]:
    """Remove articles for matching, retaining qualifiers and word order."""
    # Preserve uppercase A, which may identify a grade or product.
    text = re.sub(r"\b(?:[Tt][Hh][Ee]|[Aa][Nn])\b|\ba\b", " ", text)
    return normalize_tokens(text)
