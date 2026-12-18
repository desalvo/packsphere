# Criteri di chiusura del disaster recovery (r299)

**Stato: NON CHIUSO.** La sola presenza di lock advisory non impedisce scritture esterne.

## Prerequisiti operativi obbligatori
1. Bloccare tutti i writer, inclusi servizi esterni, processi schedulati, amministratori, accessi diretti a PostgreSQL/POSIX/S3 e job in corso.
2. Verificare con una fonte esterna autorevole il freeze e la sua generazione monotona, per l'intera acquisizione.
3. Abilitare la cattura rigorosa con lock PostgreSQL, inventario locale, configurazione bucket e chiave HMAC protetta.
4. Verificare attestazione, bundle, esportazione S3 e configurazione prima di qualsiasi ripristino.
5. Eseguire ripristino su infrastruttura isolata, senza riattivare writer prima dei controlli di integrità e dei test applicativi.
6. Dimostrare in test reali che i writer cooperanti non scrivono durante la cattura e che gli esterni sono realmente fermati.
7. Eseguire un drill E2E con PostgreSQL, POSIX e S3 reali, crash/failure injection e misurazione RPO/RTO.

Non dichiarare completo il DR finché tutti i gate non sono verificati.
