# PackSphere — Project architecture

Multi-tenant REST API built with FastAPI, SQLAlchemy and PostgreSQL. Each user belongs to one or more tenants through memberships. Metadata is recorded in a database and blobs are stored under tenant-specific roots by SHA-256. In r1 writes are supported through a single application instance. Production deployment requires database migrations, concurrency and recovery hardening.

Version 0.1.0-r1 · EUPL-1.2
