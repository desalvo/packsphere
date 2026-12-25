## Stable r333 · 96 phases

The four clients now also start from [r332](https://github.com/desalvo/packsphere/commit/1086fc1d36f5b9a1446ffa39926b3fc8528730c1). The probe checks the stable channel on r333 and the historical RC channel on r329–r332. Match every package hash across all six paths before selection.

Le prove coprono r327–r332. Per ogni sistema verificare installazione, aggiornamento, ritorno alla revisione di partenza e secondo aggiornamento. Controllare il canale stabile della r333 e le impronte dei tre pacchetti nativi.

## r332 · RC

Add the [r331 baseline](https://github.com/desalvo/packsphere/commit/c0087f5f26b139e453241c9fb866e30099bb9c81) to r327–r330. All four clients exercise installation, upgrade, rollback and re-upgrade for 80 phases in total. The Debian candidate is built once.

La matrice comprende cinque revisioni e quattro client. La CI verifica gli stessi pacchetti su tutti i percorsi.

## r331 · RC

CI adds [r330](https://github.com/desalvo/packsphere/commit/3f8cb2b630575dae75ad164b9263793e6b29141a). Run 64 phases across four historical releases and four clients. Back up SQL and storage before switching registry modes. Disable test payments before rolling back.

La matrice comprende 64 passaggi da quattro revisioni su quattro client. Verificare [i requisiti di ripristino](OPERATIONS_R331_IT.md) prima del downgrade.

## r330 · RC

CI adds [r329](https://github.com/desalvo/packsphere/commit/b261f98049c2ce256f17a6aff7ca16327849cc67) to r327 and r328. Each starting release runs four phases on four clients. Compare the candidate package hashes across all three baselines. Both package jobs verify the installed public trust store during overlap and after retirement with disposable keys.

La CI verifica 48 passaggi sui quattro sistemi partendo da tre revisioni. Richiede gli stessi pacchetti candidati in ogni prova e controlla che una chiave ritirata sia rifiutata. Consultare il risultato del commit scelto prima di installare.

## r329 · RC

The same candidate is tested from both [r327](https://github.com/desalvo/packsphere/commit/4b9f8b1a80693a4c3eea8f69c7c7bcd71869e245) and [r328](https://github.com/desalvo/packsphere/commit/173bb6bfefc14676329a72a602eb115b48bb3dd3). Verify both reports per format. Each signed publication must yield one ledger event and one outbox record even after replay.

La [qualificazione](RC.md) richiede due prove per formato e verifica che gli stessi pacchetti siano usati per entrambi i percorsi di aggiornamento. Le sezioni seguenti descrivono la prova originale da r327.

# PackSphere native package upgrade checks

[CI `049eb45`](https://github.com/desalvo/packsphere/actions/runs/51596932319) · APT and DNF verified signed repositories and completed installation, upgrade, rollback and a second upgrade on Ubuntu 24.04, Debian 13, Rocky Linux 9.9 and 10.2. The tests used a rebuilt r327 baseline and r328 with SQLite in x86-64 containers. PostgreSQL ran separately. [Reports and scope · Rapporti e limiti](validation/r328/RESULTS.md)

The [package jobs](../.github/workflows/ci.yml) rebuild the r327 wheel from [the pinned source](https://github.com/desalvo/packsphere/commit/4b9f8b1a80693a4c3eea8f69c7c7bcd71869e245) and test the current checkout. The baseline uses the original application code with dependencies resolved at build time. The lab tests fresh installs and a supported upgrade path on x86-64.

| Isolated user space | Package manager | Python ABI | Client package |
| --- | --- | --- | --- |
| Ubuntu 24.04 | APT | 3.12 | packsphere-deb |
| Debian 13 | APT | 3.13 | packsphere-debian13 |
| Rocky Linux 9 | DNF | 3.12 installed alongside system Python | packsphere-rpm |
| Rocky Linux 10.2 | DNF | 3.12 | packsphere-rpm |

The Debian packages for both revisions use the Debian interpreter and compatible dependencies. Use the artifact matching the client OS. On EL9 install Python 3.12 alongside the default interpreter. Never change the Python used by the OS package manager.

## What the checks prove

1. On a disposable builder, generate a fresh signing key and publish both package versions in a private PackSphere repository. APT verifies signed release metadata. DNF verifies both repository metadata and the RPM signatures. Only copies of the RPMs are lab-signed. The downloadable packages carry no production signature.
2. Start a fresh container with networking disabled. Install r327 through the signed file repository. Launch the installed CLI under an unprivileged user, create a tenant with a quota and upload a private file over loopback. Stop the application and save a consistent SQLite and file snapshot.
3. Upgrade through the package manager. Check package metadata, launcher, systemd unit file, correct API revision, schema, integrity, private access, login, quota, configuration content and mode 0600. The private file must match byte for byte and deny anonymous access. The SFTP launcher appears on r328.
4. Downgrade the package and restore the pre-upgrade snapshot before starting r327. Verify the original schema, then upgrade and verify again. Operators must plan for any changes made after the snapshot. Restoring it discards later writes unless they are recovered separately.

The CI artifacts `packsphere-upgrade-deb` and `packsphere-upgrade-rpm` contain per-platform phase records and source commits. Require a successful package job and a complete four-phase report before counting a platform as tested. Image preparation and builds need network access. The install clients receive only public keys, the signed generation and probes. Each client uses disposable credentials.

These checks run native userspace binaries inside containers sharing the runner kernel. Boot, systemd activation, site-specific SELinux policy, hardware and production signing are outside this test. PostgreSQL migrations have a dedicated integration job. For a live migration follow the [operator instructions](OPERATIONS_R328_EN.md), quiesce all writers, verify a matching recovery set and retain the prior package. A package downgrade alone cannot reverse database changes.

## Italiano

La [CI dei pacchetti](../.github/workflows/ci.yml) ricostruisce la r327 dal commit indicato sopra e verifica la versione corrente sulle quattro piattaforme x86-64 della tabella. Usare il DEB specifico per la distribuzione. Su EL9 installare Python 3.12 accanto all'interprete di sistema. La preparazione delle immagini e dei pacchetti richiede accesso alla rete.

Ogni client esegue APT o DNF in un contenitore senza rete. APT verifica i metadati firmati. DNF verifica anche la firma dei pacchetti RPM. Le firme di prova riguardano il solo laboratorio. I pacchetti scaricabili non ricevono una firma di produzione.

Il client installa la r327, avvia il programma con un utente senza privilegi, crea uno spazio con quota e carica un file privato. Ad applicazione ferma salva una copia di SQLite e dei dati. Dopo l'aggiornamento controlla la revisione del pacchetto e dell'API, il servizio installato, lo schema, l'integrità dei dati, il login, la quota e la configurazione con segreti e permessi 0600. Verifica sia il contenuto del file sia il rifiuto delle richieste anonime. Ripristina la r327 e la copia precedente, quindi aggiorna nuovamente.

I rapporti `packsphere-upgrade-deb` e `packsphere-upgrade-rpm` contengono le quattro fasi e i commit. Verificare anche l'esito del job. I contenitori condividono il kernel del runner. L'avvio tramite systemd, le regole SELinux del sito e l'hardware richiedono verifiche specifiche. PostgreSQL ha una prova separata. In esercizio seguire le [istruzioni operative](OPERATIONS_R328_IT.md), sospendere tutti i writer e conservare dati, configurazione e pacchetto della stessa versione. Il solo downgrade non ripristina lo schema. Prima del ritorno a una copia precedente, mettere in sicurezza le scritture successive.
