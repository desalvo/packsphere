# Gate RC r318

NON SUPERATI: suite integrale aggiornata, Ruff/CI verde, PostgreSQL concorrente, S3/OCI recovery, Docker/Podman/K8s, fencing e DR/HA.

B08 non chiusa (ownership CI/OCI e concorrenza PG). B09 non chiusa (recovery crash/S3). B10 non chiusa (DAV/repository, socket, Range OCI e abort).

Validazione locale selettiva r318: 8 test passati, una warning sul segreto JWT di un test preesistente.
