# Mirror publication journal durability (r111)

After PostgreSQL confirms the publication lease, PackSphere removes the durable publication-intent journal and fsyncs its parent directory **before** snapshot retention cleanup. This makes the journal deletion durable before old generations can be removed. Any failure at the end of the publication barrier leaves the intent in place and blocks later runs pending offline reconciliation.

This ordering reduces crash-recovery ambiguity; it is not physical fencing of a filesystem client that has lost connectivity to PostgreSQL. CephFS/NFS partition tests and storage-enforced fencing are still required before certifying split-brain safety.
