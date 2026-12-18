# Post-restore live smoke checks

After completing the offline restore, verifying the recovered database and artifacts, and activating the isolated restored instance, run a non-destructive live validation:

```bash
chmod 600 /secure/restore-token
packsphere-post-restore-smoke https://restore.example.org --token-file /secure/restore-token --tenant demo
```

The command checks health, release identity, authenticated identity, authorized tenant listing, and artifact metadata listing for the selected tenant. It does not upload or delete content. Exit code 0 indicates all checks passed; 2 indicates at least one failed. It does not assert artifact checksum correctness or validate OCI push/pull, signing or PostgreSQL cluster failover. Run it only against an isolated restored instance.

Alternatively supply `--username admin --password-file /secure/password` to exercise authentication. Both credential files must be regular, mode 0600. HTTPS is mandatory except isolated tests with `--allow-http`. Reports never include token or password.
