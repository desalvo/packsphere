# Modalità repository obbligatoriamente firmati (r140)

Impostare `PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES=true` e configurare `PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE` con fingerprint GPG completi e verificati. All'inizio della pubblicazione o del rollback, una policy assente o non valida causa il rifiuto dell'operazione. La modalità precedente senza firme rimane disponibile solo quando il controllo rigoroso non è attivato. Configurare la stessa policy su tutti i worker.

La policy non installa né ruota chiavi private: l'ambiente deve gestire keyring GPG e database RPM attendibili. La verifica RPM usa il database dell'host ma non vincola crittograficamente il firmatario di ogni pacchetto al fingerprint completo dei metadati autorizzati. Non certificare le firme end-to-end senza tale controllo e test APT/DNF reali. Rimane separata anche l'atomicità dell'audit.
