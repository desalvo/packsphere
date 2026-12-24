# Commercial sandbox / Simulatore commerciale

The local simulator is independent of [optional Stripe test mode and offline XML](OPERATIONS_R331_EN.md). Paid plans default to off.

Il simulatore resta indipendente da [Stripe di prova ed esportazione XML](OPERATIONS_R331_IT.md). I piani a pagamento sono disattivati per impostazione predefinita.

## Provider contract

`packsphere.sandbox_provider` runs in process without a network connection. It simulates subscription events, refunds and invoice acknowledgements. No money changes hands. Every event carries `mode="sandbox"`, `document_type="NON_FISCAL"`, `fiscal=false` and `verified_payment=false`. An accepted document has no fiscal effect. Use synthetic references only. The provider has no card or account fields.

The following example generates a temporary local key and a signed fixture without contacting an external service.

```python
import secrets
from packsphere.sandbox_provider import issue, verify

key = secrets.token_bytes(32)
body, signature = issue(
    key, kind="subscription.started", tenant_id="demo",
    subscription_id="a" * 32, reference="demo_001",
    plan="starter", amount_minor=1000, currency="EUR", sequence=1,
)
event = verify(key, body, signature)
```

| Field | Contract |
| --- | --- |
| `kind` | `subscription.started`, `subscription.renewed`, `subscription.failed`, `subscription.cancelled`, `refund`, `invoice.accepted` or `invoice.rejected` |
| `tenant_id` | Tenant slug, 2–63 lowercase ASCII letters, digits or hyphens, beginning with a letter or digit |
| `subscription_id` | UUID in 32 lowercase hexadecimal characters |
| `reference` | Request ID, 8–80 ASCII letters, digits, underscores or hyphens |
| `plan` | `starter` or `team` |
| `amount_minor`, `currency` | Integer between 0 and 999999999999999 inclusive and three uppercase ASCII currency letters |
| `sequence` | Integer from 1 through 2147483647, default 1 |

A delivery contains canonical JSON bytes (maximum 2048) and a signature of the form `t=<Unix seconds>,v1=<64 lowercase hex characters>`. The HMAC-SHA256 covers the ASCII prefix `packsphere.sandbox.v1.`, the decimal timestamp, a period and the exact body. Verify the raw bytes with a separate local sandbox key of at least 32 bytes. Verification rejects timestamps more than 300 seconds in either direction and raises `SandboxError` on invalid input.

The event ID binds tenant, subscription, kind and reference. Retries reuse it even with a new timestamp. Keep the original payload for retries. The consumer must check the sequence and expected amounts, store accepted IDs durably, apply each event once and reject changed payloads for existing IDs. Verification alone does not track prior deliveries.

## Contratto del simulatore

Il modulo funziona localmente senza connessioni di rete. Simula abbonamenti, rimborsi e risposte ai documenti. Ogni evento è marcato `NON_FISCAL`. Nessun pagamento viene eseguito o verificato e nessuna fattura viene emessa o inviata. Utilizzare solo dati di prova e una chiave locale dedicata di almeno 32 byte. L’esempio genera una chiave temporanea in memoria.

Verificare i byte originali con `verify` entro 300 secondi dalla firma. La verifica rifiuta anche orari futuri oltre tale tolleranza. Il riferimento deve essere stabile per ogni tentativo della stessa operazione. L’identificativo dell’evento dipende da tenant, abbonamento, tipo di evento e riferimento. Una nuova firma lascia invariato l’identificativo. Il destinatario deve controllare sequenza e importi, registrare gli identificativi in modo persistente, applicare ogni evento una sola volta e respingere eventuali contenuti discordanti.

## Server API

The Billing tab uses authenticated administrator requests. Start a test with a synthetic tenant. The built-in simulator signs and consumes the fixture in memory. PostgreSQL migration 0016 persists the journal. Deployments using SQLite create the table at startup.

| Method and route | Input or result |
| --- | --- |
| `POST /api/admin/sandbox/{tenant}/subscriptions` | `{"plan":"starter","request_id":"start_0001"}` returns the subscription ID in `id` |
| `POST /api/admin/sandbox/{tenant}/subscriptions/{id}/simulate` | `{"action":"renew","request_id":"renew_0001"}` |
| `GET /api/admin/sandbox/{tenant}` | History, current projections, amount totals and replay comparison in `reconciled` |
| `GET /api/admin/sandbox/{tenant}/subscriptions/{id}/invoice` | Last paid cycle in JSON. A refund appears separately. A discrepancy blocks document generation. |
| `POST /api/sandbox/webhook` | Send the original provider bytes with `X-PackSphere-Signature`. Disabled unless a dedicated `PACKSPHERE_SANDBOX_WEBHOOK_SECRET` of at least 32 bytes is configured. Never share the JWT secret. |

Use an independent test key and a disposable tenant. Never send real personal or payment data. The optional inbound webhook accepts only the contract above and has no outbound network path. The signing key authorizes sandbox events across tenants. Remove it when the test ends. Only the simulator contract is supported, with no external payment gateway or tax-service integration configured.

Start creates the first paid cycle. `fail` moves an active renewal to past due. `renew` records a new cycle and resets the document state to pending. `invoice_reject` allows resubmission. `invoice_accept` finalizes the simulated acknowledgement for that cycle. `cancel` stops renewals. A single `refund` reverses only the last paid cycle and ends the subscription. For signed delivery, start, renewal, refund and invoice responses use 1000 EUR cents for Starter or 4900 for Team. Failure and cancellation use zero. Sequence numbers start at one per subscription. Identical retries return `duplicate=true`. A changed request using the same tenant-wide reference, an invalid transition, order or amount returns 409. Invalid signatures return 401. Business audit and event commit together. Reconciliation checks local journal consistency, without comparing a bank balance or an external provider.

## Uso amministrativo

La sezione Contabilità richiede un amministratore. Usare un tenant di prova, un identificativo nuovo per ciascuna azione e lo stesso identificativo per i tentativi successivi della stessa richiesta. Gli importi sono simulati in centesimi di euro. Starter vale 1000 e Team 4900. Per fallimento e annullamento usare zero. La numerazione degli eventi parte da uno per ciascun abbonamento. Il rimborso dell'ultimo periodo chiude l'abbonamento. La riconciliazione ricostruisce i saldi dal registro locale. In caso di discordanza il download del documento resta bloccato.

Il simulatore incorporato funziona senza configurare chiavi esterne. Per il solo collaudo del webhook in ingresso usare una chiave dedicata di almeno 32 byte, diversa da quella JWT, e rimuoverla al termine. La chiave abilita eventi simulati per tutti i tenant. Il contratto accetta solo dati sintetici. Nessun collegamento a circuiti finanziari o sistemi di interscambio fiscale.
