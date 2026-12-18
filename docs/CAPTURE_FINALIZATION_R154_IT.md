# Finalizzazione sicura dell'acquisizione dopo un crash (r154)

L'acquisizione offline coordinata scrive e sincronizza `.capture-incomplete` nella directory di destinazione **prima** dell'esportazione DB/POSIX o S3. La directory viene anch'essa sincronizzata. Dopo la creazione del recovery set, il verificatore indipendente deve restituire `verified: true`; il blocco esterno delle scritture deve ancora essere valido per la stessa generazione e le operazioni devono risultare durevoli. Soltanto allora il marker viene eliminato e la rimozione sincronizzata.

Se un'acquisizione viene interrotta o fallisce, la presenza di `.capture-incomplete` deve comportare il **rifiuto** del recovery. Non eliminare manualmente il marker per eludere la verifica: creare un nuovo set e verificarlo autonomamente. Questi controlli non rendono coerente un backup online: serve comunque un blocco esterno attendibile di tutte le scritture. I collaudi reali multinodo / Ceph RGW rimangono aperti.
