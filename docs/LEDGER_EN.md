# Usage ledger (r11)
The tenant ledger API records immutable usage measurements with an idempotency key. Each accepted record creates a matching outbox entry in the same SQL transaction. Delivery workers, rate cards, settlement, billing and invoicing are **not** implemented in this release. Only trusted publisher/admin clients should access write APIs.
