# Integrità dell'acquisizione coordinata, r120

L'acquisizione coordinata DB/POSIX e S3 rifiuta attestazioni che non ricevono esplicitamente `verified is True` dal verificatore del recovery set. I report incompleti o negativi provocano il blocco: l'attestazione viene rimossa e la directory sincronizzata prima di propagare l'errore. Dopo la verifica, l'orchestratore controlla nuovamente il blocco esterno dei writer, sincronizza la directory e ripete il controllo prima di dichiarare il successo. La directory di acquisizione deve essere nuova e privata (0700).

Resta un'acquisizione offline con scritture sospese. Controlli ripetuti non sostituiscono il fencing distribuito effettivo, né forniscono un backup online consistente. Restano necessari prove reali PostgreSQL/Ceph RGW e collaudi del fencing.
