# RPM security hardening r143

Rafforzamento trust RPM r143: la directory delle chiavi attendibili e ciascuna chiave non devono essere scrivibili dal gruppo o da altri. Le directory Packages simboliche sono rifiutate. Un RPM modificato durante la verifica della firma viene rifiutato. Queste verifiche migliorano il controllo locale ma non sostituiscono collaudi APT/DNF reali, gestione delle chiavi private e audit transazionale.
