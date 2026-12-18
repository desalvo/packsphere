"""Preview utility must preserve fixture-import text exactly."""
from scripts.ruff_fixture_preservation import transform


def test_fixture_import_round_trip():
    source = "from test_core import client, auth  # pytest fixture\nimport os\n"
    masked = transform(source, restore=False)
    assert "from test_core import" not in masked
    assert transform(masked, restore=True) == source


def test_nonfixture_import_is_not_protected():
    source = "from packsphere.db import Tenant\n"
    assert transform(source, restore=False) == source


def test_foreign_import_is_not_protected():
    source = "from unrelated_module import helper\n"
    assert transform(source, restore=False) == source


def test_pytest_module_with_multiple_imports_round_trip():
    source = ("from test_billing_receipts import db, draft\n"
              "from test_billing_batch import ready, entries\n"
              "def check():\n    return 1\n")
    assert transform(transform(source, restore=False), restore=True) == source
