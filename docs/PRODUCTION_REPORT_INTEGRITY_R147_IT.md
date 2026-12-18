# Integrità dei report per ammissione produzione (r147)

Usare `python -m packsphere.production_gates --report-dir /percorso/report evidence.json` per collegare le dichiarazioni SHA-256 ai file reali. Il controllo rifiuta file assenti, troppo grandi, simbolici o alterati. Non certifica l’identità del verificatore né sostituisce test infrastrutturali indipendenti.
