# Autenticazione delle evidenze di produzione — r152

Il gate di ammissione può autenticare tutto il JSON delle evidenze tramite HMAC-SHA256 e una chiave condivisa protetta. Il controllo rileva modifiche successive alla firma a identificativi dei verificatori, esiti, date, nomi e digest dei report. Non prova da solo che il verificatore sia indipendente o che i collaudi siano stati realmente eseguiti.

Preparare una chiave casuale di almeno 32 byte, conservata fuori dal repository in un file regolare accessibile solo al proprietario (permessi 0600). Per produrre il manifest firmato utilizzare `packsphere.production_gates.authenticate_evidence(manifest, key_bytes)`. Distribuire la chiave soltanto ai verificatori autorizzati e ai validatori.

Validazione:

`python -m packsphere.production_gates --strict --report-dir /secure/reports --authentication-key-file /secure/private/evidence.key evidence.json`

Gli errori bloccano l'ammissione. Il file chiave deve essere regolare, non simbolico, con permessi 0600 o più restrittivi, e dimensione tra 32 e 4096 byte. La funzione è opzionale per compatibilità: nei deployment produttivi è opportuno renderla obbligatoria. Adottare chiavi distinte per domini di fiducia e una procedura di rotazione controllata, senza inserire i segreti negli archivi o nelle immagini.

Restano aperti: fencing distribuito fisico, backup online coerente, recovery completo, audit transazionale, collaudi reali dei client repository, HA, fatturazione e pagamenti commerciali.
