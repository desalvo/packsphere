# Acquisizione coordinata r121 — generazione del blocco e concorrenza

Il coordinatore di backup offline supporta `expected_freeze_token` insieme alla verifica booleana preesistente. Quando specificato, ogni verifica del blocco deve restituire lo **stesso token e lo stesso tipo**: il cambio di generazione, anche per riassegnazione del lease durante il backup, interrompe l'attestazione e rimuove il recovery set non valido. Il valore booleano `True` non equivale al token numerico `1`. Senza token continua a funzionare la verifica booleana rigorosa, ma non protegge dalla sostituzione del blocco.

La directory padre della destinazione mantiene anche un lock consultivo non bloccante `.packsphere-capture.lock` per tutta la durata dell'acquisizione. Il lock impedisce acquisizioni contemporanee cooperative sullo stesso host e rifiuta lock file simbolici. È locale e **non** sostituisce il blocco distribuito dei writer imposto esternamente, snapshot storage o fencing CephFS/NFS. L'operatore deve mantenere un blocco effettivo e fornire un controllo generazionale stabile: non si tratta di backup online senza sospensione.

In caso di errore i dati parziali sono conservati per l'analisi, mentre l'attestazione non valida viene rimossa e sincronizzata. Verificare il recovery set prima dell'uso e non riattivare automaticamente i writer dopo un restore parziale.
