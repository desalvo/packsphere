# Verifica applicativa dopo il ripristino

Dopo il restore offline, la verifica del database e degli artefatti e l'avvio dell'istanza ripristinata isolata, eseguire:

```bash
chmod 600 /secure/restore-token
packsphere-post-restore-smoke https://restore.example.org --token-file /secure/restore-token --tenant demo
```

Il comando controlla health, identità della release, identità autenticata, elenco tenant autorizzati e metadati degli artefatti del tenant selezionato. Non carica o elimina contenuti. Codice 0: controlli riusciti; codice 2: almeno un errore. Non verifica i checksum di tutti gli artefatti né OCI push/pull, firma o failover PostgreSQL. Eseguirlo sull'istanza ripristinata isolata.

In alternativa `--username admin --password-file /secure/password` controlla anche l'autenticazione. I file delle credenziali devono essere regolari con permessi 0600. HTTPS è obbligatorio salvo test isolati con `--allow-http`. I report non contengono password o token.
