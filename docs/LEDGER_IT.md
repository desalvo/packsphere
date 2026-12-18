# Registro contabile utilizzi (r11)
Le API ledger registrano misurazioni immutabili con chiave di idempotenza. Ogni evento confermato crea un record outbox nella stessa transazione SQL. Worker di consegna, tariffe, liquidazione, billing e fatture **non** sono ancora implementati.
