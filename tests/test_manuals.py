"""Release and documentation generation contract."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TYPES = ("USER", "ADMIN", "DEPLOYMENT", "DEVELOPER", "SECURITY", "PROJECT")


def test_generator_exists_and_is_source_driven():
    code = (ROOT / "scripts" / "build_manuals.py").read_text()
    assert "TableOfContents" in code
    assert "multiBuild(story)" in code
    assert "ROOT/'BUILD_INFO'" in "".join(code.split()).replace('"', "'")
    assert "def endpoints()" in code
    assert "manual-cover.jpg" in code


def test_manual_pair_exists_for_each_role():
    for kind in TYPES:
        for language in ("EN", "IT"):
            path = DOCS / f"PackSphere-{kind}-{language}.pdf"
            assert path.is_file(), str(path)
            assert path.stat().st_size > 50_000, str(path)


def test_bilingual_document_sources_have_real_content():
    assert (DOCS / "AUDIT_EN.md").stat().st_size > 300
    assert (DOCS / "DEPLOYMENT_EN.md").stat().st_size > 500
    assert (DOCS / "OCI_IT.md").stat().st_size > 300


def test_pdf_metadata_and_substantial_pages():
    from pypdf import PdfReader

    version = (ROOT / "VERSION").read_text().strip()
    revision = (ROOT / "REVISION").read_text().strip()
    build = (ROOT / "BUILD_INFO").read_text().strip()
    for kind in TYPES:
        for lang in ("EN", "IT"):
            file = DOCS / f"PackSphere-{kind}-{lang}.pdf"
            pdf = PdfReader(str(file))
            assert len(pdf.pages) >= 5, str(file)
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            assert len(text) > 2000
            for expected in (
                f"{version}-r{revision}",
                build,
                "Alessandro De Salvo",
                "braket71@gmail.com",
                "https://github.com/desalvo/packsphere",
            ):
                assert expected in text, (str(file), expected)
            assert not re.search(r"0\.1\.0-r1(?!\d)", text)
