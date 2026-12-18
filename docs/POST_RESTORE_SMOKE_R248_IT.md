# PackSphere r248: controllo post-ripristino

Eseguire dopo un recovery autorizzato, con credenziali di sola lettura:

```bash
python -m packsphere.post_restore_smoke https://packsphere.example --token-file /secure/token --expected-revision 248 --tenant demo
```

Il comando usa GET, eccetto POST /api/login se richiesto esplicitamente, e controlla health, identità prodotto, revisione esatta, utente, tenant e artefatti opzionali. Codice 0 per esito positivo, 2 per errore. HTTPS obbligatorio per impostazione predefinita; redirect rifiutati. File di credenziali privati, senza symlink/hardlink, e invariati durante la lettura. La verifica applicativa non dimostra la consistenza del DR distribuito.
