# Encrypted recovery of PackSphere secrets / Recupero cifrato dei Secret

## English

Version r69 supports an **optional encrypted** secrets snapshot inside an operator-quiesced offline database+artifact bundle. The source JSON must map secret names to string values, be a regular file owned and protected by the operator (`chmod 600`), and must never be committed to Git. The passphrase must be stored in another `0600` file, at least 16 bytes long, kept **outside the bundle**, and backed up independently in an approved password/secret manager. Losing the passphrase makes the encrypted copy unrecoverable. Use a randomly generated, high-entropy passphrase rather than an ordinary password.

Encryption is AES-256-GCM, with a fresh 128-bit salt and 96-bit nonce for each bundle and an scrypt-derived key. The entire ciphertext is authenticated; the bundle also independently verifies the SHA-256 of `secrets.enc`. The bundle contains **only ciphertext**, not the passphrase or plaintext secrets. Unencrypted `configuration.json` remains restricted to allowlisted, non-sensitive settings.

After freezing all application writers and creating a separately consistent database dump:

```bash
chmod 600 /secure/packsphere-secrets.json /secure/recovery-passphrase
packsphere-offline-bundle create db.dump /srv/packsphere/storage /secure/recovery.tar \
  --quiesced --secrets /secure/packsphere-secrets.json \
  --secrets-passphrase-file /secure/recovery-passphrase
packsphere-offline-bundle verify /secure/recovery.tar
packsphere-offline-bundle restore /secure/recovery.tar /srv/packsphere/restore-new
```

By default, restore **only stages** the encrypted `secrets.enc` with mode `0600`, and never activates secrets. After separately assessing the recovery environment and restricting access, explicitly decrypt into a **new** file:

```bash
packsphere-offline-bundle decrypt-secrets /srv/packsphere/restore-new \
  /secure/recovered-secrets.json --passphrase-file /secure/recovery-passphrase
```

No existing secrets file will be overwritten. Apply the recovered credentials manually with appropriate rotation, ACL and incident-response procedures. Remove the plaintext recovery copy after secure import. This does **not** automatically restore Kubernetes Secret objects, cloud credentials, TLS certificate chains or external secret manager entries. Storage encryption and offline backups are still recommended; a compromised passphrase defeats the confidentiality of the embedded data. On restore failure, verify both passphrase accessibility and bundle integrity.

## Italiano

Dalla r69 il bundle offline, creato con tutte le scritture sospese, può includere un file JSON di Secret **cifrato**. I Secret devono essere rappresentati da coppie nome-valore stringa in un file regolare con permessi `0600`, mai committato su Git. La passphrase deve risiedere in un altro file `0600` di almeno 16 byte, **non incluso nel backup** e conservato separatamente in un gestore di credenziali. Se viene persa, non sarà possibile recuperare i Secret. Preferire una passphrase casuale ad alta entropia.

La cifratura utilizza AES-256-GCM, salt e nonce casuali per ogni archivio e derivazione della chiave con scrypt. Il bundle include soltanto `secrets.enc`, autenticato e verificato tramite SHA-256. Il file non sensibile `configuration.json` resta separato e limitato alle impostazioni esplicitamente ammesse.

Utilizzare i comandi sopra per creazione, verifica e ripristino. Per impostazione predefinita il restore **non decifra** né attiva i Secret: salva solo `secrets.enc`, con permessi `0600`. Il comando `decrypt-secrets` decifra esplicitamente in **un file nuovo**, senza sovrascrivere file esistenti. Applicare manualmente le credenziali, preferibilmente ruotandole; eliminare la copia in chiaro dopo importazione sicura. Non è un ripristino automatico dei Secret Kubernetes, certificati TLS o gestori di Secret esterni, né equivale a backup online transazionalmente coerente.
