# Mirror worker fencing / Controllo dei worker

r158 blocco distribuito cooperativo: i worker mirror verificano il PID backend PostgreSQL e il possesso dell’advisory lock prima/dopo l’esecuzione e prima della pubblicazione. La perdita dell’heartbeat impedisce il successo. Non blocca fisicamente writer isolati su CephFS/NFS né garantisce failover multinodo.

Pulizia acquisizione lock mirror (r192)

Se l’identificazione del backend fallisce dopo l’acquisizione del lock advisory, PackSphere esegue rollback e rilascia il lock. Se il rilascio non riesce, invalida la connessione SQLAlchemy, evitando che una connessione con lock residuo torni al pool. Non costituisce fencing fisico CephFS/NFS.


## Revision r193
Gli errori di rilascio o commit del lock advisory PostgreSQL invalidano la connessione, evitando il riutilizzo di una sessione in stato incerto. Non equivale a fencing fisico dello storage.
