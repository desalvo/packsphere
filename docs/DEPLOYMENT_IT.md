# Guida al deployment (Italiano)

PackSphere 0.1.0-r2 è un'anteprima di SVILUPPO. Non pubblicarlo su Internet senza adeguate protezioni. Sono previsti Docker/Podman, Kubernetes e Linux nativo. Il wizard genera i file di configurazione, non crea un database PostgreSQL remoto o i certificati TLS e avvia il servizio soltanto con `--apply`.

## Wizard interattivo

```bash
python3 scripts/install_packsphere.py --mode docker --output-dir ./generated
# oppure --mode podman / kubernetes / native
```

Il wizard richiede username e password iniziale admin (minimo 12 caratteri), credenziali PostgreSQL, namespace e hostname opzionale; genera file segreti con permessi 0600 e JWT secret casuale. Per l'automazione usare `--non-interactive` e variabili `PACKSPHERE_BOOTSTRAP_PASSWORD`, `PACKSPHERE_DB_PASSWORD` e altre variabili configurabili, evitando password in riga di comando. In Kubernetes bisogna predisporre PostgreSQL e PVC; in Docker/Podman si usa Compose con l'immagine GHCR dopo la pubblicazione della CI. Linux nativo genera template systemd, ma installazione dell'utente, del servizio e del database è responsabilità dell'amministratore.

**Nota:** La password bootstrap crea l'amministratore soltanto a database vuoto. Cambiare la variabile non resetta una password esistente. Dopo il login con `POST /api/login`, usare `POST /api/me/password`. L'amministratore crea gli utenti finali con `POST /api/users` e gestisce tenant e appartenenze dalle rispettive API.

## Pubblicazione repository (sperimentale)

Per APT serve `apt-ftparchive` (apt-utils); per RPM `createrepo_c`: non sono ancora inclusi nell'immagine. Caricare artefatti pubblici e chiamare `POST /api/tenants/{slug}/publish` con progetto, formato, canale, distribuzione ed elenco pacchetti. Non distribuire repository pubblici non firmati. La generazione APT è al momento limitata alla dichiarazione amd64; firma, test di installazione e consistenza end-to-end necessitano di altri interventi.

## Blocchi per produzione

Mancano OIDC, OCI/Apptainer completo, billing transazionale, accounting affidabile del download, lock distribuiti, UI completa, backup/restore, firme robuste, scansione malware e collaudi EL9/EL10/Debian. Nessun upload anonimo pubblico consigliato.

## Selezione certificato TLS Ingress (r26)
Impostare `PACKSPHERE_INGRESS_TLS_SECRET` con il nome del Secret Kubernetes nel namespace dell’Ingress per utilizzare un certificato esplicito. Lasciare vuoto (predefinito) per omettere `spec.tls` e affidarsi al certificato predefinito configurato nel controller. Il certificato di default deve essere installato separatamente sul controller: l’assenza di `spec.tls` non garantisce da sola HTTPS. Configurare il redirect HTTPS nel controller e verificare il risultato. Il wizard mantiene NGINX, HAProxy e annotazioni legacy opzionali.
