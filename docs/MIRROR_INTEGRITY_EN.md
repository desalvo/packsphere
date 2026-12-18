# Mirror integrity and recovery

Each successfully published snapshot includes a SHA-256 inventory stored in the mirror directory. Use `packsphere-mirror --config /etc/packsphere/mirrors.json --root /var/lib/packsphere/mirrors --verify-current` to compare every file with its inventory. Only completed snapshots become CURRENT. Inventory and snapshot retention are coordinated. The local filesystem lock does not itself guarantee cluster-wide fencing on unrelated volumes.


r88: Rejected publications discard only newly staged, unpublished snapshots. Published snapshots are retained for recovery if database commit fails.
