# PackSphere r331 · Scope and acceptance

The [r331 results](validation/r331/RESULTS.md) cover all 65 objectives under the authorized conditions. The unchanged historical v1 denominator is 194. The engineering estimate rose from 177.75 (91.6%) to **184.75 (95.2%)**. These are weighted estimates, independent of production approval.

| v1 item | Previous | Current | Outstanding |
| --- | ---: | ---: | ---: |
| B16 and B18, physical tests | 3.00 | 3.00 | 7.00 |
| B19, S3 registry | 0.00 | 5.00 | 0.00 |
| B39, subscriptions and payments | 3.50 | 4.25 | 0.75 |
| B40, fiscal documents | 2.25 | 3.50 | 1.50 |
| Other 60 entries | 169.00 | 169.00 | 0.00 |
| **Total** | **177.75** | **184.75** | **9.25** |

La stima globale passa dal 91,6% al 95,2%. Le prove fisiche facoltative mantengono 7 punti nel confronto storico. I restanti 2,25 riguardano verifiche esterne, incassi reali ed emissione fiscale. Le prove isolate non attribuiscono questi punti.

| Objective | r331 checks | Limits |
| --- | --- | --- |
| B16, B18 | Existing two-guest crash, partition, virtual fencing, revoked SQL and S3 rights. Registry tests also reject a stale writer and an overlapping publication. | Physical isolation still has 7 points in v1. The owner accepts virtual HA for both release and production. |
| B19 | S3 objects for package generations and OCI, including sessions, tags and policy. SQL catalog with conditional activation, interrupted upload recovery, stale writer rejection, checksums and cold checkout on another root. | SQL and object backups must match. A checkout requires local space. Only the HTTP service and coordinated workers may mutate it. |
| B39 | Free by default. Admin opt-in, test-only Stripe hosted checkout, retry identity, signature and age checks, duplicate suppression and provider state reconciliation. | Tests stub the remote boundary. No live settlement, automatic access change or real customer data. |
| B40 | Offline XML from a reviewed usage draft in the two domestic VAT profiles. Checksums, review version, VAT and XSD checks. | No signing, fiscal approval, number registry or submission to SdI. |

[Operator guide](OPERATIONS_R331_EN.md) · [Test matrix](PRODUCT_ACCEPTANCE.json) · [Previous evidence](validation/r330/RESULTS.md)

## Stato del prodotto

Il modello storico mantiene lo stesso denominatore. Le prove hardware restano facoltative per RC e produzione. La generazione di XML non equivale all’emissione. Stripe funziona solo in modalità test dopo attivazione amministrativa. Il profilo gratuito rimane predefinito. S3 è opzionale anche per repository e OCI. Consultare la [guida operativa](OPERATIONS_R331_IT.md) prima di migrare o ripristinare.

## Interface references

- [Stripe Checkout](https://docs.stripe.com/api/checkout/sessions/create), [signatures](https://docs.stripe.com/events/manage-webhook-endpoints), [subscriptions](https://docs.stripe.com/billing/subscriptions/webhooks) and [idempotency](https://docs.stripe.com/api/idempotent_requests).
- [Agenzia delle Entrate, technical specifications, ordinary XML schema](https://agenziaentrate.gov.it/portale/documents/d/guest/allegato-a-specifiche-tecniche-vers-1-10). CI uses a [fixed schema mirror](https://github.com/devcode-it/openstamanager/tree/10d35624f3e472fad14edc9969a454c724d5686f/plugins/exportFE/xsd) with pinned SHA-256 digests. The schemas are test inputs and are not shipped.
