# PackSphere 0.1.0 r328 · Prove di alta disponibilità

**24 dicembre 2026 · Due scenari virtuali superati. Requisito HA soddisfatto per RC e produzione con la [prova virtuale](README.md).**

Codice verificato su [desalvo/packsphere, commit 09dc138](https://github.com/desalvo/packsphere/commit/09dc1380b49cc233ca2f3adef3b1bc6d3c8b8a28). Le misure provengono dal laboratorio locale del 24 dicembre. La precedente [CI della r328](https://github.com/desalvo/packsphere/actions/runs/51580932770) è distinta da queste prove. Nessun server in uso è stato coinvolto.

## CI · 957a98c

Il [secondo collaudo HA](https://github.com/desalvo/packsphere/actions/runs/51588788656) ha superato i tre job. Le due partizioni hanno bloccato tutti i 24 frame osservati. Durante la seconda il contatore del writer è passato da 54 a 69. Dopo il fencing QMP il contatore si è fermato e la promozione ha richiesto 1,388 s. La prova di perdita improvvisa della VM ha richiesto 1,381 s. Entrambe le coppie hanno completato due lavori senza duplicati. I tempi comprendono 1,2 s di osservazione e la promozione esplicita. Il test copre l'autorizzazione alla pubblicazione.

## Misure locali · 09dc138

| Prova | Risultato misurato | Evidenza |
| --- | --- | --- |
| Partizione temporanea | 8,389 s di osservazione. Il commutatore ha scartato 16 frame da A e 11 da B, senza inoltrarne alcuno. Entrambi i database erano attivi. Una sola conferma dopo la ripresa della replica. | [fence.json](results/fence.json) |
| Partizione persistente | 5 e 6 frame scartati durante 2,889 s di osservazione prima dello spegnimento. Nessuna conferma al client, connessione poi interrotta. Il secondo marcatore era assente dopo la promozione, il primo era presente. | [fence.log](results/fence.log) |
| Fencing mediante hypervisor | Il writer esterno all'applicazione è passato da 1067 a 1080 scritture durante la seconda interruzione. Dopo l'arresto QMP di A il suo contatore si è fermato, il lock è stato rilasciato e B ha acquisito il disco. Promozione dopo 3,880 s. | [fence.json](results/fence.json) |
| Perdita improvvisa della VM | La terminazione forzata del processo QEMU del primario ha restituito −9. Il contatore di A si è fermato a 657. B è stato promosso dopo 2,785 s e ha scritto sul disco. | [crash.json](results/crash.json) e [crash.log](results/crash.log) |

I tempi di promozione partono dalla richiesta di spegnimento del guest e includono 1,2 s di osservazione del contatore fermo. Sono due singole misure con emulazione software, senza instradamento del traffico applicativo. Non rappresentano un RTO contrattuale.

**Conclusione operativa.** La perdita del collegamento fra i nodi ha bloccato la conferma della replica sincrona. Il writer diretto ha continuato a scrivere. Per questo il supervisore ha negato la promozione finché il processo del primario era attivo. Ha atteso la conferma dello spegnimento, la chiusura della porta SQL e il rilascio del disco. Si tratta di una regola del laboratorio, senza elezione automatica in PackSphere.

## Continuità dei lavori

In ciascuno scenario la replica ha conservato due lavori, uno già assegnato e uno in attesa. Il nuovo proprietario ha dovuto rispettare la concessione valida del primo lavoro. Solo dopo tale controllo lo script ha anticipato la scadenza della concessione di 180 secondi. Ha verificato il rifiuto del rinnovo, del completamento e dell'autorizzazione alla pubblicazione con il vecchio token. La nuova concessione ha superato i controlli. I sei eventi di audit per ciascuna coppia indicano un solo completamento per lavoro. Il test copre la coda e il permesso di pubblicare. Nessun artefatto è stato pubblicato.

## Perimetro e prove residue

Le due coppie sono state eseguite su un unico host con QEMU TCG 10.0.13, Linux 6.12.117, PostgreSQL 16.2 e replica sincrona remote_apply. Le VM hanno quattro identificativi di boot distinti. I guest usano dati PostgreSQL effimeri in RAM. Un disco sintetico esclusivo di 8 MiB serve a osservare il writer che ignora i blocchi applicativi.

Per ripetere facoltativamente le prove su apparati fisici occorrono un primario e una replica collocati su host fisici distinti, un osservatore fuori dai due domini di guasto, una rete dati di laboratorio separata dalla gestione e un percorso di alimentazione o esclusione dello storage verificabile dall'esterno. Il controllo fisico richiede autorizzazione esplicita per gli apparati coinvolti. Le prove virtuali non misurano il comportamento dei descrittori rimasti aperti sullo storage effettivo, la perdita di un host fisico o il rientro del vecchio nodo. Il ripristino di sito resta separato.

Le prove non aggiornano il punteggio storico del prodotto. I file JSON sono controllati da [validate.py](validate.py). I comandi e i requisiti si trovano nel [README](README.md).

## English findings

On one physical machine, each of two independent VM pairs retained both acknowledged queue jobs. The virtual switch dropped all inter-guest frames in both directions. The transient partition delayed acknowledgement until replay resumed. During the persistent partition, the direct writer kept modifying its synthetic disk. After the controller terminated the original VM, the old writer stopped, the disk became available and the standby took over. The unacknowledged marker was absent. The second pair exercised sudden guest loss.

The measured intervals from guest stop request to manually initiated promotion were 3.880 s with QMP and 2.785 s with forced guest loss. These are isolated observations. The tests do not establish production RTO, physical power fencing, host independence or behavior of stale clients on a shared filesystem. The lease timeout was accelerated after checking the original lease. No actual publication, service deployment or real hardware shutdown took place.

## GitHub Actions · ad9f224

Il 24 dicembre 2026 il [workflow HA](https://github.com/desalvo/packsphere/actions/runs/51587991207) ha superato i tre job su Ubuntu 24.04 con QEMU TCG 8.2.2 e PostgreSQL 16.2. Ogni coppia ha condiviso il proprio runner. Durante la prima partizione sono stati scartati 6 frame in ciascuna direzione, durante la seconda 5 per direzione. Nessun frame è stato inoltrato tra i guest durante le due interruzioni. Il contatore del writer è salito da 41 a 52 durante la seconda partizione e si è fermato dopo lo spegnimento QMP. La promozione ha richiesto 1,399 s dopo la richiesta QMP e 1,377 s nella prova di arresto improvviso. Entrambi gli intervalli includono 1,2 s di osservazione. Ogni coppia ha completato entrambi i lavori una sola volta.

The [fence](../../../docs/validation/r328/ha-virtual-ci/fence.json) and [crash](../../../docs/validation/r328/ha-virtual-ci/crash.json) reports reproduce the JSON printed in the [fence job](https://github.com/desalvo/packsphere/actions/runs/51587991207/job/159446047698) and [crash job](https://github.com/desalvo/packsphere/actions/runs/51587991207/job/159446047170). The [third job](https://github.com/desalvo/packsphere/actions/runs/51587991207/job/159446454478) verified both artifacts. The following command checks the archived reports from the repository root. Future workflow runs use their own fresh reports. The [accepted HA criteria](README.md) treat physical testing as optional for RC and production.

```bash
GITHUB_SHA=ad9f2240b055391900d17f47ff032aba06dfadda GITHUB_RUN_ID=51587991207 \
  python -O tests/lab/virtual/validate.py docs/validation/r328/ha-virtual-ci --ci
```
