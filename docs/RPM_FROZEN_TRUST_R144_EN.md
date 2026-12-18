# Immutable RPM trust input (r144)

During repository publication and rollback with a signing policy, PackSphere now reads each approved armored public key once using a no-symlink file descriptor, rejects unsafe permissions and empty or oversized keys, and writes a mode-0600 private snapshot inside the temporary isolated RPM database. Both GPG fingerprint inspection and RPM key import use that same snapshot. This prevents an operator key file changed between the two subprocess calls from silently changing the imported public key.

This is not a complete private-key lifecycle, a proof of cross-node fencing, nor real DNF interoperability certification. The operator must securely provision and rotate the public-key directory and private signing keys. Keep signed-only policy enabled and test actual repository clients before production.
