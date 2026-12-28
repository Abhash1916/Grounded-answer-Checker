"""Command-line entry point for the local answer checker."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from grounded_checker.checker import check_answer
from grounded_checker.models import CheckResult


def render_text(result: CheckResult) -> str:
    """Format an assessment for terminal reading."""
    data = result.to_dict()
    lines = [
        f"Total claims: {data['total_claims']}",
        f"Supported: {data['supported_claims']}",
        f"Partially supported: {data['partially_supported_claims']}",
        f"Unsupported: {data['unsupported_claims']}",
    ]
    for index, assessment in enumerate(result.assessments, 1):
        lines.extend([
            "", f"{index}. {assessment.claim}", f"   Verdict: {assessment.verdict}",
            f"   Evidence: {assessment.evidence or '(none)'}",
            f"   Explanation: {assessment.explanation}",
        ])
    return "\n".join(lines)


def main() -> int:
    # Keep redirected output usable for Unicode on Windows as well as terminals.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Check answer claims against a local reference.")
    reference = parser.add_mutually_exclusive_group(required=True)
    reference.add_argument("--reference", type=Path, help="UTF-8 reference .txt file")
    reference.add_argument("--reference-text", help="Reference text supplied directly")
    answer = parser.add_mutually_exclusive_group(required=True)
    answer.add_argument("--answer", help="Answer text supplied directly")
    answer.add_argument("--answer-file", type=Path, help="UTF-8 answer .txt file")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        reference_text = args.reference.read_text(encoding="utf-8-sig") if args.reference else args.reference_text
        answer_text = args.answer_file.read_text(encoding="utf-8-sig") if args.answer_file else args.answer
        result = check_answer(reference_text, answer_text)
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False) if args.format == "json" else render_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
