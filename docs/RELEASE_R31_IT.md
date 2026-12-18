# PackSphere r31 — Integrazione delle prenotazioni storage

La revisione integra le prenotazioni persistenti negli upload generici, con verifica delle quote, idempotenza e transazione dei metadati. Sono stati aggiunti test di regressione per upload vuoti e troppo grandi, nomi duplicati, prenotazioni scadute e spazio già riservato.

Limiti: OCI e pubblicazione nativa S3 non partecipano ancora al ciclo unificato. Da certificare recovery e concorrenza su cluster e backend esterni.
