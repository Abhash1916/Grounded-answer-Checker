"""Input, sentence splitting, normalization and CLI error tests."""

from pathlib import Path
import json
import subprocess
import sys

import pytest

from grounded_checker.checker import check_answer
from grounded_checker.claim_extractor import extract_claims
from grounded_checker.text_processor import normalize_tokens

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("reference,answer", [("", "A claim."), ("  ", "A claim."), ("Policy.", "\n ")])
def test_empty_inputs(reference, answer):
    with pytest.raises(ValueError, match="must not be empty"):
        check_answer(reference, answer)


def test_sentence_splitting():
    text = "Dr. Smith paid $3.50. The fee is 2.5%.\n\nNext statement."
    assert extract_claims(text) == ["Dr. Smith paid $3.50.", "The fee is 2.5%.", "Next statement."]
    assert extract_claims("  \n ") == []


def test_normalization_preserves_facts():
    tokens = normalize_tokens("Customers NEVER pay $12.50 on 2025-01-01, only 5% unless told no.")
    for value in ("customer", "never", "$12.50", "2025-01-01", "only", "5%", "unless", "no"):
        assert value in tokens


def test_cli_json_and_errors():
    command = [sys.executable, str(ROOT / "main.py")]
    completed = subprocess.run(command + ["--reference-text", "Refunds are allowed.",
                               "--answer", "Refunds are allowed.", "--format", "json"],
                               capture_output=True, text=True, check=True)
    assert json.loads(completed.stdout)["assessments"][0]["verdict"] == "SUPPORTED"
    missing = subprocess.run(command + ["--reference", str(ROOT / "missing-file.txt"),
                             "--answer", "A claim."], capture_output=True, text=True)
    assert missing.returncode != 0
    assert "error:" in missing.stderr
    empty = subprocess.run(command + ["--reference-text", "Policy.", "--answer", " "],
                           capture_output=True, text=True)
    assert empty.returncode != 0
    assert "Answer text must not be empty" in empty.stderr
