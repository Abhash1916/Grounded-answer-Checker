# Grounded or Not

**Live demo:** [Open Grounded Answer Checker on Vercel](https://grounded-answer-checker-fawn.vercel.app)

A local Python CLI and browser interface that check whether an answer’s claims are supported by a reference document. Each claim receives a verdict, relevant reference evidence when available, and an explanation.

## Problem and approach

An answer can repeat a document’s vocabulary while changing a deadline, reversing who did what, or adding an unsupported condition. This project uses deterministic rules to compare ordered wording and factual details. It is a lightweight baseline and does not perform full semantic entailment.

## Technology stack

Python 3.11+, the standard library and argparse provide the checker and local server. Document import uses pypdf, python-docx and python-pptx. ReportLab generates PDF reports. Pytest is used for testing.

## Features

- Plain-text reference and answer input, directly or from UTF-8 files
- Sentence extraction with basic abbreviation and decimal handling
- Normalization of common word forms while retaining values, negation and qualifiers
- Evidence ranking, checks for changed values and polarity, and conservative handling of compound claims
- Readable terminal output and JSON results
- Offline runtime with no API keys, database or external services
- Local file import for PDF, DOCX, PPTX, TXT, Markdown and CSV
- File replacement and removal, upload progress, and PDF and JSON evaluation downloads

## Architecture

The CLI calls `checker.check_answer`, which extracts reference sentences and answer claims. The matcher compares each claim or apparent independent clause with reference sentences and their eligible clauses. The verdict module combines the match results into an assessment. Dataclasses hold the assessments and summary.

| Module | Responsibility |
| --- | --- |
| `claim_extractor.py` | Sentence and limited clause splitting |
| `text_processor.py` | Comparison token normalization |
| `evidence_matcher.py` | Evidence ranking and factual alignment rules |
| `verdict.py` | Verdict selection and explanations |
| `models.py` | Result dataclasses and verdict values |
| `checker.py` | Evaluation pipeline |
| `main.py` | Argument parsing and output |

## Project structure

```text
src/grounded_checker/
  __init__.py
  checker.py
  claim_extractor.py
  evidence_matcher.py
  verdict.py
  text_processor.py
  models.py
  document_import.py
  reporting.py
web/
  index.html
  styles.css
  app.js
  favicon.svg
examples/
  reference_policy.txt
  supported_case.txt
  unsupported_case.txt
  partial_case.txt
tests/
  conftest.py
  test_checker.py
  test_evidence_matcher.py
  test_edge_cases.py
  test_qa_cli.py
  test_qa_scenarios.py
main.py
web_app.py
requirements.txt
README.md
.gitignore
LICENSE
QA_REPORT.md
```

## Installation

Use Python 3.11 or newer. The requirements file installs the document import libraries and pytest for testing.

On Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Installation of pytest requires access to a package source or a local wheel cache. Running the checker itself requires no internet connection. If Python is installed under a different command, substitute its executable path.

## Usage

The hosted version is available at [Grounded Answer Checker](https://grounded-answer-checker-fawn.vercel.app).
The Vercel deployment uses `app.py` as its Flask entry point. Import the repository into Vercel with the Flask
framework preset, or run `vercel deploy --prod` from the project root after signing in.
Hosted inputs are sent to Vercel for processing. Hosted uploads are limited to 4 MB to fit the default
Vercel Function request limit. The local server supports 10 MB uploads.

### Local browser interface

From the project root, start the standard-library server

```powershell
.\.venv\Scripts\python.exe web_app.py --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Paste the reference and answer or select **Upload file** on either card. Each card uses one source at a time. Uploaded text is shown read-only until you remove or replace the file. Removing it restores the previous manual draft. A failed replacement leaves the previous source intact.

Select **Check Answer** to evaluate the current inputs. The results include an overall verdict and individual assessments. Use **Download report as PDF** or **Export results as JSON** to download the evaluated snapshot. Editing or replacing an input clears stale results. Use **Load example** for a sample or **Reset** to clear the form. Stop the server with Ctrl+C. The server listens only on the loopback interface and is intended for local use.

Uploads support PDF, DOCX, PPTX, UTF-8 or UTF-16 TXT, Markdown and CSV files up to 10 MB. Extracted text must fit the field limit of 100,000 reference characters or 30,000 answer characters. PDFs are limited to 200 pages. Legacy DOC/PPT files must be saved as DOCX/PPTX first. Scanned PDFs and images need OCR before import. Password-protected files are unsupported. The importer extracts text, including Word and slide tables, and does not interpret charts or preserve layout.

On macOS or Linux, use `.venv/bin/python web_app.py --port 8000`. The web interface uses the same `check_answer` function as the CLI. The document import libraries are required for PDF and Office uploads.

The overall verdict is SUPPORTED when every claim is supported, UNSUPPORTED when every claim is unsupported, and PARTIALLY_SUPPORTED otherwise. JSON retains the full text. PDF font coverage depends on the included font and may be limited for some scripts.

### Command line

The examples below use `python` for an available Python 3.11+ executable. You can also use the virtual environment executable shown above.

```sh
python main.py --reference examples/reference_policy.txt --answer "Customers can request a refund within 30 days of purchase."
python main.py --reference examples/reference_policy.txt --answer "Customers can request a refund within 60 days of purchase." --format json
python main.py --reference examples/reference_policy.txt --answer-file examples/partial_case.txt
python main.py --reference-text "Refunds are allowed." --answer "Refunds are allowed."
```

Specify exactly one of `--reference` and `--reference-text`, and exactly one of `--answer` and `--answer-file`. Empty inputs and file errors produce a CLI error.

### Sample output

For the 30-day answer

```text
Total claims: 1
Supported: 1
Partially supported: 0
Unsupported: 0

1. Customers can request a refund within 30 days of purchase.
   Verdict: SUPPORTED
   Evidence: Customers can request a refund within 30 days of purchase.
   Explanation: The ordered wording and factual details match.
```

JSON output includes counts and an `assessments` array. Each assessment contains `claim`, `verdict`, `evidence` and `explanation`. Evidence is null when no sufficiently related sentence is found.

The included policy allows refund requests within 30 days, specifies the original payment method, and makes digital subscriptions non-refundable after the first 7 days. The three answer files demonstrate these results

| File | Expected verdict | Reason |
| --- | --- | --- |
| `supported_case.txt` | SUPPORTED | Matches the 30-day rule |
| `unsupported_case.txt` | UNSUPPORTED | Changes 30 days to 60 |
| `partial_case.txt` | PARTIALLY_SUPPORTED | Adds an unverified five-business-day processing deadline |

## Testing

```sh
python -m pytest -q
```

The suite checks the example verdicts, numerical changes, negation, conflicting evidence, role reversal, scoped conditions, missing evidence, input validation and CLI output.

See [QA_REPORT.md](QA_REPORT.md) for the release audit and customer scenario results.

## Verdict logic

1. Normalize case, punctuation and common inflections. Keep numbers, units, negation and qualifiers.
2. Compare ordered tokens. Similarity helps rank evidence but does not establish support.
3. Treat matching wording and values as direct evidence. Detect certain changes in values or negation as conflicts. A matching opening statement with extra unverified detail, or a claim omitting certain context, can receive partial support.
4. Split apparent independent clauses where possible. All clauses need direct evidence for SUPPORTED. Some established content with remaining unverified content yields PARTIALLY_SUPPORTED. Otherwise the verdict is UNSUPPORTED.
5. Return the most useful single original reference sentence and explain the comparison. Direct evidence that conflicts with another closely aligned reference sentence is treated conservatively.

## Known limitations

- Rules cannot reliably recognize paraphrases, synonyms, pronoun references, complex negation or implicit facts. Even matching wording can depend on context or tense that the rules miss.
- Unicode text is retained, but language-specific grammar and multilingual entailment are not implemented.
- Clause boundaries and abbreviations are heuristic. Conditional wording can prevent splitting, and some multi-claim sentences remain unresolved.
- The matcher does not reason about date arithmetic, unit conversion, numeric ranges or evidence spread across paragraphs. It may miss contradictions expressed in different words.
- Partial support is based on limited wording patterns. An evidence sentence is a pointer for review and may itself be insufficient or contradictory.
- The checker assesses support in the supplied text. It does not verify the reference’s truth or completeness.

## Future improvements

Add a larger labeled evaluation set, measure false positives and negatives by category, and expand tested rules for scoped negation, units and time periods. A future version could add optional local entailment models with calibrated thresholds and human review for uncertain cases.

## License

MIT. See `LICENSE`.
