# Release QA report

## Status

**PASS WITH LIMITATIONS** — The local CLI and tested verdict rules pass on Windows with Python 3.14.2. The deterministic matcher has documented semantic limitations. macOS and Linux were not tested.

## Verification

- A fresh temporary copy and virtual environment were created. Installing `requirements.txt` succeeded, and `pip check` reported no broken requirements.
- `python -m pytest -v` collected and passed 53 tests, with zero failures or skips.
- All README Windows usage variants were executed, including text, JSON, direct input and file input. The three supplied examples returned their expected verdicts.
- CLI subprocess tests covered missing and invalid arguments, missing paths, directory paths, empty inputs, invalid UTF-8 and redirected Unicode output. Invalid inputs returned exit code 2 without tracebacks.
- Larger inputs included a 1,000-sentence reference and a 30-claim answer. A separate timing probe evaluated 30 claims against 1,000 sentences in approximately 2.8 seconds on the test machine. This is a single observation, not a performance guarantee.
- A disposable environment ran `pip-audit -r requirements.txt` and reported no known vulnerabilities for the resolved requirements. The audit is time-sensitive and does not guarantee future safety.

## Defects found and corrected

| Defect | Cause and correction | Regression coverage |
| --- | --- | --- |
| False support for different non-Latin locations | The tokenizer discarded non-ASCII letters. It now retains Unicode words. | Unicode location and matching scenarios |
| False conflict between different products | Numeric masking treated product identifiers as values. Conflict checks now restrict masking to likely factual values. | Different-product and long-reference scenarios |
| Missing grade identifier | Article removal discarded uppercase A. It is now retained. | Grade scenario |
| Redirected Unicode output crashed on Windows | The default pipe encoding could not encode the output. CLI streams now use UTF-8. | Redirected Unicode CLI test |
| Punctuation-only claims were emitted | Sentence extraction accepted punctuation as a statement. It now ignores such fragments and rejects inputs without text. | Punctuation boundary test |
| Added conditions were not identified as partial | The prefix rule rejected all added conditions. It now allows unverified conditions to be marked partial while retaining negation checks. | Invented-condition scenario |

## Remaining limitations

The matcher uses ordered wording and a small set of rules. It can miss valid paraphrases and complex contradictions, and it cannot reliably infer meaning across sentences or languages. Evidence may require human review. Long documents and many claims increase processing time. The application checks the supplied reference and cannot verify its truth.

## Release and publication

The project is prepared for a local Git commit. No GitHub remote was configured during the audit. No code was pushed and no deployment was created. A public repository and publication require owner approval. The application is a CLI and has no browser interface or live URL.

## Installation and execution

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --reference examples/reference_policy.txt --answer "Customers can request a refund within 30 days of purchase."
.\.venv\Scripts\python.exe -m pytest -v
```

## Customer scenario results

Each scenario is independently asserted in `tests/test_qa_scenarios.py`. Input errors are expected to raise `ValueError`.

| Scenario | Expected | Actual |
| --- | --- | --- |
| supported | SUPPORTED | SUPPORTED |
| fabricated | UNSUPPORTED | UNSUPPORTED |
| partial | PARTIALLY_SUPPORTED | PARTIALLY_SUPPORTED |
| refund-period | UNSUPPORTED | UNSUPPORTED |
| amount | UNSUPPORTED | UNSUPPORTED |
| percentage | UNSUPPORTED | UNSUPPORTED |
| contradiction | UNSUPPORTED | UNSUPPORTED |
| negation | UNSUPPORTED | UNSUPPORTED |
| missing | UNSUPPORTED | UNSUPPORTED |
| invented-condition | PARTIALLY_SUPPORTED | PARTIALLY_SUPPORTED |
| multiple | SUPPORTED, UNSUPPORTED | SUPPORTED, UNSUPPORTED |
| reversed-roles | UNSUPPORTED | UNSUPPORTED |
| empty-reference | ValueError | ValueError |
| long-reference | SUPPORTED | SUPPORTED |
| ambiguous | UNSUPPORTED | UNSUPPORTED |
| date | UNSUPPORTED | UNSUPPORTED |
| business-days | UNSUPPORTED | UNSUPPORTED |
| paraphrase | SUPPORTED | SUPPORTED |
| different-product | UNSUPPORTED | UNSUPPORTED |
| grade | UNSUPPORTED | UNSUPPORTED |
| unicode-location | UNSUPPORTED | UNSUPPORTED |
| unicode-match | SUPPORTED | SUPPORTED |
| spanish-negation | UNSUPPORTED | UNSUPPORTED |
| conflicting-policy | UNSUPPORTED | UNSUPPORTED |
| different-deadline | UNSUPPORTED | UNSUPPORTED |
| extra-deadline | PARTIALLY_SUPPORTED | PARTIALLY_SUPPORTED |
| empty-answer | ValueError | ValueError |
