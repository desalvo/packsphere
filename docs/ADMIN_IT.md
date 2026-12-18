# PackSphere — Manuale amministratore

Prima dell’avvio impostare PACKSPHERE_JWT_SECRET di almeno 32 caratteri e BOOTSTRAP_PASSWORD sicura. Eseguire backup consistenti di database e storage. Proteggere TLS e accessi amministrativi, monitorare i volumi. L’amministratore bootstrap è creato solo se il database utenti è vuoto. Non esporre al pubblico senza rate limiting e accounting download robusto.

Versione 0.1.0-r1 · EUPL-1.2


### Distribuzione mirror APT/RPM (0.1.0-r80)
Mirrored APT Release/InRelease/Packages and RPM repodata can be served unchanged from a verified read-only tenant snapshot at `/repositories/mirrors/{tenant}/{mirror}/{path}`. GET and HEAD accept a tenant-scoped `ps_` service token using bearer authentication or HTTP Basic with username `token`; configure credentials in apt auth.conf or DNF configuration instead of embedding them in the URL. No metadata signing, repository metadata regeneration, or OCI mirroring is performed. HTTPS is required for production.


### S3 export source readback / Controllo sorgente S3

`packsphere-s3-recovery export SOURCE /secure/export --verify-source-after` verifies the entire remote object inventory and hashes after exporting. It requires stopped writers and detects some concurrent changes, but cannot make the source snapshot atomic.


### Ripristino atomico dei journal di pubblicazione (r177)
Il worker di recovery delle pubblicazioni elabora ora i journal generici e OCI in un'unica transazione database: tutte le transizioni verificate vengono confermate insieme oppure annullate. Un errore durante la verifica OCI annulla anche le transizioni generiche preparate nello stesso ciclo. Il dry-run esegue un rollback esplicito. La pubblicazione sul filesystem esterno non fa parte della transazione e richiede writer cooperativi e collaudi multinodo.
