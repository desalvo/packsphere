# PackSphere 0.1.0 · Stable build r333

## First stable release · 25 December 2026

[Download v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) · [Checksums](validation/r333/release/SHA256SUMS) · [Proxmox setup](../packaging/proxmox/README.md) · [Verified assets](validation/r333/release/published.json)

Use `docker pull ghcr.io/desalvo/packsphere:0.1.0` for Linux amd64 or arm64. For Proxmox VE, select the Debian 13 amd64 CT template. Native Ubuntu 24.04 and Debian 13 use distinct DEBs. One RPM supports Rocky Linux 9 and 10 with Python 3.12. All [17 release jobs](https://github.com/desalvo/packsphere/actions/runs/51802762004) passed on the tagged commit.

## Prima versione stabile · 25 dicembre 2026

[Scarica v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) · [Impronte](validation/r333/release/SHA256SUMS) · [Guida Proxmox](../packaging/proxmox/README.md) · [File verificati](validation/r333/release/published.json)

Per Linux amd64 e arm64 eseguire `docker pull ghcr.io/desalvo/packsphere:0.1.0`. Per Proxmox VE usare il template CT Debian 13 amd64. Ubuntu 24.04 e Debian 13 richiedono DEB distinti. Un solo RPM supporta Rocky Linux 9 e 10 con Python 3.12. Tutti i [17 job della release](https://github.com/desalvo/packsphere/actions/runs/51802762004) sono riusciti sul commit del tag.

**Stable build · 100% · 194/194.** All 13 jobs passed on [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). [Verified results, audits and package checksums](validation/r333/RESULTS.md). Deployment is a separate operation.

**Build stabile · 100% · 194/194.** Tutti i 13 job sono passati su [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). [Risultati, audit e impronte dei pacchetti](validation/r333/RESULTS.md). Consultare la pagina della release per lo stato della distribuzione.

25 December 2026 · EUPL-1.2 · Stable distribution. Deployment remains separate.

[Operator guide](OPERATIONS_R333_EN.md) · [Italiano](OPERATIONS_R333_IT.md) · [Manuals](MANUALS.md) · [Acceptance criteria](PRODUCT_STATUS_R332.md)

## First stable build

PackSphere hosts tenant files, APT and RPM repositories and OCI images. It supports POSIX and S3 storage, remote mirroring, scoped credentials, read-only WebDAV and SFTP, usage accounting, audit trails and recovery rehearsals. The product profile includes two independent multi-node VM trials. The initial service is free. Stripe uses a simulated provider during qualification. FatturaPA produces local FPA12 and FPR12 XML only.

## Changes since r332

- Mirror and S3 recovery inventories check path components as they arrive. Both reject file/directory conflicts in either order. FTP listings and S3 prefixes have stricter checks.
- Backup replication reuses one open file for the checksum and each transfer. Package publication computes checksums in bounded memory.
- A successful single backup or audit cycle exits with status zero. Duplicate users and memberships return HTTP 409 with rollback before audit recording.
- The build upgrades cryptography and pip, checks dependencies and includes the current test client transport. CI treats Python deprecation warnings as errors in the general suite.
- Stable qualification requires at least 90% combined statement and branch coverage. It checks the Python wheel and source distribution against the application tree and verifies the native packages against the upgrade runs.

## Review and rollback

Use the qualification artifact from the exact push to main. Check the source SHA, run ID, coverage counts, product score and archive digests. The 96 native phases cover r327–r332 on four client systems. The two DEB builds have different ABIs. Keep each in its original directory. Lab signing identities are temporary. Keep the previous package, configuration and a verified data backup. Review [the upgrade instructions](NATIVE_UPGRADES.md) before rollback.

## Security and dependency review

The local Python 3.12 build with S3 and SFTP resolved 39 external distributions including pip. The pinned inventory passed pip-audit on 25 December 2026. The linked audit also covers the three native packages from this run. Recheck with scripts/runtime_inventory.py and pip-audit when dependencies change. Keep third-party notices and corresponding source materials for LGPL components available before redistribution. The application license is EUPL-1.2. The inventory covers Python distributions and excludes host, container OS and system tool packages.

Bandit reported 2 high and 21 low findings across the application, packaging and scripts. Both high findings concern the import and use of plain FTP. This transport permits anonymous access only and provides no integrity or privacy. Use HTTPS or explicit FTPS with verified certificates. Lower-severity findings include process launchers, XML generation and the literal bearer token type. The checks do not certify infrastructure or authorize production.

# PackSphere 0.1.0 · Preparazione della stabile r333

Il servizio gestisce file, repository APT e RPM, immagini OCI, mirror e accessi in sola lettura tramite WebDAV e SFTP. Il profilo concordato richiede due prove multinodo in VM. Il servizio parte gratuito. Stripe è simulato durante la qualifica. FatturaPA genera XML FPA12 e FPR12 in locale senza invio.

## Novità e verifica

La r333 accelera i controlli sui percorsi dei mirror e dei backup S3 e riduce la memoria durante la replica e il calcolo delle impronte. Backup e audit restituiscono zero dopo un ciclo riuscito. L’API risponde con HTTP 409 per utenti e appartenenze già registrati. La CI verifica le deprecazioni Python nella suite generale e richiede almeno il 90% di copertura combinata di righe e diramazioni.

Verificare commit, identificativo della CI, file di qualifica e impronte prima di usare i pacchetti. Le 96 fasi native coprono sei revisioni di partenza e quattro sistemi. Conservare separatamente i due DEB. La guida operativa descrive le precauzioni per il ripristino.

## Audit

Il controllo locale del 25 dicembre sulle 39 distribuzioni Python esterne non ha trovato vulnerabilità note. Il rapporto collegato documenta anche il controllo dei tre pacchetti nativi della CI. Per la futura distribuzione conservare le licenze dei terzi e il codice sorgente corrispondente dei componenti LGPL. L’inventario esclude sistema operativo e strumenti di sistema. I due avvisi alti di Bandit riguardano FTP anonimo in chiaro. Preferire HTTPS o FTPS. Gli altri 21 avvisi sono di livello basso. Deploy, transazioni reali ed emissione fiscale restano esclusi.
