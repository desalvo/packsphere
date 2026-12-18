# Manuali PackSphere: compilazione e controllo qualità

I PDF sono **artefatti generati**, non file da modificare manualmente. Eseguire `python scripts/build_manuals.py` dopo modifiche a `VERSION`, `REVISION`, `BUILD_INFO`, rotte API, procedure di installazione o documentazione Markdown. Sono generati dodici PDF per sei argomenti in italiano e inglese.

La copertina usa il mock approvato contenuto in `assets/manual-cover.jpg`. Copertina e scheda del documento riportano release, identificativo build, creator Alessandro De Salvo, email braket71@gmail.com, data UTC, licenza EUPL-1.2 e repository GitHub https://github.com/desalvo/packsphere.

Ogni manuale presenta indice con pagine, schema architetturale, procedure operative specifiche per il ruolo, esempi, catalogo aggiornato delle rotte estratto dal codice e materiale tecnico pertinente. Gli schemi illustrativi sono dichiarati tali e non spacciati per screenshot reali. Eventuali snapshot dell'interfaccia andranno acquisiti e verificati su un'istanza di prova funzionante.

Prima di ogni rilascio eseguire `python scripts/build_manuals.py --check`, `pytest` e `python scripts/check_release.py`. Renderizzare copertina, indice e pagine interne, verificando impaginazione, testi e aggiornamento delle fonti. La verifica effettiva di ogni workflow UI richiede un'installazione reale; la presente release resta una versione di sviluppo.
