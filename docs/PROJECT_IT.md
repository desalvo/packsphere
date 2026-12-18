# PackSphere — Architettura del progetto

API REST multi-tenant con FastAPI, SQLAlchemy e PostgreSQL. Gli utenti appartengono ai tenant tramite membership. I metadati risiedono nel database e gli oggetti sono salvati per tenant con SHA-256. Nella r1 è previsto un solo writer; per la produzione serviranno migrazioni, gestione concorrenza e recovery.

Versione 0.1.0-r1 · EUPL-1.2
