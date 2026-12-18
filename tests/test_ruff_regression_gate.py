"""Verify baseline gate with synthetic Ruff diagnostics, without invoking Ruff."""

from collections import Counter

from scripts.ruff_regression_gate import verify


def test_identical_baseline_is_accepted():
    original = Counter({("src/a.py", "E701", "Multiple statements"): 2})
    assert verify(original, original) == []


def test_decreased_legacy_count_is_accepted():
    original = Counter({("src/a.py", "E701", "Multiple statements"): 2})
    assert verify(original, Counter({("src/a.py", "E701", "Multiple statements"): 1})) == []


def test_new_issue_in_other_file_is_rejected():
    original = Counter({("src/a.py", "E701", "Multiple statements"): 2})
    assert "src/b.py [E701]" in verify(original, Counter({("src/b.py", "E701", "Multiple statements"): 1}))[0]


def test_new_issue_type_is_rejected():
    original = Counter({("src/a.py", "E701", "Multiple statements"): 1})
    assert "F821" in verify(original, Counter({("src/a.py", "F821", "Undefined name"): 1}))[0]


def test_increase_in_existing_issue_is_rejected():
    original = Counter({("src/a.py", "E701", "Multiple statements"): 1})
    assert "+1 new" in verify(original, Counter({("src/a.py", "E701", "Multiple statements"): 2}))[0]


def test_f811_json_message_normalization():
    from scripts.ruff_regression_gate import diagnostics

    raw = [
        {
            "filename": "tests/test_audit.py",
            "code": "F811",
            "message": "Redefinition of unused `client` from line 3: `client` redefined here",
        }
    ]
    result = diagnostics(raw)
    assert any(k[1:] == ("F811", "Redefinition of unused `client` from line *") for k in result)
