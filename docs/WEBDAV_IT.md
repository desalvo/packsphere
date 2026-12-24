# Montaggio remoto in sola lettura (WebDAV)

PackSphere espone `https://TUO_HOST/dav/` come endpoint WebDAV v1 **di sola lettura**, con `PROPFIND` (Depth 0/1), `GET`, `HEAD` e `OPTIONS`. I metodi di modifica ricevono HTTP 405. Utilizzare **esclusivamente HTTPS**, perché le credenziali Basic trasportano un token di accesso.

## Generazione del token personale

Accedi tramite `POST /api/login`. Carica il JWT di sessione restituito dal server nella variabile d’ambiente locale `PACKSPHERE_SESSION_TOKEN` tramite il gestore dei segreti. Sostituisci `TUO_HOST` con il nome del server. La shell passa l’intestazione a curl tramite lo standard input per evitare che il JWT compaia negli argomenti del comando.

```sh
payload='{"label":"portatile","lifetime_minutes":1440,"tenants":["mytenant"],"projects":["mta"]}'
curl --fail --silent --show-error https://TUO_HOST/api/me/dav-tokens \
  --header @- \
  --header 'Content-Type: application/json' \
  --data "$payload" <<EOF
Authorization: Bearer ${PACKSPHERE_SESSION_TOKEN:?}
EOF
```

Il valore `token` è mostrato **una sola volta**. Nell'autenticazione Basic utilizzare come username il nome utente PackSphere e come password il token WebDAV. La revoca usa `DELETE /api/me/dav-tokens/{id}`. La consultazione dei token senza segreti usa `GET /api/me/dav-tokens`. Nel database viene memorizzato l'hash SHA-256, non il token in chiaro.

Il filtro `tenants`, se omesso, seleziona i tenant accessibili all'utente; `projects`, se omesso, include tutti i progetti nei tenant autorizzati. Gli amministratori possono selezionare più tenant; agli altri utenti è impedito includere tenant non autorizzati. L'appartenenza è rivalidata per ogni richiesta. I filtri per progetto si applicano alla vista `repositories`, non ai file generici.

## Montaggio con rclone

Creare un remote rclone di tipo `webdav`, vendor `other`, URL `https://TUO_HOST/dav`, username PackSphere e password uguale al token WebDAV. Poi:

```sh
mkdir -p ~/packsphere
rclone mount packsphere: ~/packsphere --read-only --vfs-cache-mode off
```

Per montare solo un tenant utilizzare `packsphere:mytenant`, oppure `packsphere:mytenant/repositories`. Gli amministratori possono creare token con filtri di tenant/progetti e montare la radice. rclone è un **client esterno**, non incluso nel software.

## Limiti

- Operazioni di scrittura non permesse e profondità di enumerazione massima 1; fino a 1000 oggetti per directory.
- I file generici su S3/Ceph RGW sono leggibili tramite il rispettivo adapter. I metadati APT/RPM e il registry OCI non sono ancora completamente S3-native.
- L'API OCI nativa resta distinta dal mount WebDAV, che offre una vista del repository POSIX.
- La contabilizzazione dei download WebDAV nel billing non è ancora finalizzata.
- Compatibilità completa con Finder/Windows/rclone e test di carico restano da certificare.
- Ingress HTTPS, protezioni anti-abuso e backup rimangono necessari.
