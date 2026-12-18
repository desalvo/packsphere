# Registrazione manuale incassi esterni (r129)

Gli endpoint `GET/POST /api/tenants/{slug}/billing/drafts/{draft_id}/receipts` registrano riferimenti a incassi dichiarati da un operatore, esclusivamente per bozze revisionate. L’importo è espresso in unità minori della valuta; il riferimento esterno è idempotente nel tenant. Il registro è verificato con SHA-256, per tenant, e rifiuta dati alterati. Non invia, verifica o riceve pagamenti, non genera fatture o ricevute fiscali e non costituisce prova bancaria. Per riscontrare un incasso è necessaria verifica esterna.

