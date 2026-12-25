# Product completion · r332

**Product v2 · 100% · 194/194.** All 13 jobs passed on [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Verified results and package checksums](validation/r332/RESULTS.md). Multi-node VM trials and offline commercial checks satisfy the agreed criteria. No production authorization.

**Prodotto v2 · 100% · 194/194.** Tutti i 13 job sono passati su [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Risultati e checksum](validation/r332/RESULTS.md). HA e fencing su VM, Stripe simulato ed esportazione XML offline soddisfano i criteri concordati. La messa in produzione resta separata.

The owner revised four acceptance criteria on 25 December 2026. All 24 capabilities and 41 backlog objectives keep their IDs and weights. [Profile v2](PRODUCT_COMPLETION_V2.json) inherits the other 61 criteria from [v1](PRODUCT_COMPLETION_BASELINE_V1.json). The original r331 estimate remains 184.75/194. The change in scope accounts for the remaining 9.25 points when the new checks pass.

| ID | Accepted test | Prior points | Weight |
| --- | --- | ---: | ---: |
| B16 | CI isolates the primary guest during a partition. Verify continuous old-writer progress up to fencing, release of the exclusive disk, rejection of stale leases and safe takeover. | 0 | 5 |
| B18 | Two VM pairs, four distinct boots, synchronous PostgreSQL, crash and partition, manual promotion and exactly-once completion of both jobs in each trial. | 3 | 5 |
| B39 | Test-only Stripe integration, disabled by default, mocked HTTP with generated data, administrator switch, persistent retries, reconciliation and rejection of live responses. | 4.25 | 5 |
| B40 | Prepare reviewed offline XML. Validate FPA12 and FPR12 against XSD 1.2.3. Reject invalid totals, stale reviews and void drafts. | 3.5 | 5 |

The RC job checks provenance and rejects missing cases, mixed runs, invalid VM evidence or untested package bytes. Read product_completion from the matching qualification.json after this job succeeds. The production gate stays independent. Physical power control, Stripe accounts, real payments, fiscal issuance and SdI delivery are outside the product scope.

## Interpretazione

Dal 25 dicembre 2026 la soglia per il completamento è 194 punti su 194 con i criteri sopra indicati. Tutti gli obiettivi restano in matrice. La v1 conserva il confronto storico. Ogni nuova build richiede una nuova qualifica. Il profilo v2 ammette il laboratorio virtuale e considera conclusa la predisposizione commerciale con prove isolate. Il servizio resta gratuito per impostazione predefinita. Il risultato non autorizza la messa in produzione.

[English](OPERATIONS_R332_EN.md) · [Italiano](OPERATIONS_R332_IT.md) · [HA](../tests/lab/virtual/README.md)
