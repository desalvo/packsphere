# PackSphere 0.1.0 r330 · Operations

## Investigate a failed job

Open Operations and filter the queue by state. Use Older to inspect earlier entries and Latest to return to the head of the queue. An administrator may cancel a queued request. A running operation retains its lease until completion or expiry. After checking the cause, retry a failed worker job if appropriate.

A direct operation may have reached storage even when the response was lost. Inspect generation, digest or backup integrity and the corresponding audit events. Once investigated, acknowledge the failure. This records the administrator and job ID in the audit log. It never repeats a write or changes the operation into a success. If further action is needed, start a separate request after reconciling the data.

## Monitoring and upgrades

The authenticated /metrics endpoint exposes separate gauges for outstanding failures and acknowledged direct failures. Investigate active alerts even if the API is healthy. Restrict the monitoring credential to trusted infrastructure.

Use a verified backup and stop all writers before changing versions. Upgrade all API and worker processes together. Revision 330 retains the r329 schema. Check the RC qualification report for the exact revision and source commit before installation. The laboratory uses virtual HA and simulated commerce. No payment or tax document is issued.
