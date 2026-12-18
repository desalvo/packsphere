# PackSphere billing drafts

## Bozze amministrative persistenti (r123)
Gli utenti autorizzati alla scrittura nel tenant possono inviare POST a `/api/tenants/{slug}/billing/drafts` con header `Idempotency-Key` e parametri `start`, `end`, `plan`, `tax_rate`. Il database conserva uno snapshot non fiscale verificato SHA-256, con idempotenza per tenant e rifiuto dei conflitti. GET sullo stesso percorso restituisce le ultime 100 bozze. **Non sono fatture**, non generano crediti né pagamenti. Le bozze salvate non vengono ricalcolate dopo variazioni dei consumi.
