# Secret checks and initial setup · Controlli e prima configurazione

## English

For a new Compose installation run `python3 scripts/init_compose_env.py` from the project root. It creates a private `.env` once. Keep the existing credentials for an existing installation. If an old example value was used in a real environment, arrange a coordinated rotation with its operator. Changing an environment file alone does not update an initialized PostgreSQL account or an existing PackSphere user.

The quality job runs [Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) before installing the application. The archive digest is pinned. The scanner runs locally on the runner. It checks all files in the Git index, the extracted text of published manuals and every reachable patch after `e9d464207d625027e8302ad54677f16cab99dfa2`. This catches credentials added and removed between checks. Inline exceptions and repository allowlists do not suppress these tests. A failure reports the detector, path, line and revision without the matched value. No secrets are sent to a validation service.

To repeat this on a full checkout, use `bash scripts/check_secrets.sh` with Git, Python 3, Poppler and either an absolute `GITLEAKS_BIN` or the default Linux x86-64 download. Stage the changes to be examined first. For a retrospective scan, run `gitleaks git --log-opts=--all --redact=100 --ignore-gitleaks-allow .` separately. Historical findings remain visible.

## Review on 24 December 2026

The full pre-change mirror contained 51 commits and a single branch. At `e9d4642`, Gitleaks reported seven locations among 947 tracked files. The ten historical matches came from those same files. No live credentials were identified in the matches. This is an independent scan. The private GitGuardian incident list requires a separate login.

| Rule | Reviewed location at e9d4642 | Disposition |
| --- | --- | --- |
| curl-auth-header | docs/WEBDAV_EN.md and docs/WEBDAV_IT.md, line 10 | Symbolic example tokens. Both guides now take input from the local session environment through stdin. |
| generic-api-key | tests/test_ha_wizard.py line 14, tests/test_access_r328.py line 13 | Synthetic database and user passwords. Generated in the test process. |
| generic-api-key | tests/test_r28_integrity.py line 29, tests/test_r306_mirror_publish_metering.py line 13, tests/test_r322_mirror_download_metering.py line 15 | Test-only JWT keys. Generated for the disposable lab. |

The old WebDAV examples also appeared in the two published user manuals and the two corresponding reconstructed r326 copies. The published manuals have been regenerated. The byte-exact r326 recovery fragments in `docs/.pdf-parts` retain the historical example text. No history was rewritten. The automatic text extraction covers the published PDFs. The scanner cannot establish the validity of provider credentials or the absence of all secrets in arbitrary binary data.

## Italiano

Per una nuova installazione Compose, eseguire `python3 scripts/init_compose_env.py` dalla radice del progetto. Il file `.env` viene creato con permessi 0600. Il comando non mostra le credenziali e non sovrascrive un file esistente. Se in passato sono stati usati i valori di esempio, concordare una rotazione con il responsabile del servizio. Modificare il solo file non cambia la password di un database PostgreSQL già inizializzato o di un utente PackSphere già creato.

La CI verifica i file nell'indice Git, il testo dei manuali pubblicati e le modifiche successive a `e9d4642`. Per ripetere il controllo su un clone completo, aggiungere le modifiche all'indice ed eseguire `bash scripts/check_secrets.sh`. Le segnalazioni indicano posizione e regola senza riportare il valore. La verifica locale di 51 commit ha individuato dieci occorrenze storiche negli stessi sette file segnalati sul commit iniziale. Si trattava di esempi e dati di prova. Restano consultabili nella cronologia e nelle copie di recupero originali della r326. Le segnalazioni private GitGuardian richiedono un accesso separato.
