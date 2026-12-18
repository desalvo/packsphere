# Adapter OCI Distribution (sperimentale)

PackSphere r6 espone un **sottoinsieme** delle API OCI Distribution v2 all'indirizzo `/v2/{tenant}/{project}`, con lettura pubblica e scrittura autenticata mediante token di pubblicazione. Sono supportati `/v2/`, caricamento monolitico SHA-256 (`POST /blobs/uploads/?digest=sha256:...`), GET/HEAD dei blob, PUT/GET/HEAD dei manifest e lista dei tag.

**Non è ancora compatibile con il normale `docker push` o `podman push`**: mancano upload a blocchi e ripresa, mount dei blob, cancellazione e garbage collection, bearer challenge standard, errori nel formato registry, coordinamento fra pod, validazione completa dei descrittori, autorizzazioni per singolo repository e accounting/billing OCI. Tutti gli endpoint di lettura sono pubblici: **non pubblicare immagini private** in questa fase.

Esempio di caricamento:

```bash
D=$(sha256sum layer.tar | cut -d' ' -f1)
curl --fail-with-body -X POST -H "Authorization: Bearer $PACKSPHERE_TOKEN" \
  --data-binary @layer.tar "https://packages.example.org/v2/mytenant/myproject/blobs/uploads/?digest=sha256:$D"
```

Usare TLS e limiti di dimensione sull'ingress; i token non vanno mai inclusi nei nomi delle immagini.


### r43 OCI inventory
Inventario manutenzione: `GET /api/oci/{tenant}/{repository}/uploads/maintenance?limit=100&after=<upload_uuid>` elenca identificativi e byte delle sessioni scadute con `next_cursor` per le pagine, oltre a `active_sessions`, `active_bytes`, `expired_sessions` e `reclaimable_bytes`. Richiede permessi di pubblicazione. La pulizia POST rimane in anteprima per impostazione predefinita.
