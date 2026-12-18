from pathlib import Path
import pytest
from packsphere.repositories import publish, resolve, PublishError


def test_validation(tmp_path):
    with pytest.raises(PublishError):
        publish(tmp_path, 1, "../x", "apt", "stable", "noble", [])
    with pytest.raises(PublishError):
        publish(tmp_path, 1, "example", "oci", "stable", "noble", [("x", tmp_path / "x")])


def test_resolve_path_traversal(tmp_path):
    base = tmp_path / "repositories" / "1" / "myrepo" / "rpm" / "stable" / "el9"
    generation = "a" * 32
    (base / "generations" / generation).mkdir(parents=True)
    (base / "CURRENT").write_text(generation)
    (base / "generations" / generation / "file.txt").write_text("ok")
    assert resolve(tmp_path, 1, "myrepo", "rpm", "stable", "el9", "file.txt").read_text() == "ok"
    with pytest.raises(FileNotFoundError):
        resolve(tmp_path, 1, "myrepo", "rpm", "stable", "el9", "../../../../../../../../etc/passwd")


def test_generation_activation_and_rollback(tmp_path):
    from packsphere.repositories import activate_generation, rollback, repository_lock, resolve_generation

    base = tmp_path / "repositories" / "1" / "proj" / "rpm" / "stable" / "el9"
    first, second = "a" * 32, "b" * 32
    for name in (first, second):
        folder = base / "generations" / name
        folder.mkdir(parents=True)
        (folder / "sample.txt").write_text(name)
        import hashlib

        (folder / "SHA256SUMS").write_text(f"{hashlib.sha256(name.encode()).hexdigest()}  sample.txt\n")
    with repository_lock(base):
        assert activate_generation(base, first)["changed"]
        assert not activate_generation(base, first)["changed"]
        assert activate_generation(base, second)["previous"] == first
    result = rollback(tmp_path, 1, "proj", "rpm", "stable", "el9", first)
    assert result["current"] == first and result["previous"] == second
    assert resolve_generation(tmp_path, 1, "proj", "rpm", "stable", "el9", second, "sample.txt").read_text() == second
    with pytest.raises(FileNotFoundError):
        resolve_generation(tmp_path, 1, "proj", "rpm", "stable", "el9", second, "../../CURRENT")
    with pytest.raises(PublishError):
        rollback(tmp_path, 1, "proj", "rpm", "stable", "el9", "c" * 32)


def test_safe_package_names_and_duplicates(tmp_path):
    from packsphere.repositories import _validate_artifacts

    package = tmp_path / "safe.deb"
    package.write_bytes(b"example")
    _validate_artifacts([("safe.deb", package)], "apt")
    for name in ("../escape.deb", "/abs.deb", "nested/name.deb", "evil.rpm"):
        with pytest.raises(PublishError):
            _validate_artifacts([(name, package)], "apt")
    with pytest.raises(PublishError):
        _validate_artifacts([("safe.deb", package), ("safe.deb", package)], "apt")
    link = tmp_path / "link.deb"
    link.symlink_to(package)
    with pytest.raises(PublishError):
        _validate_artifacts([("link.deb", link)], "apt")


def test_verify_snapshot_checksums(tmp_path):
    import hashlib
    from packsphere.repositories import verify_generation

    gen = "a" * 32
    base = tmp_path / "repo"
    folder = base / "generations" / gen
    folder.mkdir(parents=True)
    file = folder / "package.deb"
    file.write_bytes(b"payload")
    digest = hashlib.sha256(b"payload").hexdigest()
    (folder / "SHA256SUMS").write_text(f"{digest}  package.deb\n")
    assert verify_generation(base, gen)["verified_files"] == 1
    file.write_bytes(b"tampered")
    with pytest.raises(PublishError):
        verify_generation(base, gen)


def test_snapshot_gc_preserves_active_generation(tmp_path):
    from packsphere.repositories import prune_generations

    base = tmp_path / "repo"
    for i, gen in enumerate(("a" * 32, "b" * 32, "c" * 32)):
        p = base / "generations" / gen
        p.mkdir(parents=True)
        (p / "file").write_text(str(i))
    (base / "CURRENT").write_text("a" * 32)
    preview = prune_generations(base, keep=1)
    assert preview["dry_run"]
    assert set(preview["removed"]) == {"b" * 32}
    assert (base / "generations" / ("b" * 32)).exists()
    completed = prune_generations(base, keep=1, dry_run=False)
    assert completed["removed"] == ["b" * 32]
    assert (base / "generations" / ("a" * 32)).exists()
