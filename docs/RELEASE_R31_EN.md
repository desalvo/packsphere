# PackSphere r31 — Storage admission integration

The following changes are part of this engineering cycle (tested locally, not an HA production certification):

1. Bounded 1 MiB streamed reads
2. Upload-size ceiling checked before object storage writes
3. Empty-upload rejection
4. SHA-256 calculated during streaming
5. File staging fsync
6. Reservation based on actual streamed size
7. Tenant-wide PostgreSQL quota lock
8. Per-user quota admission
9. Active outstanding reservations counted
10. Reservation-scoped idempotency key
11. Duplicate artifact name rechecked after admission
12. Storage object write after quota admission
13. Metadata and usage commit in one transaction
14. Reservation finalization in metadata transaction
15. Database rollback on upload failure
16. Temporary file cleanup in every failure path
17. Maximum reservation-size validation
18. Control-character rejection in idempotency keys
19. Strict integer TTL validation
20. Expired reservation replay rejected
21. Expired transition does not leave stale transaction state
22. Regression tests for oversized and zero-byte uploads
23. Regression test for pending reservation blocking real upload
24. Regression tests for expired idempotency keys
25. Regression checks for data retrieval and reservation settlement

Limitations: OCI and S3-native repository publication do not yet participate in the unified reservation lifecycle. Cross-process and external storage crash-injection tests remain outstanding.
