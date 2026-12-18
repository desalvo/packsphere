import json
import os
import pytest
from packsphere.oci_mirror_import import ImportErrorOCI, plan_oci_import
from test_r182_oci_layout_verify import fixture_layout


def test_duplicate_index_property_rejected(tmp_path):
    root, _ = fixture_layout(tmp_path)
    index = root / 'index.json'
    data = index.read_text()
    index.write_text(data[:-1] + ',"manifests":[]}' )
    with pytest.raises(ImportErrorOCI, match='Duplicate'):
        plan_oci_import(root)


def test_nonfinite_index_value_rejected(tmp_path):
    root, _ = fixture_layout(tmp_path)
    index = root / 'index.json'
    data = json.loads(index.read_text())
    index.write_text(json.dumps(data)[:-1] + ',"bogus":NaN}')
    with pytest.raises(ImportErrorOCI, match='Non-finite'):
        plan_oci_import(root)


def test_hardlinked_layer_rejected(tmp_path):
    root, layer = fixture_layout(tmp_path)
    os.link(layer, tmp_path / 'alias')
    with pytest.raises(ImportErrorOCI, match='Unsafe|changed'):
        plan_oci_import(root)


def test_hardlinked_index_rejected(tmp_path):
    root, _ = fixture_layout(tmp_path)
    os.link(root / 'index.json', tmp_path / 'alias')
    with pytest.raises(ImportErrorOCI, match='Unsafe'):
        plan_oci_import(root)
