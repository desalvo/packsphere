# Verifica delle sorgenti locali — r153

Passare `verify_local_sources=True` a `packsphere.coordinated_capture.capture()` per confrontare gli hash del database e degli artefatti prima e dopo l’acquisizione. Collegamenti simbolici, file speciali e alberi troppo grandi vengono rifiutati. Resta obbligatorio il blocco esterno affidabile dei writer; una modifica annullata tra le due scansioni può sfuggire. Questa funzione non è un backup online coerente.

Dalla r280 il witness opzionale viene verificato a ogni confine di fase (bundle, export S3, configurazione bucket e attestazione) e prima del completamento, non solo all’inizio e alla fine. Modifiche annullate fra i controlli possono ancora sfuggire.
