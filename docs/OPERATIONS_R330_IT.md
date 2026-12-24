# PackSphere 0.1.0 r330 · Operazioni

## Analizzare un’attività fallita

Aprire Operazioni e filtrare la coda per stato. Usare Precedenti per consultare le attività meno recenti e Più recenti per tornare all’inizio. Un amministratore può annullare una richiesta in coda. Un’attività in corso conserva la prenotazione fino al completamento o alla scadenza. Dopo aver individuato la causa, valutare se riprovare un’attività del worker.

Un’operazione diretta potrebbe avere già scritto i dati anche se la risposta è andata persa. Controllare generazione, digest o integrità del backup e i relativi eventi di audit. A verifica conclusa, confermare la presa in carico dell’errore. Il registro conserva l’identità dell’amministratore e il numero dell’attività. La conferma non ripete la scrittura e non registra un successo. Se occorre intervenire, riconciliare i dati prima di avviare una nuova richiesta.

## Monitoraggio e aggiornamenti

L’endpoint autenticato /metrics espone indicatori distinti per gli errori aperti e quelli diretti presi in carico. Controllare gli avvisi attivi anche quando l’API risponde. Custodire le credenziali di monitoraggio su infrastrutture fidate.

Verificare il backup e fermare tutte le scritture prima di cambiare versione. Aggiornare insieme API e worker. La revisione 330 mantiene lo schema della r329. Prima di installare, controllare il rapporto di qualificazione RC per la revisione e il commit esatti. Il laboratorio usa HA virtuale e commercio simulato. Non effettua pagamenti né emette documenti fiscali.
