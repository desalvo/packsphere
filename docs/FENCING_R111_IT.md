# Durabilità del registro di pubblicazione mirror (r111)

Dopo la conferma del lease PostgreSQL, PackSphere elimina il registro durevole dell'intento di pubblicazione e sincronizza la directory contenitrice **prima** della pulizia degli snapshot precedenti. In questo modo la rimozione dell'intento è persistita prima che vengano eliminate generazioni vecchie. Un errore all'uscita dalla barriera mantiene l'intento e blocca nuove esecuzioni fino alla riconciliazione offline.

Questa sequenza riduce le ambiguità dopo un crash, ma non costituisce un fencing fisico di un client filesystem che ha perso la connettività PostgreSQL. Restano necessari collaudi CephFS/NFS con partizioni di rete e fencing imposto dallo storage.
