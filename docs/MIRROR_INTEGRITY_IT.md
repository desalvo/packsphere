# Integrità e recupero dei mirror

Ogni snapshot pubblicato comprende un inventario SHA-256. Usare `packsphere-mirror --config /etc/packsphere/mirrors.json --root /var/lib/packsphere/mirrors --verify-current` per verificare file e inventario. Solo snapshot completati diventano CURRENT. La retention elimina anche gli inventari degli snapshot rimossi. Il lock del filesystem locale non costituisce da solo fencing distribuito su volumi differenti.


r88: le pubblicazioni rifiutate eliminano soltanto gli snapshot nuovi e non pubblicati; gli snapshot già pubblicati restano disponibili per il recupero.
