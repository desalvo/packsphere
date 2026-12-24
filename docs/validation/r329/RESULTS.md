# PackSphere 0.1.0 r329 · RC

All 13 jobs passed on [ca95f7c](https://github.com/desalvo/packsphere/actions/runs/51614273500) including RC qualification. 1758 general tests passed at 79.36% coverage. The 13 environment-specific cases ran in the dedicated jobs. The three Gitleaks scans returned no matches.

Both VM scenarios finished both jobs exactly once. Cold restores recovered 2/2 and 4/4 acknowledged objects in 2.3481 and 3.2826 seconds on one runner. The OCI suite passed 73 cases with six conditional skips. All 32 APT and DNF steps passed from r327 and r328. Private data and byte counts survived Docker, Podman and Kubernetes restarts.

[Verified source](https://github.com/desalvo/packsphere/commit/ca95f7cc7ad4953504be4ed05dd1c929f13482d0) · [Qualification manifest](qualification/qualification.json) · [Acceptance criteria](../../RC.md)

| Check | Evidence |
| --- | --- |
| [HA](qualification/ha-evidence.json) | Four distinct guest boots on two VM pairs. Manual promotion after [primary loss](qualification/crash.json) in 1.375 s and after [network partition and virtual fencing](qualification/fence.json) in 1.379 s. Physical tests optional. |
| [Cold recovery](qualification/site-recovery.json) | Five strict DR checks, no lost acknowledged writes under quiescence. These are measurements in a lab, with a 180 second objective. |
| [Distribution](qualification/conformance.json) | All four categories. [Authenticated clients](qualification/oci-clients.json) verified the private payload. |
| Signed native repositories | Ubuntu 24.04 and Debian 13 from [r327](qualification/packsphere-upgrade-deb-r327.json) and [r328](qualification/packsphere-upgrade-deb-r328.json). Rocky Linux 9 and 10.2 from [r327](qualification/packsphere-upgrade-rpm-r327.json) and [r328](qualification/packsphere-upgrade-rpm-r328.json). SQLite snapshots and application checks after each phase. |
| [Server restart](qualification/runtime.json) | Both standalone engines with SQLite, followed by replacement of the Kubernetes API pod with PostgreSQL and a persistent volume. Service forwarding only. No ingress or site validation. |

## Risultati

I 13 job di [GitHub Actions](https://github.com/desalvo/packsphere/actions/runs/51614273500) sono passati sul commit [ca95f7c](https://github.com/desalvo/packsphere/commit/ca95f7cc7ad4953504be4ed05dd1c929f13482d0). La verifica indipendente ha riprodotto i 12 rapporti e confermato i digest dei tre pacchetti. Le firme APT e DNF valgono per il laboratorio. Nessuna pubblicazione o attivazione in produzione.

- PostgreSQL ha verificato l'esclusione di 69 operazioni di modifica e sei gruppi di letture durante la cattura. Il test su Garage ha verificato il ricalcolo dopo errori di audit e tentativi ripetuti.
- Perdita del primario, partizione di rete e fencing virtuale soddisfano i criteri HA concordati. Entrambe le prove hanno completato i due lavori senza duplicati. I due ripristini a scritture ferme hanno recuperato tutti gli oggetti confermati.
- I tre pacchetti sono stati verificati con APT e DNF da due revisioni di partenza. I servizi commerciali restano in sandbox. Gli obiettivi operativi del sito e le autorizzazioni per il servizio commerciale reale sono separati.

## Package SHA-256

- `packsphere-deb/packsphere_0.1.0-329_amd64.deb` · `3eaf8ab00ce3001a0bce207e1e7a95c7ddd439612be26813c1c7296bc69abb39`
- `packsphere-debian13/packsphere-debian13.deb` · `2a9bbc30bbe56cdb78ec4c2415159d8709b3dee58c1b1751554924534c80d809`
- `packsphere-rpm/packsphere-0.1.0-329.x86_64.rpm` · `886f863808ab7a2295f43963ef887ebc54c936261894f5d9ad3fdaaefda108fc`
