# Importazione verificata di layout OCI — r83

PackSphere può validare e importare un **layout OCI locale** nel registry di un tenant mediante gli endpoint OCI Distribution autenticati. L'importazione è manuale: **non è ancora un mirror automatico schedulato tra registry**. È supportato un solo descrittore radice in `index.json`, anche nel caso di un indice multipiattaforma. I blob passano dalle API native, mantenendo i controlli di quota, autorizzazione e pubblicazione.

```
chmod 600 /secure/packsphere-publish-token
packsphere-oci-layout-import /srv/mirrors/oci-layout https://packsphere.example team image --tag stable --token-file /secure/packsphere-publish-token
```

`--dry-run` convalida ricorsivamente digest e dimensioni prima di ogni scrittura remota. Sono vietati symlink negli oggetti, manifest non ammessi, selezioni radice ambigue, hash alterati, endpoint HTTP non cifrati e redirect con credenziali. Un errore di importazione può lasciare blob già caricati ma non referenziati: occorre usare la manutenzione ordinaria. Non è garantito il rollback degli upload già completati. Il token deve essere limitato al tenant/progetto e conservato in file con permessi restrittivi.

## Esclusione distribuita dei mirror

Il worker della Global Queue acquisisce un **advisory lock PostgreSQL di sessione** basato sul nome del mirror e lo mantiene per l'intera sincronizzazione, in aggiunta al lease del job e al lock POSIX. Due worker con lo stesso nome mirror non possono quindi eseguire contemporaneamente la sincronizzazione con PostgreSQL disponibile. Questa modalità rifiuta SQLite. La caduta della connessione libera il lock: **non è ancora un fencing completo sullo storage**. Restano necessari i test su NFS/CephFS e cluster distribuiti reali.

## Attività rimanenti

Discovery OCI remota, rinnovo automatico credenziali registry, esecuzione dell'import OCI attraverso la coda, selezione multi-tag, download incrementale remoto, fencing della pubblicazione sullo storage condiviso e collaudi multi-nodo non sono chiusi nella r83.


r88: le pubblicazioni rifiutate eliminano soltanto gli snapshot nuovi e non pubblicati; gli snapshot già pubblicati restano disponibili per il recupero.


### Integrità upload vincolata al digest
L’importatore verifica i byte effettivamente inviati al registry e rifiuta oggetti modificati o non sicuri, layer oltre il limite configurato e file token invalidi. La destinazione richiede comunque una verifica indipendente dopo la pubblicazione.

Consultare [limiti dello streaming, replica pianificata e configurazione del realm](OCI_LIFECYCLE.md).
