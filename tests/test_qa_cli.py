"""Exercise real CLI processes, encodings and larger inputs."""

import json
from pathlib import Path
import subprocess
import sys

from grounded_checker.checker import check_answer
from grounded_checker.claim_extractor import extract_claims
from grounded_checker.models import Verdict

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(ROOT / "main.py"), *args],
                          capture_output=True, encoding="utf-8")


def test_invalid_arguments_and_files(tmp_path):
    for args in [(), ("--format", "xml"), ("--reference", str(tmp_path), "--answer", "A claim."),
                 ("--reference", str(tmp_path / "missing.txt"), "--answer", "A claim."),
                 ("--reference-text", "Policy.", "--answer", ""),
                 ("--reference-text", "Policy.", "--answer", "Claim.", "--format", "xml")]:
        result = run_cli(*args)
        assert result.returncode == 2
        assert "error:" in result.stderr
        assert "Traceback" not in result.stderr


def test_invalid_utf8_file(tmp_path):
    reference = tmp_path / "bad.txt"
    reference.write_bytes(b"\xff")
    result = run_cli("--reference", str(reference), "--answer", "A claim.")
    assert result.returncode == 2
    assert "error:" in result.stderr


def test_unicode_redirected_output(tmp_path):
    reference = tmp_path / "référence.txt"
    reference.write_text("退款可用。返金可能。", encoding="utf-8")
    result = run_cli("--reference", str(reference), "--answer", "退款可用。返金可能。", "--format", "json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["supported_claims"] == 2
    assert data["assessments"][0]["evidence"] == "退款可用。"


def test_punctuation_and_sentence_boundaries():
    assert extract_claims("...  !  Dr. Lee paid $3.50. Rate: 2.5%. On 2025-01-01.") == [
        "Dr. Lee paid $3.50.", "Rate: 2.5%.", "On 2025-01-01."
    ]
    assert extract_claims("第一句。第二句！") == ["第一句。", "第二句！"]


def test_long_answer():
    reference = " ".join(f"Product {i} ships within 3 days." for i in range(100))
    answer = " ".join(f"Product {i} ships within 3 days." for i in range(30))
    result = check_answer(reference, answer)
    assert len(result.assessments) == 30
    assert all(item.verdict == Verdict.SUPPORTED for item in result.assessments)
