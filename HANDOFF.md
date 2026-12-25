# PackSphere · Portable handoff (UAHP v1.0)

### 0.1.0 · Disambiguate the published OCI index from credential findings in handoff records

The [v0.1.0 release job](https://github.com/desalvo/packsphere/actions/runs/51802762004) passed 17/17 and the public artifacts remain unchanged. The follow-up [documentation scan](https://github.com/desalvo/packsphere/actions/runs/51805304634) flagged eight copies of the published OCI digest as generic-api-key.

Reproduced all eight matches against the release body and manifest. Reworded current text. The append-only record and original commit require a match restricted to the literal published value with its surrounding phrase and the eight reviewed paths. No credential was exposed.

Product v2 remains 194/194. Stable release v0.1.0 points to 9476696. Verify the new main CI separately. No tag or distribution changes.

Earlier entries are historical.

### 0.1.0 · Record the stable release, verified package checksums and public multiarch registry

[Stable v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) published on 25 December 2026. All [17 CI jobs](https://github.com/desalvo/packsphere/actions/runs/51802762004) passed on 94766961856119b4d36f8a7c1d6ba57052dc64f8. The annotated tag and latest GitHub release point to the verified commit.

Product v2 remains 194/194 across 65 objectives. The general suite passed 2,013 tests at 90.92% combined coverage. Dedicated jobs verified all 29 deferred cases. All 96 native phases passed.

All 22 assets were verified against the draft and the published checksum manifest. Release downloads preserve the audited r333 packages from run 51722131561. Use the distribution-specific DEB filenames. The newly rebuilt packages are identified separately in rebuild-qualification.json.

GHCR serves ghcr.io/desalvo/packsphere:0.1.0 for Linux amd64 and arm64. Anonymous pull verified. OCI index sha256:9d6a80320eca69a6c5e1adefb822ce8b887aab35b2f5ff0942a89b8a2440b187. The release also includes offline Docker archives.

The Debian 13 amd64 Proxmox template passed three unprivileged LXC boots on Ubuntu. Two clean instances generated different identities, credentials and TLS certificates. Private data survived a restart. Independent root filesystem inspection verified 0:0 mode 0755, clean secrets and the original application payload. The Debian slim image omits a duplicate documentation license and changelog. The full license is available at /opt/packsphere/LICENSE.

Earlier, unpublished jobs stopped on UID allocation, container init, an interpreter alias and an RPM laboratory signature check. The final job passed all upgrade paths with signature checks unchanged. The superseded template with UID 1001 at its root was never published.

See docs/validation/r333/release/published.json and packaging/proxmox/README.md. No live Proxmox deployment, provider transaction or fiscal transmission. Preserve the published artifacts and tag. Any subsequent revision requires its own authorization.

Earlier entries are historical.

### 0.1.0 · Enforce root ownership in the LXC archive and verify default OCI startup and registry access

[CI 11bf641](https://github.com/desalvo/packsphere/actions/runs/51802133326) · Unprivileged LXC passed all three boots, HTTPS, persistent retrieval and distinct credentials. Independent inspection found UID 1001 on the tar root. Supersede that unpublished candidate, ensure the root is 0:0 with mode 0755 and test the extracted permissions before ID translation.

Test the OCI default database path in the writable application volume on both architectures. Verify anonymous GHCR access separately after publication. Check the final tag and asset hashes.

Earlier entries are historical.

### 0.1.0 · Verify LXC with the packaged Python ABI and clean up only the lab ID range

[CI 0767529](https://github.com/desalvo/packsphere/actions/runs/51801920447) · The unprivileged container reached HTTPS readiness with all three PackSphere units active. The test then called a missing generic python3 alias. Use the packaged interpreter, retain the generated AppArmor profile used by Proxmox and exercise native /run setup. Remove only the two verified lab allocations during cleanup.

Re-run the release checks against the updated SHA. Publication remains gated by the full CI and the unprivileged lab.

Earlier entries are historical.

### 0.1.0 · Prepare the LXC runtime mount and report early init failures under AppArmor

[CI 470e3c7](https://github.com/desalvo/packsphere/actions/runs/51801467944) · The new subordinate range worked. The runner started systemd in its unprivileged user namespace, but init exited with 255 before readiness. Give the guest a fresh /run mount and a generated LXC profile, preserve console diagnostics and detect early exit.

Re-run the release checks against the updated SHA. Publication remains gated by the full CI and the unprivileged lab.

Earlier entries are historical.

### 0.1.0 · Allocate isolated subordinate IDs for the unprivileged Proxmox template test

[CI 6c65ecb](https://github.com/desalvo/packsphere/actions/runs/51801244619) · Both OCI platforms passed. LXC rejected the default UID mapping before boot. Reserve an unused range for the ephemeral root launcher, check for overlaps, and remove it after the trial. No publication.

Re-run the release checks against the updated SHA. Publication remains gated by the full CI and the unprivileged lab.

Earlier entries are historical.

### 0.1.0 · Build the Proxmox template and gate 0.1.0 distribution on verified packages and OCI images

The [four workflows on feb356e](https://github.com/desalvo/packsphere/commit/feb356ea3a6908362a1d23e7e63fadc341a5332a/checks) succeeded, including [13 main CI jobs](https://github.com/desalvo/packsphere/actions/runs/51726658592). The r333 archive passed independent offline verification.

The owner authorized main, CI, tag v0.1.0 and publication to GitHub and GHCR. No deployment or provider operations. Publish the exact five packages from run 51722131561 after matching their digests and application tree.

The new CI builds two OCI architectures and boots the Debian 13 template on unprivileged LXC before release. Verify CI, the public assets, annotated tag and registry digests before marking publication complete. No Proxmox cluster or physical host was modified.

Earlier entries are historical.

### r333 · Share pinned invoice schemas with both Ruff previews and correct PDF refresh metadata

[Main CI](https://github.com/desalvo/packsphere/actions/runs/51724424968) passed 13/13 on a979e56 with 2,013 general tests and 90.92% combined coverage. The two optional Ruff previews failed their FatturaPA tests because the XSD setup only ran in the main workflow.

Product v2 remains 194/194 on source 2a69437. The qualified packages and the application tree are unchanged.

The [PDF job](https://github.com/desalvo/packsphere/actions/runs/51724425134) regenerated 12 manuals at d279396. Its old commit title mentioned r326. All 12 PDF texts match a979e56 and report r333. Workflow-only changes now verify manuals without writing them back. Future regeneration uses REVISION.

All three workflows now share the pinned XSD setup. Verify both previews, the PDF job and the main workflow on this push. No tag, package publication, deployment, payment or fiscal transmission.

Earlier entries are historical.

### r333 · Verify the first stable PackSphere 0.1.0 build and archive the package audits

All 13 CI jobs passed on [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). Independent replay matched the 27 input reports, final summary and all five package digests.

Product v2 reached 194/194 across 65 objectives. The accepted scope uses multi-node VM tests and offline commercial checks. Historical v1 remains 184.75/194 (95.2%).

2013 general tests passed at 90.92% combined coverage. All 29 deferred cases passed in dedicated jobs. Both VM pairs completed 2/2 jobs and rejected stale writers. All 96 native phases passed.

See [r333 evidence](docs/validation/r333/RESULTS.md). The three native builds match Git. Their external Python dependencies passed pip-audit. The two high Bandit findings concern anonymous FTP. Prefer HTTPS or explicit FTPS.

This checkpoint pins the eight external Actions to verified Node 24 revisions. Recheck its CI on main. Keep the five original artifacts from the qualified SHA for the documented digests. No tag, published package, deploy, hardware operation, real provider transaction or fiscal transmission.

Earlier entries are historical.

### r333 · Prepare the first stable PackSphere 0.1.0 build without publication

The previous [r332 checkpoint](https://github.com/desalvo/packsphere/actions/runs/51707353193) passed. Verify the new push and its stable qualification artifact before selecting r333.

Product v2 was qualified on r332 at 194/194 points across 65 objectives. The same criteria apply to stable r333. Use only a passing qualification for the exact build. No publication or deployment is authorized.

Local Python 3.12 checks passed 2,013 tests across two runs with 29 deferred to integration. Combined statement and branch coverage was 90.92% using the full application denominator and no exclusions. Ruff reported zero diagnostics, the 12 manuals passed verification and pip-audit reported no known vulnerabilities in 39 third-party Python distributions in the local build.

Path indexing now covers mirror and S3 inventories. Streaming reduces backup and packaging memory. Fixed worker exit codes and duplicate account handling. Updated runtime dependencies and all 12 manuals. See [release notes](docs/RELEASE_0.1.0.md).

Archive the exact CI outputs with the independent audit before any future publication decision. No tag, published package, deploy, hardware, provider access or fiscal transmission.

Earlier entries are historical.

### r332 · Complete all 65 objectives under the approved product profile

All 13 jobs passed on [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). Independent replay matched the 24 reports, qualification summary and three original packages.

Product v2 reached 194/194 across 65 objectives. The owner accepted multi-node CI and virtual fencing for B16 and B18 and credential-free commercial preparation for B39 and B40. The historical v1 estimate remains 184.75/194 (95.2%).

1786 general tests passed at 78.67% coverage. All 29 deferred cases passed in dedicated jobs. Both VM pairs completed 2/2 jobs and rejected stale writers. All 80 native upgrade phases passed.

See [r332 evidence](docs/validation/r332/RESULTS.md). Use the archived candidate for the recorded digests. Recheck CI for subsequent commits. No release, tag, deployment, provider transaction, hardware operation or fiscal transmission.

Earlier entries are historical.

### r332 · Require multi-node VM fencing and credential-free commercial preparation

The previous [c0087f5 run](https://github.com/desalvo/packsphere/actions/runs/51674958972) passed 13/13. Check the new run before claiming r332 completion.

Historical v1 is 184.75/194 (95.2%). Product v2 retains all weights and changes B16, B18, B39 and B40 as requested. Award full points only on successful qualification.

Local checks passed for 72 tests, 12 manuals, release metadata and Ruff. One PostgreSQL test requires the dedicated CI job. The VM trials, XSD checks and all five upgrade paths require the new workflow.

See [scope](docs/PRODUCT_STATUS_R332.md). Archive qualified evidence after verifying CI. No hardware control, provider access, fiscal transmission, deployment, release or tag.

Earlier entries are historical.

### r331 · Archive r331 evidence and reconcile the original weighted scope

All 13 jobs passed on [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451), including RC qualification. Local replay verified every archived report and matched all three package digests.

1779 general tests passed at 78.67% coverage. All 29 deferred cases were verified. 6 storage cases, 48 database cases, 15 browser and mount checks. Native packages passed 64 phases on four clients.

184.75/194 original v1 points. S3 registry adds 5, test Stripe integration 0.75 and validated invoice XML 1.25. Remaining 7 physical HA, 0.75 provider and settlement, 1.50 fiscal review and issuance. All remain outside this authorized test profile.

See [r331 results](docs/validation/r331/RESULTS.md). Paid plans default off. No tag, release, deploy, physical power operation, external payment or fiscal transmission.

For installation tests, use the three original packages from run 51667405451 and compare their hashes with the archived report. Recheck CI before selecting a different build. Any future production rollout needs separate approval.

Earlier entries are historical.

### r331 · Build one immutable Debian 13 candidate for all four upgrade baselines

[9df7ad5](https://github.com/desalvo/packsphere/actions/runs/51665157660) passed 12 jobs but failed qualification. The r327 test rebuilt the Debian candidate after r330, so one report referred to different package bytes.

Local replay reproduced the rejected input. The new job-private candidate checks the commit and SHA-256 on every use. The original qualification gate is unchanged. All 27 targeted checks passed including changed bytes, a different commit and the r330 then r327 order.

Earlier entries are historical.

### r331 · Keep the POSIX default on older workers and hide Stripe secrets in diagnostics

[a74ca19](https://github.com/desalvo/packsphere/actions/runs/51664400464) required a correction for test_worker_lifecycle_r251, where legacy settings lacked registry_backend.

21 focused tests passed, with five integration cases skipped locally. The previous run verified 48 database, six storage and 15 browser cases. Recheck all groups for the corrected source.

Earlier entries are historical.

### r331 · Qualify S3 registry, opt-in Stripe test checkout and offline FatturaPA on r331

Local checks on r331. Require all CI jobs. Last verified main [3f8cb2b](https://github.com/desalvo/packsphere/actions/runs/51655969463) passed 13/13.

Paid mode starts off. No live key, settlement, automatic billing or transmission to SdI. HTTP test doubles cover the Stripe boundary. Both XML examples passed local XSD 1.2.3 validation.

Garage and PostgreSQL passed direct revocation, APT publication, OCI transfer, interrupted registry recovery and stale writer checks. RPM publication requires CI. The PostgreSQL suite passed 48 tests. Chromium verified the EN and IT switch. Verified 12 manuals.

Historical v1 stays at 177.75/194 pending the exact CI. Hardware remains optional. No physical operations, tag, release, deploy or real transactions.

Earlier entries are historical.

### r330 · Archive verified r330 qualification and reconcile the global planning model

All 13 jobs passed on [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372), including RC qualification. Local replay verified every archived report and matched all three package digests.

1768 general tests passed at 79.39% coverage. All 24 skipped tests matched successful dedicated cases. Seven interrupted writer and worker processes, FUSE, 13 bilingual screens and the diagnostic catalog passed.

Both virtual HA trials preserved 2/2 jobs and refused stale writers. Cold recovery restored 2/2 and 4/4 acknowledged objects in 2.8175 and 2.9372 seconds. OCI passed 73 applicable cases. APT and DNF completed 48 steps from r327, r328 and r329 with disposable signer rotation.

177.75 of 194 original v1 points. Verified signer rotation, seven process interruptions, read-only kernel mount and bilingual diagnostics. Historical physical HA, native S3 repositories and live commercial services retain their previous scores. RC acceptance uses virtual HA, hybrid storage and the commercial sandbox.

See [r330 results](docs/validation/r330/RESULTS.md). No tag, release, deploy or real commercial operation. Always check qualification for any subsequent source commit.

Earlier entries are historical.

### r330 · Accept the pinned r329 upgrade source in the isolated native client

[c72adec](https://github.com/desalvo/packsphere/actions/runs/51652659562) failed the RPM upgrade probe on the r329 input at packaging/upgrade-client.sh line 11. [b70d795](https://github.com/desalvo/packsphere/actions/runs/51653281407) passed all 1767 general checks with 24 deferred tests verified in dedicated jobs.

The obsolete client expression allowed only 327 and 328. It failed before installing r329. The revised check accepts 327, 328 and 329 and retains the strictly increasing candidate check.

Eight isolated Bash checks passed. The regression test compares the client, the three builder SHAs, workflow and qualification baselines. Repeat all 48 steps before acceptance.

The first run on the expanded interruption and FUSE tests passed the 44 database tests and 14 browser and mount checks. It uses the same old native client. Check the corrected commit and keep the r329 evidence intact.

Earlier entries are historical.

### r330 · Require process interruption, read-only FUSE and bilingual diagnostic checks

[c72adec](https://github.com/desalvo/packsphere/actions/runs/51652659562) passed both VM scenarios and combined verification, OCI, clients, browser, runtime and PostgreSQL. That run does not cover the added probes.

Local PostgreSQL passed 44 checks including seven abrupt child terminations. Exclusive capture stayed blocked at each interruption point. Recovery respected commit boundaries, recorded one review per missing outcome and retried pending outbox work once.

Chromium exercised every configured error hint in English and Italian. Both loopback client tests passed without FUSE. Require the actual FUSE probe on the Ubuntu runner and check the exact case hashes. No runtime or schema change.

Virtual HA meets the agreed requirement. Keep real transactions, release publication and deployment disabled. Check RC qualification on the new commit.

Earlier entries are historical.

### r330 · Validate the r330 product matrix and harden job review, audit, monitoring and upgrades

The [r330 product assessment](docs/PRODUCT_STATUS_R330.md) records 176.65 of 194 planning points (91.1%). Local checks covered all 65 objectives, including all 17 deferred cases. Read the [operations guide](docs/OPERATIONS_R330_EN.md) for job review and alerts. Local r330 validation passed. Require the exact GitHub Actions run before accepting the new candidate. The last archived qualification covers r329.

Local r330 suite passed 1766 tests at 79.39% coverage. All 17 skipped cases verified by exact test identifiers in dedicated runs. PostgreSQL 37, registry 5, Garage 2, restore 1, browser and DAV 12. Counts overlap.

70 HTTP mutations and six read namespaces blocked during capture. Audited exhaustion and direct failure review survived fault injection and concurrent requests. Both jobs preserved after PostgreSQL promotion. Garage cold recovery on one host recovered 2/2 and 4/4 acknowledged objects.

Source and wheel built. All 114 wheel files, 12 PDF manuals, Ruff and two Prometheus rules checked. New workflow requires 48 native phases and key retirement checks. Local signing agent unavailable.

Keep HA virtual, commerce in sandbox and the documented hybrid storage profile. No tag, release, deployment or live billing. Recheck exact run and preserve r329 evidence. See docs/PRODUCT_STATUS_R330.md.

Baseline [b261f98](https://github.com/desalvo/packsphere/commit/b261f98049c2ce256f17a6aff7ca16327849cc67). Earlier entries below are historical.

### r329 · Archive the verified PackSphere 0.1.0 r329 release candidate

[ca95f7c](https://github.com/desalvo/packsphere/actions/runs/51614273500) — All 13 jobs passed including RC qualification. 1758 general tests passed at 79.36% coverage. The 13 environment-specific cases ran in the dedicated jobs. The three Gitleaks scans returned no matches. Both VM scenarios finished both jobs exactly once. Cold restores recovered 2/2 and 4/4 acknowledged objects in 2.3481 and 3.2826 seconds on one runner. The OCI suite passed 73 cases with six conditional skips. All 32 APT and DNF steps passed from r327 and r328. Private data and byte counts survived Docker, Podman and Kubernetes restarts. Local replay with the original CI artifacts reproduced all reports and confirmed the package hashes. [RC evidence](docs/validation/r329/RESULTS.md). The global v1 estimate remains 85.7%. Commercial sandbox only. No publication or deployment.

Check [RC qualification](docs/RC.md) on any later commit. Earlier records below are historical.

### r329 · Check PostgreSQL acknowledgement against the actual enqueue transaction

[85403da](https://github.com/desalvo/packsphere/actions/runs/51613592783) — Kubernetes passed with the Service created first. API, queue and outbox rolled out successfully. The replacement API pod preserved the private payload, quota and range accounting. Docker, Podman, Chromium, both VM scenarios, OCI and 1758 general tests at 79.36% coverage also passed. The isolated PostgreSQL drill stopped at its global flush comparison before checking the actual row. That global position may include unrelated WAL. The revised drill checks the submitting transaction ID, replay advancement, visibility and uniqueness immediately after acknowledgement, with no grace period. The next synchronous write must cover the original global position before any lease is claimed. Two local PostgreSQL 16.2 failover drills passed, each preserving two jobs and rebuilding a standby. Repeat the full CI including all 32 native steps on this source.

Check [RC qualification](docs/RC.md) on any later commit. Earlier records below are historical.

### r329 · Isolate the Kubernetes API port from Service environment variables

[3720e19](https://github.com/desalvo/packsphere/actions/runs/51610762562) — CI passed 1757 general tests at 79.36% coverage plus the environment-specific cases, virtual HA, both cold restores, OCI clients, Chromium and all 32 native steps. Independent downloads matched the package digests from both baselines. Rocky Linux 9.9 and 10.2, Debian 13 and Ubuntu 24.04 passed. Docker and Podman preserved data and usage on restart. The Kubernetes API entered CrashLoopBackOff while five workers ran. The launcher fails on a Service link URL in PACKSPHERE_PORT. Disable service links for that pod and declare the numerical port explicitly. Both the checked-in manifest and the generated setup are covered by 23 focused checks. The isolated runtime job now starts alongside the other tests and creates the Service first. Require the exact RC qualification run with the replacement pod before accepting any build.

Check [RC qualification](docs/RC.md) on any later commit. Earlier records below are historical.

### r329 · Check the native rollback schema and SFTP against the installed revision

[525a133](https://github.com/desalvo/packsphere/actions/runs/51610009497) — Both virtual HA scenarios, HA evidence, PostgreSQL, Chromium and both OCI jobs passed. The two cold restores recovered 2/2 and 4/4 objects in 3.2178 and 2.7505 seconds. The 73 applicable Distribution cases and six conditional skips matched the reviewed matrix. The old package probe expected every baseline to predate both SFTP and the sandbox. Inspection of 173bb6b shows both in r328. Retain the r327 absence checks and require both for r328 and r329, including rollback. Check the RC channel in the installed application. Sixteen local verification tests passed. The previous run is not used to qualify the candidate. Verify all four clients, both baselines, container restarts and the final digest report on this revision.

Check [RC qualification](docs/RC.md) on any later commit. Earlier records below are historical.

### Qualify PackSphere 0.1.0 r329 on the RC channel

Baseline 173bb6b https://github.com/desalvo/packsphere/actions/runs/51602139079 passed all eight jobs, 1747 tests, 12 environment skips and 79.35% coverage.

Locally verified all 12 manuals, 39 focused tests, the real HTTP restart probe and both PostgreSQL/Garage digest tests. Capturing PostgreSQL excluded all 69 HTTP mutations and six read namespaces. Local GPG agent sockets unavailable. Signatures require the isolated CI jobs.

Check RC qualification on this checkpoint. The job requires virtual HA, two DR restores, OCI, browser, server runtimes, signed repository replay and 32 native steps. Production, publication and live commerce are separate.

Product estimate 85.7%. 166.3 of 194 planning points for the unchanged global v1 scope. B09–B13 meet the application accounting criteria. Historical physical HA and commercial extensions remain in v1. The release decision is separate and requires the current CI run. [Current RC criteria](docs/RC.md). Earlier channel instructions below are historical.

### r328 · Remove predictable example credentials and scan files, manuals and new commits

[e9d4642](https://github.com/desalvo/packsphere/actions/runs/51598438943) — All eight jobs passed, including 1,735 general tests at 79.31% coverage, all four registry categories, private clients, five DR checks and 16 native package steps. No change to v1 points. Independent pre-change Gitleaks scan of the full 51-commit mirror found ten historical occurrences at seven current locations. Five synthetic fixtures and two WebDAV examples. No production secret identified in these matches. Private GitGuardian incidents were not accessible. Generate private Compose credentials, reject legacy placeholders, randomize test and CI authentication, refresh both published user PDFs and enforce a redacted scan. The local scan passed on the updated sources and published manuals, and rejected the previous example in an isolated index. See [secret handling and scan scope](docs/SECRET_SCANNING.md).

Check the workflow on the commit containing this checkpoint for the latest evidence. Keep the early channel.

### r328 · Isolated recovery, registry and native upgrade criteria passed

[049eb45](https://github.com/desalvo/packsphere/actions/runs/51596932319) — All eight jobs passed. The general suite passed 1,735 tests with 79.31% coverage and skipped 12 cases that require dedicated environments.

- Both cold recoveries passed on one host. Restored 2/2 and 4/4 acknowledged objects in 2.6261 s and 2.3848 s, with no writes lost under quiescence. Strict verification accepted all five DR rows. Lab objectives only.
- OCI Distribution 1.1.1 passed all 73 applicable cases with six conditional skips. Docker 28.0.4, Podman 4.9.3 and Apptainer 1.6.1 completed an authenticated image round trip. ORAS, crane and Skopeo also passed.
- APT and DNF verified signed repositories and completed installation, upgrade, rollback and a second upgrade on Ubuntu 24.04, Debian 13, Rocky Linux 9.9 and 10.2. The tests used a rebuilt r327 baseline and r328 with SQLite in x86-64 containers. PostgreSQL ran separately.

Product estimate 85.0% (164.9/194). See [results](docs/validation/r328/RESULTS.md) and [archived reports](docs/validation/r328/qualification/evidence.json).

Check the workflow on the commit containing this checkpoint for the latest evidence. Keep the early channel.

### r328 · Verify the complete DEB payload in minimal APT clients

[6e8756e](https://github.com/desalvo/packsphere/actions/runs/51596489933) — The private image transfer passed with Docker 28.0.4, Podman 4.9.3 and Apptainer 1.6.1. OCI Distribution passed all 73 applicable cases. Browser and PostgreSQL including site recovery passed. The previous run https://github.com/desalvo/packsphere/actions/runs/51595801855 passed install, upgrade, rollback and re-upgrade on Rocky 9.9 and 10.2. Ubuntu stopped after installing r327. An isolated dpkg reproduction showed the documentation filter suppressing the license. The disposable clients now explicitly retain it, compare both copies and print verification failures. Repeat both native jobs on this commit.

Check the workflow on the commit containing this checkpoint for the latest evidence. Keep the early channel.

### r328 · Challenge HTTPS registry clients at login and require separate repository grants

[ab35355](https://github.com/desalvo/packsphere/actions/runs/51595801855) — CI passed the four Distribution 1.1.1 categories (73 passed and six expected conditional skips), browser and PostgreSQL. The two cold restores recovered 2/2 and 4/4 objects in 2.2504 s and 2.3572 s on one runner with writes quiesced. Docker failed the first private push because the registry advertised its Bearer realm on a 200 response. HTTPS now challenges with 401. The unscoped login token cannot read or write private repositories. Five local checks passed including ORAS, crane, Skopeo and login scope isolation. Recheck Docker, Podman, Apptainer and both native jobs.

Check the workflow on the commit containing this checkpoint for the latest evidence. Keep the early channel.

### r328 · Site recovery, OCI and native upgrades

The [previous workflow](https://github.com/desalvo/packsphere/actions/runs/51592525031) passed all six jobs on `356851a`. The current workflow adds the following evidence for the triggering commit. Check the corresponding job result before accepting a report.

| CI artifact | What to verify |
| --- | --- |
| `site-recovery` | Two cold restores including return to a rebuilt origin, acknowledged writes, measured recovery time, configuration and writer exclusion. All processes share a disposable host. |
| `oci-conformance`, `oci-clients` | Pinned upstream Distribution 1.1.1 results and an image transferred through Docker and Podman into an Apptainer SIF. |
| `packsphere-upgrade-deb`, `packsphere-upgrade-rpm` | Signed repository checks and r327 → r328 → r327 → r328 with application reads on Ubuntu 24.04, Debian 13, Rocky 9 and Rocky 10.2. |

See the [site recovery drill](docs/SITE_RECOVERY.md), [OCI checks](docs/OCI_LIFECYCLE.md) and [native upgrade matrix](docs/NATIVE_UPGRADES.md) for the scope of the isolated CI labs. Per le prove isolate in CI consultare [ripristino di sito](docs/SITE_RECOVERY.md), [verifiche OCI](docs/OCI_LIFECYCLE.md) e [aggiornamenti nativi](docs/NATIVE_UPGRADES.md).

### HA accepted for release candidates and production · 24 December 2026

The owner accepts the [virtual HA workflow](tests/lab/virtual/README.md) for RC and production. Both HA criteria passed on `957a98c` in [three HA jobs](https://github.com/desalvo/packsphere/actions/runs/51588788656). [All six general jobs](https://github.com/desalvo/packsphere/actions/runs/51588788611) passed, including 1,706 general tests, dedicated coverage for 12 skipped cases and nine Chromium scenarios. Hardware tests are optional. This decision supersedes earlier physical test requirements in the historical checkpoints. Keep operational fencing in place for writers outside PackSphere.

Use the new `ha-acceptance` artifact for the two HA checks only. The remaining production checks are unchanged. The channel stays early and the v1 estimate stays at 160/194 (82.5%). Site recovery, broader OCI compatibility and native upgrade verification remain separate.

### r328 · VM evidence and mirror history

[Virtual HA lab](https://github.com/desalvo/packsphere/actions/runs/51587991207) passed all three jobs on `ad9f224`. [The archived reports](tests/lab/virtual/RESULTS.md) cover virtual network isolation and guest loss. Each pair recovered both acknowledged jobs once. Physical testing of B16 and B18 is now optional.

[Quality and packages](https://github.com/desalvo/packsphere/actions/runs/51587991206) passed PostgreSQL and quality at 79.10% coverage. Chromium found a dropped Preview click after saving mirror settings. Packaging was skipped. The new regression holds the history response until it checks that Preview cannot accept a click, then verifies the first preview POST and the authenticated download. It failed before the fix and passed locally with the list and job history rendered together. Check both workflow runs for the commit containing this change. No change to release channel or completion points.

### r328 · Virtual HA workflow

[Quality and packages](https://github.com/desalvo/packsphere/actions/runs/51580932770) passed all six jobs at `09dc138`. [The local r328 lab](tests/lab/virtual/RESULTS.md) passed both VM scenarios on one host. Direct disk writes continued during loss of connectivity. The new [virtual HA workflow](.github/workflows/ha-virtual.yml) runs a fresh pair for each fault and verifies both reports against the triggering commit and run. The 24 evidence regression checks passed locally. Check both workflows on this checkpoint for the remote result.

[Instructions in English and Italian](tests/lab/virtual/README.md). Physical failure domains remain unmeasured. The supervisor promotes explicitly. Product estimate remains 160/194 (82.5%). No release, deploy or physical shutdown.

### r328 · Follow-up after the first workflow

r328 follow-up preserves navigation during a workspace or language refresh, restores the initial loading status, isolates anonymous Skopeo authentication and checks revocation for direct SQL and S3 clients.

[The first workflow](https://github.com/desalvo/packsphere/actions/runs/51580099298) on `6598e76` failed a loading-state assertion, two navigation scenarios and anonymous access to the runner's default Skopeo credential path. After correction, the affected local checks passed. The [lab protocol](tests/lab/README.md) now checks an existing database session, reconnection, old S3 key rejection and replacement writes. These checks cover unprivileged clients on one host. For the complete regression and package outcome inspect the workflow on this checkpoint.

## r328 · 24 December 2026

r328 adds file and OCI lifecycle, authenticated streaming replication, SFTP and DAV virtual access, user and credential revocation, shared job admission, audit, capture guards, HA templates, bilingual administration and an isolated subscription and invoice simulator.

**Estimated product scope 82.5%** (160/194, previously 114.85/194). Model v1 retains all 24 capabilities and 41 weighted objectives, including the unimplemented S3-native registry, commercial production operations and optional hardware testing. The user authorized local tests and simulated commercial actions only. The channel stays early. No tag, release or production deployment.

[The r327 baseline](https://github.com/desalvo/packsphere/actions/runs/51574081812) passed all five jobs on `4b9f8b1`, including the Rocky 10.2 DNF post-install check. The r328 working tree passed local migrations, recovery, three OCI clients, Paramiko, browser workflows, signed sandbox retries and manual checks. Verify the Quality and packages run on the commit containing this checkpoint for the full results. See [test evidence](docs/validation/r328/RESULTS.md), [upgrade instructions](docs/OPERATIONS_R328_EN.md), [commercial sandbox](docs/COMMERCIAL_SANDBOX.md), [Italian manual](docs/OPERATIONS_R328_IT.md) and [backlog](docs/DEVELOPMENT_BACKLOG.json).

Next validate site restore, broader OCI interoperability and native package upgrade scenarios. Keep external environments and real payments untouched without explicit authorization. GitHub main remains authoritative.

### Prior checkpoints

### Single-host validation · r327

[All five CI jobs passed on c9daa7e](https://github.com/desalvo/packsphere/actions/runs/51571778828). The general suite passed 1,614 tests with 78.69% coverage. The five skipped cases passed in the dedicated integration job. Package tests covered a signed APT update, signed RPM metadata, installed API and CLI, and the Docker publisher tools.

The local lab verified that a synchronous enqueue waited during the WAL interruption and through delayed replay. After promotion a fresh standby replicated both completed jobs and a new setting. Independent host loss, true network partitions, physical writer exclusion, site recovery and host-level platform acceptance remain open.

[The extended run on dd521d4](https://github.com/desalvo/packsphere/actions/runs/51573239990) passed quality, PostgreSQL, S3, Docker and strict APT retrieval. Rocky Linux 10.2 installed a private signed RPM via DNF. Verification after installation failed without a diagnostic. The updated package includes a full EUPL copy under /opt/packsphere for clients that omit documentation. This workflow compares it against source and reports each verification stage. Check the latest workflow for the final outcome. The downloadable packages carry no lab signatures. No release, tag or deployment.


## r327 · 2026-12-24 · Previous checkpoint

r327 adds cross-protocol quotas, transactional usage and publication recovery, optional integrated storage, readiness, stricter transport and packaging checks, and PostgreSQL/Garage labs. Single-host gates passed. Full CI and multi-host qualification remain separate.

**Product estimate 59.2%** (114.85/194, weighted model v1, previously 85.82/194). The planning estimate includes optional work. The release channel remains early. No tag, release or deployment. [Baseline CI 50356747081](https://github.com/desalvo/packsphere/actions/runs/50356747081) passed all four jobs at `2b1b776`. Check the quality workflow on the commit containing this checkpoint for the exact r327 regression and packaging results.

Read [evidence and remaining gates](docs/validation/r327/RESULTS.md), [migration notes](docs/OPERATIONS_R327_EN.md), [quota rules](docs/QUOTA_ACCOUNTING_EN.md), [metering](docs/METERING.md) and [the lab protocol](tests/lab/README.md). Next validate loss of an independent node, network partition, fencing of direct clients and native signed client installs. Use isolated targets only. GitHub main is authoritative. Follow AGENTS.md and .handoff/PROTOCOL.md.

### Earlier checkpoints

Repository: [desalvo/packsphere](https://github.com/desalvo/packsphere) • authorized branch: `main`.

## Authoritative source status
**PackSphere 0.1.0-r326 IS IMPORTED ON GITHUB.** Source import commit `e2d196f5fe6529ff8ef59311c486e6689dc9d814`; PDF manual materialization commit `9baaa2cce1231df6c0828aaed8da298ee0da1b83`.

Independent comparison of the verified r326 archive against the GitHub main tree: **782/782 expected Git blob hashes matched**. The **12 PDF manuals** were additionally verified present with native file sizes and expected Git blob hashes. Existing UAHP root files preserved.

Verified r326 source archive checksum: `0a1fc9519d747f9b2016c8bf4b1f56d835d60bfa7c2fc77cef5580a3880e8f37` (40,009,195 bytes).

PDF metadata has been refreshed to r326 in commit `0a9ee230bb3e6a0ad7ef93c2b19dcbdedda28da3` by [successful GitHub Actions workflow](https://github.com/desalvo/packsphere/actions/runs/50345448054) running `scripts/build_manuals.py --check`. The preceding archive PDFs contained stale r325 version strings; this has been corrected on main. The overall quality gate still **fails Ruff**. Product progress is unchanged.

## Current quality and readiness
Historical product completion estimate: **44.2% (85.82/194)** weighted scope points; **pre-RC**, not production certification.

- On commit `e2d196f5`, GitHub quality workflow [50343976483](https://github.com/desalvo/packsphere/actions/runs/50343976483) **FAILED at `ruff check .`**. `scripts/check_release.py` succeeded; CI pytest and Docker/DEB/RPM package jobs were skipped. Do **not** claim CI green.
- PDF workflow [50343976419](https://github.com/desalvo/packsphere/actions/runs/50343976419) succeeded.
- Historical local r325 complete suite: 1539 passed, 1 warning; local r326 selected tests: 33 passed. The full suite **has not been certified on the GitHub r326 commit**.
- B08–B13, coverage, Ruff cleanup and live PostgreSQL/S3/HA/DR/infrastructure gates remain open.

## AI-independent continuation (ChatGPT, Claude, others)
Read [AGENTS.md](AGENTS.md), [.handoff/PROTOCOL.md](.handoff/PROTOCOL.md), [.handoff/state.json](.handoff/state.json), [.handoff/tasks.json](.handoff/tasks.json), [.handoff/history.jsonl](.handoff/history.jsonl), [AI_RESUME_PROMPTS.md](AI_RESUME_PROMPTS.md), [docs/HANDOFF_STANDALONE.md](docs/HANDOFF_STANDALONE.md), [docs/DEVELOPMENT_STATUS.md](docs/DEVELOPMENT_STATUS.md), and [backlog](docs/DEVELOPMENT_BACKLOG.json).

Start from verified latest `main` SHA; inspect newer remote commits and CI. Prioritize **PS-02: Ruff and CI remediation**, then the B08–B13 functional gates (PS-03). Preserve data and avoid force-push/merge/tag/release/deployment without permission. GitHub is the **sole authoritative source**. ChatGPT Library stores only a versioned fallback copy of this handoff.

## Current CI remediation checkpoint

The imported r326 source remains authoritative. Existing Ruff debt: **1763 diagnostics**, captured in `docs/validation/ruff-legacy-baseline.json` (per file/code/message). The main-branch CI uses `scripts/ruff_regression_gate.py` to reject any new violations or increased counts. **A strict `ruff check .` is still mandatory on tags/releases**; the project is not lint-clean and not RC-ready. The staged lint gate and ancestry validator passed in CI 50346645024; full test and package outcome remain pending. See PS-02 in `.handoff/tasks.json`. All B08–B13 gaps and infrastructure validation remain open.

## Protected source-of-truth checkpoint policy

Every code, test, packaging, deployment, workflow, or release-metadata change must include in **the same commit** updates to `HANDOFF.md`, `.handoff/state.json` and `.handoff/history.jsonl`. CI enforces this via `scripts/check_handoff_commit.py`, in addition to `python .handoff/validate.py`. Do not bypass these controls. Non-code documentation-only changes may omit the checkpoint. GitHub `main` is authoritative, never a local ZIP or ChatGPT Library copy.

## Ruff remediation workflow (pre-RC)

A separate read-only [Ruff remediation preview workflow](.github/workflows/ruff-remediation.yml) prepares **safe Ruff fixes and formatting in a disposable checkout**, runs the complete test suite and uploads a reviewable patch. This workflow never pushes or merges. Do not apply a patch without checking test results, reviewing the changes, and co-committing updated UAHP files. The **1,763-issue historical baseline remains debt**; a release tag still requires a fully clean `ruff check .`.

Ruff preview now includes `ruff-fixed-files.tar.gz` with proposed complete changed files, in addition to the unified patch; no automated commit is performed. Verify full suite and review changes before applying.

The initial Ruff safe-fix preview failed because removing fixture imports during pytest collection and brittle source-string tests broke the suite. We now use **format-only** preview and source-inspection tests that tolerate formatting; 6 targeted local checks passed. Do not treat the first preview as safe to merge.

## Full PDF manuals (user-visible, source-of-truth)

All **12 complete PDF manuals** for r326 are published as ordinary `docs/PackSphere-*-IT.pdf` and `docs/PackSphere-*-EN.pdf` files. [Open the manual index](docs/MANUALS.md) for direct downloads. Do **not** confuse internal `docs/.pdf-parts/` recovery chunks with the final PDF files. Quality CI now runs `python scripts/build_manuals.py --check`, checking that every final PDF has readable pages and the current release metadata. This checkpoint does not certify production deployment or outstanding B08–B13 features.

## Verified complete manual and package checkpoint

On GitHub commit `09216b1652ae28db161083c326ee16635829729c`, [quality workflow 50348757012](https://github.com/desalvo/packsphere/actions/runs/50348757012) **PASSED in all four jobs**: pytest/coverage, complete-PDF verification for all 12 bilingual manuals, DEB, RPM and Docker. [PDF workflow 50348756958](https://github.com/desalvo/packsphere/actions/runs/50348756958) also passed. Direct single-file PDF downloads are indexed at [docs/MANUALS.md](docs/MANUALS.md). The internal chunk directories are not the manuals.

Status: **pre-RC**. Ruff's original 1,763 violations were reduced to 403 only in a **tested disposable formatter preview**, not yet applied to authoritative `main`. Release tag still demands clean full Ruff; B08–B13 and live PostgreSQL/S3/HA/DR remain open.

## Verified Ruff formatting checkpoint — 2026-12-18

**406 Python files** imported from passing Ruff format-only preview [50347995484](https://github.com/desalvo/packsphere/actions/runs/50347995484), matching all blob hashes. **1554 tests passed** (2 warnings), legacy Ruff diagnostics reduced **1763 → 403**. CI on this exact formatted commit remains pending. Mandatory full clean Ruff release gate, B08–B13, PostgreSQL/S3 and HA/DR gates remain open. See [Ruff evidence](docs/validation/ruff-formatting-evidence.md). GitHub main is authoritative; Library is only backup.

Format checkpoint CI [50349821975](https://github.com/desalvo/packsphere/actions/runs/50349821975) found one new S608 due to relocated inline `noqa` on a quoted/escaped PostgreSQL identifier. Narrow annotation moved to SQL f-string line; no baseline expansion. New CI pending.

## Safe import cleanup preview

An isolated Ruff preview targets **F401/E401 safe fixes only** for application and script modules, excluding pytest tests/fixtures and `__init__.py` public exports. It runs the full suite and exports reviewed patch/snapshots without modifying `main`; no RC or clean-lint assertion.

## Safe import cleanup checkpoint — 2026-12-18

Validated [Ruff remediation preview 50350434841](https://github.com/desalvo/packsphere/actions/runs/50350434841) fixed 43 `F401/E401` diagnostics in 18 application/script files, verified 18/18 hashes. Preview passed **1554 tests (2 warnings)**, Ruff 403 → **359**. No fixture imports removed. Full strict Ruff release gate remains red; exact post-import CI pending. Product progress 44.2% unchanged; see [evidence](docs/validation/ruff-safe-import-evidence.md).

## WebDAV mirror XML hardening — 2026-12-18

Remote PROPFIND XML now uses `defusedxml` with DTD, entity and external-reference parsing disabled; malformed documents fail closed as `MirrorError`. Runtime dependency and regression tests are committed with this UAHP checkpoint. Run GitHub quality/coverage and actual WebDAV mirror interoperability tests before RC; no live deployment was performed. Strict zero-debt Ruff and B08–B13 remain incomplete.

## Pytest fixture cleanup — 2026-12-18

The shared `client` fixture is now registered from `tests/conftest.py` instead of redundantly imported into **43 modules** where test function arguments shadowed it. No lint rules disabled, no legacy baseline enlarged; targeted local 18 tests passed. Full CI on this commit is mandatory before considering this refactor validated. For release, Ruff must be fully clean and B08–B13 plus infrastructure DR gates remain outstanding.

Fixture refactor CI [50353126989](https://github.com/desalvo/packsphere/actions/runs/50353126989) measured **255 Ruff findings** (down from 359) but failed on one newly unused module-level `auth` import. The redundant import has been removed; full CI of the follow-up commit is pending. No baseline increase or RC claim.

## Fixture-safe lint cleanup preview — 2026-12-18

After the shared client fixture refactor, [quality CI 50353469627](https://github.com/desalvo/packsphere/actions/runs/50353469627) passed **1560 tests**, reducing outstanding Ruff findings to **252** (no baseline expansion). A separate [fixture-safe F401 preview](.github/workflows/ruff-test-import-preview.yml) masks imported fixtures, applies only Ruff's safe unused-import fixes in a disposable checkout, restores fixture imports byte-for-byte, and runs the entire suite before offering a patch. **No automatic push**. Strict zero-debt Ruff remains a release requirement; B08–B13 and live PostgreSQL/S3/HA/DR gates remain open.

Fixture-safe Ruff preview masking now correctly handles padded URL-safe Base64 markers, ensuring imports can be restored byte-for-byte before tests. The workflow never alters main automatically.

Fixture-safe import preview also retriggers on helper or helper-test changes, preventing tests of stale masking code.

## Fixture-safe Ruff F401 cleanup — 2026-12-18

**92 test files** imported from passing preview [50354450929](https://github.com/desalvo/packsphere/actions/runs/50354450929). **131 safe F401 findings removed**, reducing Ruff from 252 to **121** in preview; **1564 tests passed** (2 warnings). All 92 Git blob hashes matched. Existing fixture discovery remained intact; no broad Ruff exemptions added. Exact GitHub CI on this commit is pending. Strict clean Ruff on release tags and B08–B13 plus infrastructure DR gates remain mandatory. GitHub source remains authoritative.

## Manual PDF gate hardening — 2026-12-18

The 12-PDF verification and cover-panel placement checks now use explicit exception paths instead of optimization-sensitive `assert`, so `python -O scripts/build_manuals.py --check` cannot silently bypass page-count and release-metadata requirements. Targeted tests are committed; exact CI validation remains pending. Strict Ruff, B08–B13 and live infrastructure acceptance remain open.

CI [50356121555](https://github.com/desalvo/packsphere/actions/runs/50356121555) reported 1566 passing tests, one failed newly added PDF-short test (77.13% coverage). Fix checks page count before text extraction; updated CI pending. No lint baseline expansion or RC claim.
