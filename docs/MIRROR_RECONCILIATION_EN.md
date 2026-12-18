# Mirror recovery after a publication interruption

`packsphere-mirror-reconcile --root /var/lib/packsphere/mirrors --mirror example` performs a read-only audit of the `CURRENT` pointer, the SHA-256 inventory, and `state.json`. Exit code 2 indicates a state mismatch.

Stop **all** mirror writers on all nodes and review PostgreSQL job history before making any changes. With confirmed quiescence, run `packsphere-mirror-reconcile --root /var/lib/packsphere/mirrors --mirror example --reconcile-state --writers-stopped` to reconstruct only `state.json` after checking every file digest. The recovered record has `status=reconciled` and `requires_queue_review=true`; it is **not** evidence that a database job transaction committed. It never rewrites `CURRENT`, the inventory, or artifact bytes. Operators must review job status and external repository consistency before re-enabling writes.

This does not provide physical fencing, online repair, or distributed failover certification. If the `CURRENT` snapshot is invalid, refuse reconciliation and restore from a verified backup.

## r107 — durable publication intent
Before changing CURRENT, `.publication-intent.json` is persisted. If the process dies after the swap or before the lease confirmation and state.json write, subsequent publications are blocked. Stop **all** writers, inspect SHA-256 inventories and job history, and explicitly perform offline reconciliation using `--writers-stopped`. This mechanism cannot revoke writes from physically isolated CephFS/NFS clients.
