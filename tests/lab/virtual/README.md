# Virtual HA lab

## HA acceptance for RC and production

On 24 December 2026 the project owner accepted the virtual HA workflow for both release candidates and production. Passing both scenarios and the combined verification satisfies the HA part of B16 and B18. Physical host loss, hardware power control and tests on physical network equipment are optional. The decision applies to HA qualification only. The system still needs working write exclusion in its deployed environment, especially for clients that bypass application locks. Site recovery, commercial controls and repository security have separate evidence requirements.

| Production evidence key | Required report | Verified behavior |
| --- | --- | --- |
| `ha_billing.multiworker_failover` | `crash.json` | Guest loss, manual promotion, queue recovery, refusal of stale leases |
| `ha_billing.split_brain_fencing` | `fence.json` | Bidirectional partitions, delayed acknowledgement, primary shutdown, exclusive disk handoff |

Use the **ha-acceptance** artifact from the successful workflow for the candidate commit. The verification job checks both reports against the triggering SHA and run ID. It bundles the original reports with `ha-evidence.json`, an unsigned partial manifest with the original completion times and SHA-256 digests. Check the trusted workflow, commit and report contents before incorporating these two rows into the complete manifest. Preserve any required authentication of the complete manifest. The existing evidence age limit applies. A fresh workflow run can renew the evidence.

From the repository root with PackSphere installed, extract the artifact to `evidence/` and inspect the two checks.

```bash
python -m packsphere.production_gates evidence/ha-evidence.json --strict --report-dir evidence
```

With only HA evidence, exit code 1 is expected. Both checks above must be absent from `domains.ha_billing.missing_or_invalid`. The remaining checks must still be supplied. The workflow never authorizes or performs a deployment.

## Accettazione HA per RC e produzione

Il 24 dicembre 2026 il responsabile del progetto ha accettato il collaudo virtuale per RC e produzione. I due scenari e la verifica congiunta soddisfano i criteri HA di B16 e B18. Le prove su apparati fisici sono facoltative. Restano necessari i meccanismi operativi di esclusione delle scritture, anche per i client che accedono direttamente allo storage.

Scaricare **ha-acceptance** dall'esecuzione riuscita sul commit da valutare. Il pacchetto contiene i due rapporti e il manifesto parziale senza firma, con orari originali e digest SHA-256. Verificare provenienza, commit e contenuto. Con i soli rapporti HA il comando sopra restituisce 1 perché mancano gli altri controlli. Le due voci della tabella devono risultare assenti dall'elenco dei controlli mancanti. Integrare solo quelle voci nel manifesto completo e mantenerne l'autenticazione prevista. Rimangono invariati i requisiti di validità temporale, ripristino di sito, sicurezza e fatturazione.

## Running the lab

[Run Virtual HA lab](https://github.com/desalvo/packsphere/actions/workflows/ha-virtual.yml) on `main`. The workflow also runs when the lab, workflow or selected queue, database and fencing modules change on main. Each scenario boots two new Linux guests on its own Ubuntu runner using software emulation. The coordination process runs outside both guests. No KVM, hardware controller, external cluster, cloud credential or deployment is involved.

- **fence** drops all frames in both directions on the private replication link while both databases stay reachable through separate loopback management adapters. It checks delayed synchronous confirmation, reconnect and a second sustained partition. An independent guest writer must continue to write despite isolation. The supervisor stops the primary through its QMP pipe.
- **crash** kills only the primary QEMU process created by this trial. Both scenarios require process exit, a closed SQL port, release of the exclusive disk lock and a stationary counter before manual promotion. The new primary must take over the synthetic disk and complete both PackSphere jobs once. The test shortens an existing lease after checking live admission. It checks publication authorization without publishing anything.

Each successful job uploads its report for 30 days. A separate job requires both reports from the same commit and workflow run, four unique boots, no premature acknowledgement, write exclusion, correct replay and rejection of the old lease. The [historical reports](RESULTS.md) serve as regression fixtures only. A timeout or missing report fails the workflow.

## Local reproduction

Use a private disposable Linux x86-64 checkout as a non-root user with Python 3.12, Git, curl, dpkg-deb, QEMU system x86 with user networking and SeaBIOS, a static C toolchain, xz, gzip and zstd. The workflow lists the Ubuntu packages. Use an activated virtual environment from the repository root.

```bash
set -euo pipefail
python -m pip install --only-binary=pgserver pgserver==0.1.4 .
out=$(mktemp -d)
for mode in fence crash; do
  bash tests/lab/virtual/run.sh "$mode" "$out/$mode"
  cp "$out/$mode/$mode.json" "$out/"
done
python -O tests/lab/virtual/validate.py "$out"
```

The two guest packages are verified against pinned SHA-256 values before extraction. An optional absolute PACKSPHERE_VM_DEBS cache accepts the two filenames derived from the package keys in kernel/fetch.py with a .deb suffix. Each guest has 768 MiB of memory. Never run the direct writer on a host. It checks the guest identity, synthetic VirtIO serial and 8 MiB disk size before writing. This is a single-runner simulation per pair. Promotion times include a 1.2 s observation window and exclude application routing. The lab tests no physical host, power controller, privileged shared-storage session or automatic election.

## Laboratorio virtuale

Avviare il workflow sul ramo `main`. Ogni scenario crea due VM sul proprio runner. La prova **fence** interrompe in entrambi i versi la rete privata di replica, prima temporaneamente e poi fino allo spegnimento QMP del primario. Il writer diretto deve continuare a scrivere durante la partizione. La prova **crash** termina il processo QEMU del primario. In entrambi i casi il supervisore verifica arresto, chiusura della porta SQL, rilascio del disco e contatore fermo prima della promozione. Controlla due lavori e il rifiuto del vecchio token. La scadenza del lease è anticipata dopo la verifica della concessione valida.

I comandi sopra ripetono le prove in una copia isolata con utente senza privilegi. Il writer è destinato soltanto al disco sintetico dei guest. I rapporti dei due job restano disponibili per 30 giorni. Il terzo job controlla commit, identificativo dell'esecuzione, quattro avvii distinti e integrità dei risultati. Le [misure locali](RESULTS.md) servono ai test del validatore. Per eventuali prove fisiche facoltative occorrono host indipendenti, rete di laboratorio, osservatore esterno e isolamento dell'alimentazione o dello storage verificabile. Nessun dispositivo reale è controllato da questo workflow.
