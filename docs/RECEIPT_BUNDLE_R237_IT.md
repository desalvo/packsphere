# Registro ricevute: esportazione e verifica offline (r237)

Questa funzionalità completa il workflow di archiviazione del registro **amministrativo e non fiscale** delle ricevute per tenant. Non conferma pagamenti bancari e non produce fatture.

Esportazione: `python -m packsphere.receipt_bundle_cli export /backup/receipts --tenant 1 --page-size 100 --hmac-key-file /secure/receipts.key`.

Verifica offline: `python -m packsphere.receipt_bundle_cli verify /backup/receipts --hmac-key-file /secure/receipts.key --require-authentication`.

La directory di destinazione deve essere inesistente; vengono creati pagina(e) JSON, manifest e digest per ciascuna pagina. La firma HMAC autentica il manifest, che include tutti gli hash delle pagine. Verifiche: record, ordine, cursori, watermark, tenant, totali per valuta, file imprevisti e link non sicuri. Conservare la chiave in un file privato (0600) di almeno 32 byte, separatamente dalle evidenze.

La chiusura è limitata al workflow di esportazione/verifica offline: non sostituisce il collaudo PostgreSQL reale né l'integrazione con provider bancari.
