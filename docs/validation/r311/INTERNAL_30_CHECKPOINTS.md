# r311: 30 internal checkpoints (one cumulative development cycle)

The numbered entries document activities; they **do not** imply 30 completed backlog features or 30 independent builds.

01. Extract and inspect r310 cumulative archive
02. Read standalone snapshot
03. Review B08–B13 status
04. Inspect ledger schema
05. Inspect outbox schema
06. Trace usage record validation
07. Trace usage replay validation
08. Trace outbox consumer
09. Trace manual dead-letter requeue
10. Inspect reconcile audit
11. Review prior outbox tests
12. Identify invalid requeue exposure
13. Implement requeue ID validation
14. Implement linked-event validation before requeue
15. Validate metric type/unit on delivery
16. Reject negative usage on delivery
17. Add corrupted-ledger replay regression
18. Add invalid-ID regression
19. Test dead-letter remains set after failure
20. Test valid dead-letter requeue
21. Run accounting r308–r311 regressions
22. Run outbox base regressions
23. Run retry regressions
24. Run administrative outbox regressions
25. Run integrity and review regressions
26. Review full-suite constraints
27. Recalculate global weighted baseline
28. Refresh persistent snapshot and backlog
29. Regenerate development handoff and test log
30. Package and verify archive integrity / checksum

Verification: 41 selected tests pass; historical full suite and live infrastructure tests NOT rerun.
