# Non-fiscal billing statement export (r125)

The authenticated `GET /api/tenants/{slug}/billing/statement.csv` endpoint exports verified, immutable administrative billing drafts for the selected tenant. It never issues tax invoices and cannot charge customers.

The `through_id` query parameter pins the high-watermark for reproducible exports. The response includes `X-Content-SHA256`, `X-Billing-Watermark` and `X-Billing-Row-Count`. CSV contains a canonical JSON document for each draft, protected by per-record verification before response creation. Any altered draft rejects the entire export. The implementation caps export size at 10,000 records; reduce the watermark or use reconciliation pagination for larger volumes. The endpoint requires the same tenant access controls as billing reconciliation. Treat exported data as potentially confidential.

This is a non-fiscal administration and audit aid. No invoice numbering, payment processing, provider reconciliation, VAT compliance or accounting certification is claimed.
