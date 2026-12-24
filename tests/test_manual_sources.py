from scripts import build_manuals as manuals
import pytest


def test_each_localized_chapter_resolves_once():
    for kind in manuals.KINDS:
        for language in ("IT", "EN"):
            chapters = dict(manuals.chapter_sources(kind, language))
            assert len(chapters) == len(list(manuals.chapter_sources(kind, language)))
            for key, path in chapters.items():
                assert path.stem in (key, f"{key}_{language}")
                assert manuals.read_markdown(path, language)
    assert "MIRROR_AUDIT" in dict(manuals.chapter_sources("USER", "EN"))
    assert "DR_CLOSURE_GATES_R299" in dict(manuals.chapter_sources("ADMIN", "EN"))


def test_missing_localization_blocks_manual(monkeypatch, tmp_path):
    monkeypatch.setattr(manuals, "DOC", tmp_path)
    (tmp_path / "OPERATIONS_R327_EN.md").write_text("only one language")
    with pytest.raises(ValueError, match="OPERATIONS_R327_IT"):
        list(manuals.chapter_sources("USER", "IT"))
