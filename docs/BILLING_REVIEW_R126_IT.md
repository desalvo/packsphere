# Revisione amministrativa delle bozze billing (r126)

PackSphere supporta la revisione amministrativa **NON FISCALE** di snapshot billing immutabili. Non emette fatture fiscali, non genera crediti e non avvia richieste di pagamento.

Un lettore autorizzato del tenant può usare `GET /api/tenants/{slug}/billing/drafts/{draft_id}/review` per ottenere lo stato (`draft`, `reviewed` oppure `void`), lo storico e il digest SHA-256 della catena. Un writer autorizzato può usare `POST` sullo stesso endpoint con parametro `action=reviewed` oppure `action=void` e intestazione `If-Match-Digest` uguale alla testa corrente. Operazioni concorrenti basate su uno stato obsoleto vengono rifiutate (HTTP 409). Le bozze revisionate possono essere annullate; le bozze annullate sono terminali. Il documento originale non viene modificato.

La tabella append-only `billing_review_events` viene creata dall'inizializzazione dello schema applicativo; gli ambienti esistenti devono utilizzare la procedura controllata di aggiornamento dello schema. Ogni decisione lega tenant, bozza, operatore e digest del documento originale. Gli errori d'integrità bloccano l'operazione. PostgreSQL blocca la riga della bozza per serializzare i writer. Un amministratore del database può comunque alterare i record: la catena di digest NON è un audit immutabile con ancoraggio esterno.

La lettura è limitata agli utenti autorizzati, la modifica ai writer del tenant. Emissione fiscale e integrazione pagamenti restano da sviluppare.
