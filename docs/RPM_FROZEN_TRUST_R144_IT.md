# Chiavi RPM congelate durante la verifica (r144)

Durante pubblicazione e rollback con policy delle firme, PackSphere legge ogni chiave pubblica approvata una sola volta attraverso un descrittore che rifiuta i collegamenti simbolici, verifica permessi e dimensione e scrive una copia privata con permessi 0600 nel database RPM temporaneo isolato. Il controllo del fingerprint tramite GPG e l'importazione RPM operano sulla stessa copia. Una modifica al file sorgente tra i due comandi non può quindi cambiare silenziosamente la chiave importata.

Questo non completa la gestione delle chiavi private, il fencing multinodo o la certificazione di compatibilità DNF reale. L'operatore deve distribuire e ruotare le chiavi in modo sicuro e collaudare client reali prima dell'uso produttivo.
