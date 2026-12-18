"""The operator commands must appear in both delivered administrator manuals."""

from pathlib import Path

import pytest
from pypdf import PdfReader


@pytest.mark.parametrize("language", ["EN", "IT"])
def test_administrator_manual_contains_benchmark_workflow(language):
    root = Path(__file__).resolve().parents[1]
    pdf = PdfReader(root / "docs" / f"PackSphere-ADMIN-{language}.pdf")
    text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    for token in (
        "recovery_benchmark run",
        "--budget-seconds",
        "recovery_benchmark verify",
        "recovery_benchmark history",
        "--expected-bundle-sha256",
    ):
        assert token in text
