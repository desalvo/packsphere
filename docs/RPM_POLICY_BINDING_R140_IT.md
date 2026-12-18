# Controlli sul firmatario dei pacchetti RPM (r140)

Quando è attiva una policy delle chiavi attendibili, PackSphere verifica la firma crittografica di ogni RPM tramite `rpmkeys --checksig --verbose`, quindi confronta il key ID OpenPGP riportato con il suffisso dei fingerprint attivi configurati. Identificativi mancanti, revocati, sconosciuti o ambigui causano il rifiuto dell'operazione. La configurazione del database delle chiavi RPM resta responsabilità esplicita dell'operatore.

**Limite di sicurezza:** il key ID OpenPGP non è un fingerprint crittografico completo. L'operatore deve controllare il database di fiducia RPM e verificare fuori banda i fingerprint completi importati. Questa protezione non sostituisce trust store isolati, audit transazionale o collaudi effettivi dei client.
