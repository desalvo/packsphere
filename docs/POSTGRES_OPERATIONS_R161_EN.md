# PostgreSQL independent database recovery (r161)

Use `python -m packsphere.postgres_online_backup backup FILE` for an online MVCC-consistent database-only backup, `inspect FILE` for actual archive TOC validation, and `restore FILE --target-database-url postgresql://server/isolated` for a controlled restore into a DBA-prepared empty database. No cross-system S3/POSIX consistency, live activation or automatic removal of existing data. A real PostgreSQL recovery drill is required before production certification.
