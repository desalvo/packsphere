"""Manual validation must remain effective under python -O (asserts removed)."""

import ast
import inspect
import sys

import pytest

from scripts import build_manuals as manuals


def test_manual_validation_uses_no_optimization_sensitive_assert():
    for target in (manuals.main, manuals.build):
        syntax = ast.parse(inspect.getsource(target))
        assert not any(isinstance(item, ast.Assert) for item in ast.walk(syntax))


def test_manual_check_rejects_short_document(monkeypatch, tmp_path):
    import pypdf

    class ShortPdf:
        def __init__(self, _file):
            self.pages = [object()]

    monkeypatch.setattr(pypdf, "PdfReader", ShortPdf)
    monkeypatch.setattr(manuals, "DOC", tmp_path)
    monkeypatch.setattr(sys, "argv", ["build_manuals.py", "--check"])
    with pytest.raises(ValueError, match="at least five pages"):
        manuals.main()


def test_manual_check_rejects_missing_metadata(monkeypatch, tmp_path):
    import pypdf

    class Page:
        def extract_text(self):
            return "document body without required metadata"

    class MetadataFreePdf:
        def __init__(self, _file):
            self.pages = [Page()] * 5

    monkeypatch.setattr(pypdf, "PdfReader", MetadataFreePdf)
    monkeypatch.setattr(manuals, "DOC", tmp_path)
    monkeypatch.setattr(sys, "argv", ["build_manuals.py", "--check"])
    with pytest.raises(ValueError, match="required release metadata missing"):
        manuals.main()
