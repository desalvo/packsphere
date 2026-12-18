# PackSphere manuals: build and quality control

The PDF manuals are **generated artifacts**, not manually edited files. Run `python scripts/build_manuals.py` after changing `VERSION`, `REVISION` or `BUILD_INFO`, API routes, installation workflows or Markdown reference material. The process produces twelve PDFs, six topics in English and Italian.

The cover uses the approved datacenter/cloud artwork in `assets/manual-cover.jpg`. Each cover and the document-information sheet include release, build identifier, creator Alessandro De Salvo, email braket71@gmail.com, UTC release date, EUPL-1.2 license and GitHub repository https://github.com/desalvo/packsphere.

Each manual includes a dynamically generated table of contents with page numbers, an architecture schematic, workflow directions for its intended role, examples, a current endpoint catalog parsed from the code and the pertinent domain reference material. Schematic illustrations are clearly distinguished from live UI screenshots. UI screenshots should be captured from a functioning test instance when they can be verified; they must never be fabricated.

Before a release run `python scripts/build_manuals.py --check`, `pytest` and `python scripts/check_release.py`. Render the cover, TOC and at least one middle page and check font clipping, page breaks and source freshness. For production documentation, explicitly verify every documented UI workflow on a running deployment. The currently documented features and limitations reflect a development preview; do not claim external-system certification.
