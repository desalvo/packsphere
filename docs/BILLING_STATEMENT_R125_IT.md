# Esportazione prospetti di billing non fiscali (r125)

L'endpoint autenticato `GET /api/tenants/{slug}/billing/statement.csv` esporta bozze amministrative di billing immutabili e verificate per il tenant selezionato. Non emette fatture fiscali e non addebita i clienti.

Il parametro `through_id` fissa il watermark per ripetere l'esportazione. La risposta include `X-Content-SHA256`, `X-Billing-Watermark` e `X-Billing-Row-Count`. Il CSV contiene il documento JSON canonico per ogni bozza, verificato prima di generare la risposta. Una singola bozza alterata blocca l'intero export. Sono consentiti al massimo 10.000 record: per volumi maggiori utilizzare il watermark o la riconciliazione paginata. L'endpoint richiede i medesimi permessi tenant della riconciliazione. Trattare l'export come contenuto potenzialmente riservato.

La funzione è solo amministrativa e non fiscale. Non vengono dichiarate numerazione fiscale, elaborazione pagamenti, riconciliazione con provider, conformità IVA o certificazione contabile.
