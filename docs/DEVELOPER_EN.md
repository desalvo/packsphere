# PackSphere — Developer manual

Install with pip install -e .[dev]. Run ruff check . and pytest --cov=packsphere --cov-fail-under=70. Use factory create_app(Settings(...)) in integration tests. Commit messages are one-line English sentences. Future artifact adapters must implement validation, immutable staging and publication.

Version 0.1.0-r1 · EUPL-1.2
