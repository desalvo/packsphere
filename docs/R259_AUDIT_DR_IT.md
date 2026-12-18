# r259 — Riconciliazione audit e controlli disaster recovery

## Riconciliazione audit paginata

Eseguire `python -m packsphere.audit_cli reconcile-intents --limit 100` per individuare gli intent privi di esito registrato. Per le pagine successive usare `--after-id` con il valore `next_after_id` e `--through-id` con il `watermark` iniziale. `has_more` indica la presenza di ulteriori pagine. Mantenere invariato `--before` fra le pagine. Lo stato `uncertain` non dimostra un fallimento né un successo: verificare lo stato reale prima di ripetere l'operazione.

## Identità del database nel DR rigoroso

Utilizzare `--strict-activation --expected-postgres-database NOME` con evidenze PostgreSQL v3 autenticate. Il gate rifiuta evidenze riferite a un database diverso prima del confronto remoto. Non sostituisce la sospensione coordinata delle scritture, il fencing dei writer o i test di disaster recovery PostgreSQL/POSIX/S3.
