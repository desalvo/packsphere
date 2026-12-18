"""Guard r110 publication finalization against regression to post-barrier writes."""

from pathlib import Path


def test_state_finalized_under_ownership_barrier():
    source = "".join((Path(__file__).resolve().parents[1] / "packsphere/mirror.py").read_text().split()).replace(
        '"', "'"
    )
    start = source.index("publication_barrier()")
    finish = source.index("exceptBaseException:", start)
    section = source[start:finish]
    assert "_atomic_json(mirror_dir/'state.json',report)" in section
    assert section.index("os.replace(pointer,mirror_dir/'CURRENT')") < section.index(
        "_atomic_json(mirror_dir/'state.json',report)"
    )
    assert "intent_path.unlink" not in section


def test_barrier_checks_lease_after_finalization():
    source = (Path(__file__).resolve().parents[1] / "packsphere/publication_barrier.py").read_text()
    assert (
        source.index("yield")
        < source.index("db.refresh(job)")
        < source.index("_assert_owned(job, token)", source.index("db.refresh(job)"))
    )
