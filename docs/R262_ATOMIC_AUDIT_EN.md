# r262 — Transaction-bound mutation audit

Reservation creation/transitions/cleanup, user and tenant creation, membership changes, credential issuance/revocation and administrative job retry now record audit events in the business SQLAlchemy transaction. If audit insertion fails the associated mutation cannot commit. This does not cover all API mutations: the durable pre-dispatch intent remains a separate transaction. Distributed DR still requires real failover and writer fencing certification.
