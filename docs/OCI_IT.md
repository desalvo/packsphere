# Adapter OCI Distribution (sperimentale)

Il registro supporta caricamenti monolitici e ripristinabili, repository privati, autenticazione Bearer, catalogo, referrer e cancellazioni protette. Consultare [ciclo di vita OCI e client verificati](OCI_LIFECYCLE.md).

Esempio di caricamento:

```bash
D=$(sha256sum layer.tar | cut -d' ' -f1)
curl --fail-with-body -X POST -H "Authorization: Bearer $PACKSPHERE_TOKEN" \
  --data-binary @layer.tar "https://packages.example.org/v2/mytenant/myproject/blobs/uploads/?digest=sha256:$D"
```

Usare TLS e limiti di dimensione sull'ingress; i token non vanno mai inclusi nei nomi delle immagini.


### r43 OCI inventory
Inventario manutenzione: `GET /api/oci/{tenant}/{repository}/uploads/maintenance?limit=100&after=<upload_uuid>` elenca identificativi e byte delle sessioni scadute con `next_cursor` per le pagine, oltre a `active_sessions`, `active_bytes`, `expired_sessions` e `reclaimable_bytes`. Richiede permessi di pubblicazione. La pulizia POST rimane in anteprima per impostazione predefinita.
