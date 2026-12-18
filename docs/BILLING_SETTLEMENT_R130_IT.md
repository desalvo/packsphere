# Riconciliazione amministrativa degli incassi (r130)

`GET /api/tenants/{slug}/billing/drafts/{draft_id}/settlement` restituisce un prospetto in sola lettura limitato al tenant, combinando bozza di billing verificata mediante SHA-256, catena degli eventi di revisione ed evidenze manuali di incassi esterni. La risposta contiene i riferimenti ai digest originali e un proprio SHA-256 canonico. Gli stati sono `draft`, `void`, `no_evidence`, `partially_recorded`, `fully_recorded`, `over_recorded` e `currency_review_required`.

Gli importi sono espressi in unità minori intere di EUR e hanno **esclusivamente valore amministrativo**. Le evidenze in altre valute sono presentate separatamente, senza conversioni automatiche o somme improprie. Le eccedenze vengono evidenziate. Un'alterazione delle evidenze blocca l'intera risposta. Sono richieste le autorizzazioni sul tenant; errori di integrità comportano un rifiuto conservativo.

**Limiti:** Non verifica movimenti bancari, non incassa denaro, non emette fatture fiscali, non estingue crediti e non rende pagabile alcun documento. `fully_recorded` indica solo la completa corrispondenza delle **evidenze inserite dall'operatore**, non l'avvenuto incasso. Restano da realizzare le integrazioni con provider, i webhook fidati e la fatturazione fiscale.
