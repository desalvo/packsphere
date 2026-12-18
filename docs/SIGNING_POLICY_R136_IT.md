# Rotazione delle chiavi attendibili dei repository (r136)

`SigningPolicy(active=frozenset({...}), retired=frozenset({...}))` valida fingerprint esadecimali di 40/64 caratteri forniti dall'amministratore. `verify_repository_signatures(..., policy=policy)` controlla le firme dei metadati tramite il keyring GnuPG locale e rifiuta chiavi non attive o revocate. Per APT, Release.gpg e InRelease devono avere lo stesso firmatario. RPM repomd.xml.asc utilizza la medesima policy.

Per ruotare le chiavi, distribuire una policy fidata che contenga sia la vecchia sia la nuova chiave, aggiornare client e publisher e poi revocare la vecchia. Non ricavare mai l'insieme delle chiavi attendibili da artefatti scaricati. Questa implementazione non distribuisce chiavi pubbliche, non gestisce chiavi private, non verifica le firme dei singoli pacchetti RPM e non impone automaticamente la policy su tutte le pubblicazioni: tali integrazioni devono essere collaudate separatamente prima della produzione.
