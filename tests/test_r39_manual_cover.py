"""Prevent regressions in the placement of manual cover information."""
from pathlib import Path


def test_manual_cover_information_panel_is_top_aligned():
    source = ''.join((Path(__file__).parents[1] / 'scripts/build_manuals.py').read_text().split()).replace('\"', "'")
    assert 'canvas.rect(0,PAGE_H-panel_h,PAGE_W,panel_h' in source
    assert "canvas.drawString(51*mm,PAGE_H-27*mm,'PackSphere')" in source
    assert 'ifLOGO.exists():' in source
    assert 'Covermetadatamustremainintheupperpanel' in source


def test_manual_release_date_is_derived_from_build_metadata():
    source = ''.join((Path(__file__).parents[1] / 'scripts/build_manuals.py').read_text().split()).replace('\"', "'")
    assert "datetime.strptime(BUILD[:8],'%Y%m%d')" in source