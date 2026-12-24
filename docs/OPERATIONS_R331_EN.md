# PackSphere 0.1.0 r331 · Operator guide

## Keep the free configuration

A new installation and an upgrade both start with paid plans disabled unless an administrator previously enabled the option. No Stripe credentials are needed. Nothing in the checkout integration changes quotas, grants access or starts billing existing tenants. The separate local simulator continues to work without a provider.

## Test a recurring subscription

Use an isolated account in Stripe test mode. Define two distinct recurring price IDs for the Starter and Team plans. Supply PACKSPHERE_STRIPE_STARTER_PRICE, PACKSPHERE_STRIPE_TEAM_PRICE, PACKSPHERE_STRIPE_TEST_KEY and PACKSPHERE_STRIPE_WEBHOOK_SECRET via your server secret manager. Set PACKSPHERE_PUBLIC_BASE_URL to the HTTPS origin of the console. Restart the API. Only test keys are accepted. Provision the optional tables once with one API instance before scaling out.

Register POST /api/stripe/webhook in the test account for checkout.session.completed, checkout.session.expired, customer.subscription.created, customer.subscription.updated and customer.subscription.deleted. Preserve the raw request bytes and the Stripe-Signature header. Keep clocks synchronized. Set the upstream body limit to at least 512 KiB. A stale, unsigned or live event is refused.

In Users & limits, enable test plans. In Accounting, select the tenant and price, then open the hosted test checkout. PackSphere sends a one-way request identifier. Card data stays with the provider. Verify the amount and recurrence on Stripe. Use only synthetic data. Select Check subscription to reconcile an interrupted return or a missed event. Reconciliation reads current provider state, including the selected price. The local sandbox ledger stays separate.

The administrator switch at /api/admin/settings/payments controls access to the test connector. Turning it off blocks new checkouts, reconciliation and incoming callbacks. It does not cancel provider subscriptions or previously opened sessions. Close outstanding sessions in Stripe test mode before disabling. A request still starting after 23 hours needs operator review before another attempt. Back up the SQL database, including the two stripe_test tables.

## Export FatturaPA XML

Open a reviewed usage draft in Accounting. As administrator, expand FatturaPA XML and enter the supplier, customer, recipient code, number, date, transmission sequence and VAT collection method. Verify them independently. The draft must be in EUR with a positive taxable base and consistent VAT. Download reproduces the reviewed amount in a single TD01 service line for the billing period. It leaves the draft unchanged.

This profile supports domestic Italian VAT holders, RF01, FPR12 and FPA12. No exempt transactions, foreign parties, withholding tax, stamp duty or additional public procurement references. Use a separate fiscal system for cases beyond this profile. Number allocation and tax approval remain with the operator. The file is unsigned. No automatic issuance, payment, preservation or SdI transmission occurs. CI validates both sample outputs against the pinned ordinary invoice schema 1.2.3. XSD validity alone cannot establish fiscal acceptance.

## Move OCI and package repositories to S3

The default remains POSIX. To opt in, install the S3 extra and configure PACKSPHERE_STORAGE_BACKEND=s3, the private bucket, its endpoint, encryption and credentials. Use the same SQL database, bucket and registry mode on every node. First migrate any existing generic files separately. Stop all writers and back up the database, object store and original storage root before switching.

1. With the source checkout under PACKSPHERE_STORAGE_ROOT, run packsphere-registry initialize once. It imports the oci and repositories trees, verifies each upload and creates the SQL catalog. An existing registry is refused.
2. Set PACKSPHERE_REGISTRY_BACKEND=s3 on the API and workers. Use a private, persistent checkout per host. For a replacement node use an empty root and run packsphere-registry restore. Verify the active and immutable package URLs, OCI tags, visibility and blob digests before routing traffic.
3. Retain SQL backups with the registry_catalog table and every referenced registry/v1 object. Preserve the bucket name and restore both to a consistent recovery point. The generic file backup alone cannot restore this catalog. Never expire referenced objects. Old and unreferenced objects remain for recovery and can consume space.
4. If a request returns 503, stop writers and run packsphere-registry status. A pending generation blocks access. On its original checkout, run packsphere-registry recover to retry an intact recorded intent. If the contents changed before the intent was sealed, or the checkout was lost, restore the coordinated backup. Do not clear the pending flag manually.

The database serializes registry writes. The S3 objects hold the durable bytes. OCI and package tools use a local checkout, including resumable uploads. Plan for a full working copy and a second copy during recovery. The initial implementation prioritizes consistent recovery over parallel throughput, hashes the checkout and serializes requests on each node. Avoid standalone POSIX tools and external writes to the checkout. Before downgrading, stop all producers, restore a verified POSIX checkout and reinstate the matching database and configuration.
