# Verifica firme RPM (r138)

Con la policy firmatari attiva, pubblicazione e rollback verificano ogni RPM con `rpmkeys --checksig --verbose`, usando chiavi pubbliche attendibili predisposte nel database RPM del worker. Pacchetti con solo digest o chiavi sconosciute vengono rifiutati. Non vengono importate chiavi esterne automaticamente. In assenza di policy resta il comportamento precedente. I collaudi DNF reali non sono ancora certificati.
