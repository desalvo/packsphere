#!/usr/bin/env python3
"""Build substantive, versioned, bilingual PackSphere PDF manuals from source documentation.

Requires reportlab. All endpoint lists are parsed from the source, not guessed.
"""

from __future__ import annotations
import argparse
from datetime import datetime, timezone
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    BaseDocTemplate,
    PageTemplate,
    Frame,
    Paragraph,
    Spacer,
    PageBreak,
    Table,
    TableStyle,
    Flowable,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs"
VERSION = (ROOT / "VERSION").read_text().strip()
REVISION = (ROOT / "REVISION").read_text().strip()
BUILD = (ROOT / "BUILD_INFO").read_text().strip()
RELEASE = f"{VERSION}-r{REVISION}"
RELEASE_DATE = (
    datetime.strptime(BUILD[:8], "%Y%m%d").strftime("%Y-%m-%d")
    if len(BUILD) >= 8 and BUILD[:8].isdigit()
    else datetime.now(timezone.utc).strftime("%Y-%m-%d")
)
AUTHOR = "Alessandro De Salvo"
EMAIL = "braket71@gmail.com"
REPOSITORY = "https://github.com/desalvo/packsphere"
COVER = ROOT / "assets/manual-cover.jpg"
LOGO = ROOT / "assets/logo.png"
PAGE_W, PAGE_H = A4
NAVY = colors.HexColor("#132946")
BLUE = colors.HexColor("#25659d")
MUTED = colors.HexColor("#586579")
FONTS = [
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "PS"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "PSB"),
]
for path, name in FONTS:
    if Path(path).exists():
        pdfmetrics.registerFont(TTFont(name, path))
REG = "PS" if "PS" in pdfmetrics.getRegisteredFontNames() else "Helvetica"
BOLD = "PSB" if "PSB" in pdfmetrics.getRegisteredFontNames() else "Helvetica-Bold"

KINDS = {
    "USER": ("User Manual", "Manuale utente"),
    "ADMIN": ("Administrator Manual", "Manuale amministratore"),
    "DEPLOYMENT": ("Installation and Deployment Guide", "Guida installazione e deployment"),
    "DEVELOPER": ("Developer and API Manual", "Manuale sviluppatore e API"),
    "SECURITY": ("Security and Operations Manual", "Manuale sicurezza e operazioni"),
    "PROJECT": ("Architecture and Project Guide", "Guida architettura e progetto"),
}
SOURCES = {
    "USER": [
        "USER",
        "WEBDAV",
        "OCI",
        "OCI_MIRROR_IMPORT",
        "OCI_REMOTE_PULL",
        "QUEUE_LIMITS",
        "REPOSITORY_MAINTENANCE",
        "MIRROR",
        "MIRROR_RECONCILIATION_EN",
        "MIRROR_RECONCILIATION_IT",
        "MIRROR_AUDIT_EN",
        "MIRROR_AUDIT_IT",
    ],
    "ADMIN": [
        "RECOVERY_BENCHMARK",
        "DR_CLOSURE_GATES_R299_IT",
        "BACKUP_SAFETY_R197_EN",
        "BACKUP_SAFETY_R197_IT",
        "BACKUP_INVENTORY_R195_EN",
        "BACKUP_INVENTORY_R195_IT",
        "BACKUP_CATALOG_AUTH_R194_EN",
        "BACKUP_CATALOG_AUTH_R194_IT",
        "OFFLINE_ATOMIC_RESTORE_R170_EN",
        "OFFLINE_ATOMIC_RESTORE_R170_IT",
        "BILLING_PORTFOLIO_R131_EN",
        "BILLING_PORTFOLIO_R131_IT",
        "BILLING_SETTLEMENT_R130_EN",
        "BILLING_SETTLEMENT_R130_IT",
        "BILLING_RECEIPTS_R129_EN",
        "BILLING_RECEIPTS_R129_IT",
        "BILLING_DOCUMENT_R128_EN",
        "BILLING_DOCUMENT_R128_IT",
        "BILLING_AUDIT_R127_EN",
        "BILLING_AUDIT_R127_IT",
        "BILLING_REVIEW_R126_EN",
        "BILLING_REVIEW_R126_IT",
        "BILLING_STATEMENT_R125_EN",
        "BILLING_STATEMENT_R125_IT",
        "BILLING_RECONCILIATION_R124_EN",
        "BILLING_RECONCILIATION_R124_IT",
        "BILLING_DRAFTS_R123_EN",
        "BILLING_DRAFTS_R123_IT",
        "BILLING_PREVIEW",
        "CAPTURE_FINALIZATION_R154_EN",
        "CAPTURE_FINALIZATION_R154_IT",
        "SOURCE_CONSISTENCY_R153_EN",
        "SOURCE_CONSISTENCY_R153_IT",
        "RECOVERY_S3_POSTCHECK_R150_EN",
        "RECOVERY_S3_POSTCHECK_R150_IT",
        "COORDINATED_CAPTURE_R121_EN",
        "COORDINATED_CAPTURE_R121_IT",
        "COORDINATED_CAPTURE_R120_EN",
        "COORDINATED_CAPTURE_R120_IT",
        "RECOVERY_EXCLUSION_R119_EN",
        "RECOVERY_EXCLUSION_R119_IT",
        "COORDINATED_CAPTURE_R118_EN",
        "COORDINATED_CAPTURE_R118_IT",
        "RECOVERY_FINAL_VERIFICATION_R117_EN",
        "RECOVERY_FINAL_VERIFICATION_R117_IT",
        "ADMIN",
        "AUDIT",
        "BACKUP_DR",
        "MIRROR",
        "OCI_MIRROR_IMPORT",
        "OCI_REMOTE_PULL",
        "SQLITE_RESTORE",
        "POSTGRES_RESTORE",
        "CONFIGURATION_RECOVERY",
        "ENCRYPTED_SECRETS_RECOVERY",
        "POST_RESTORE_SMOKE",
        "QUEUE_LIMITS",
        "STORAGE",
        "S3_RECOVERY_EN",
        "S3_RECOVERY_IT",
        "S3_RECOVERY_VERIFY_EN",
        "S3_RECOVERY_VERIFY_IT",
        "RECOVERY_R98_EN",
        "RECOVERY_R98_IT",
        "RECOVERY_R99_EN",
        "RECOVERY_R99_IT",
        "RECOVERY_R113_EN",
        "RECOVERY_R113_IT",
        "RECOVERY_READINESS_R114_EN",
        "RECOVERY_READINESS_R114_IT",
        "RECOVERY_DRILL_R115_EN",
        "RECOVERY_DRILL_R115_IT",
        "LEDGER",
        "MIRROR",
        "MIRROR_RECONCILIATION_EN",
        "MIRROR_RECONCILIATION_IT",
        "MIRROR_AUDIT_EN",
        "MIRROR_AUDIT_IT",
    ],
    "DEPLOYMENT": [
        "TRUST_CHECK_R179_EN",
        "TRUST_CHECK_R179_IT",
        "OFFLINE_ATOMIC_RESTORE_R170_EN",
        "OFFLINE_ATOMIC_RESTORE_R170_IT",
        "POSTGRES_OPERATIONS_R161_EN",
        "POSTGRES_OPERATIONS_R161_IT",
        "MIRROR_FENCING_R158_EN",
        "MIRROR_FENCING_R158_IT",
        "CAPTURE_FINALIZATION_R154_EN",
        "CAPTURE_FINALIZATION_R154_IT",
        "SOURCE_CONSISTENCY_R153_EN",
        "SOURCE_CONSISTENCY_R153_IT",
        "RECOVERY_S3_POSTCHECK_R150_EN",
        "RECOVERY_S3_POSTCHECK_R150_IT",
        "COORDINATED_CAPTURE_R121_EN",
        "COORDINATED_CAPTURE_R121_IT",
        "COORDINATED_CAPTURE_R120_EN",
        "COORDINATED_CAPTURE_R120_IT",
        "RECOVERY_EXCLUSION_R119_EN",
        "RECOVERY_EXCLUSION_R119_IT",
        "COORDINATED_CAPTURE_R118_EN",
        "COORDINATED_CAPTURE_R118_IT",
        "RECOVERY_FINAL_VERIFICATION_R117_EN",
        "RECOVERY_FINAL_VERIFICATION_R117_IT",
        "DEPLOYMENT",
        "STORAGE",
        "S3_RECOVERY_EN",
        "S3_RECOVERY_IT",
        "S3_RECOVERY_VERIFY_EN",
        "S3_RECOVERY_VERIFY_IT",
        "RECOVERY_R98_EN",
        "RECOVERY_R98_IT",
        "RECOVERY_R99_EN",
        "RECOVERY_R99_IT",
        "RECOVERY_R113_EN",
        "RECOVERY_R113_IT",
        "RECOVERY_READINESS_R114_EN",
        "RECOVERY_READINESS_R114_IT",
        "RECOVERY_DRILL_R115_EN",
        "RECOVERY_DRILL_R115_IT",
        "OCI_MIRROR_IMPORT",
        "OCI_REMOTE_PULL",
        "REPOSITORY_SIGNING",
        "BACKUP_DR",
        "MIRROR",
        "SQLITE_RESTORE",
        "POSTGRES_RESTORE",
        "CONFIGURATION_RECOVERY",
        "ENCRYPTED_SECRETS_RECOVERY",
        "POST_RESTORE_SMOKE",
        "QUEUE_LIMITS",
    ],
    "DEVELOPER": [
        "GITHUB_OIDC_R175_EN",
        "GITHUB_OIDC_R175_IT",
        "BILLING_SETTLEMENT_R130_EN",
        "BILLING_SETTLEMENT_R130_IT",
        "BILLING_AUDIT_R127_EN",
        "BILLING_AUDIT_R127_IT",
        "BILLING_REVIEW_R126_EN",
        "BILLING_REVIEW_R126_IT",
        "BILLING_STATEMENT_R125_EN",
        "BILLING_STATEMENT_R125_IT",
        "BILLING_RECONCILIATION_R124_EN",
        "BILLING_RECONCILIATION_R124_IT",
        "BILLING_DRAFTS_R123_EN",
        "BILLING_DRAFTS_R123_IT",
        "BILLING_PREVIEW",
        "DEVELOPER",
        "OCI",
        "OCI_MIRROR_IMPORT",
        "OCI_REMOTE_PULL",
        "REPOSITORY_MAINTENANCE",
        "LEDGER",
        "RELEASE_R31",
    ],
    "SECURITY": [
        "DR_CLOSURE_GATES_R299_IT",
        "BACKUP_SAFETY_R197_EN",
        "BACKUP_SAFETY_R197_IT",
        "BACKUP_INVENTORY_R195_EN",
        "BACKUP_INVENTORY_R195_IT",
        "BACKUP_CATALOG_AUTH_R194_EN",
        "BACKUP_CATALOG_AUTH_R194_IT",
        "TRUST_CHECK_R179_EN",
        "TRUST_CHECK_R179_IT",
        "GITHUB_OIDC_R175_EN",
        "GITHUB_OIDC_R175_IT",
        "OFFLINE_ATOMIC_RESTORE_R170_EN",
        "OFFLINE_ATOMIC_RESTORE_R170_IT",
        "MIRROR_FENCING_R158_EN",
        "MIRROR_FENCING_R158_IT",
        "SECURITY_R148_EN",
        "SECURITY_R148_IT",
        "PRODUCTION_REPORT_INTEGRITY_R147_EN",
        "PRODUCTION_REPORT_INTEGRITY_R147_IT",
        "PRODUCTION_GATES_R146_EN",
        "PRODUCTION_GATES_R146_IT",
        "RPM_HARDENING_R143_EN",
        "RPM_HARDENING_R143_IT",
        "RPM_ISOLATED_TRUST_R141_EN",
        "RPM_ISOLATED_TRUST_R141_IT",
        "RPM_POLICY_BINDING_R140_EN",
        "RPM_POLICY_BINDING_R140_IT",
        "REPOSITORY_SIGNED_ONLY_R139_EN",
        "REPOSITORY_SIGNED_ONLY_R139_IT",
        "RPM_PACKAGE_SIGNATURE_R138_EN",
        "RPM_PACKAGE_SIGNATURE_R138_IT",
        "ENFORCED_SIGNING_R137_EN",
        "ENFORCED_SIGNING_R137_IT",
        "SIGNING_POLICY_R136_EN",
        "SIGNING_POLICY_R136_IT",
        "REPOSITORY_SIGNATURE_CONSISTENCY_R135_EN",
        "REPOSITORY_SIGNATURE_CONSISTENCY_R135_IT",
        "SECURITY",
        "AUDIT",
        "OCI_MIRROR_IMPORT",
        "OCI_REMOTE_PULL",
        "BACKUP_DR",
        "REPOSITORY_SIGNING",
        "R32_SECURITY",
    ],
    "PROJECT": [
        "OFFLINE_ATOMIC_RESTORE_R170_EN",
        "OFFLINE_ATOMIC_RESTORE_R170_IT",
        "BILLING_SETTLEMENT_R130_EN",
        "BILLING_SETTLEMENT_R130_IT",
        "BILLING_AUDIT_R127_EN",
        "BILLING_AUDIT_R127_IT",
        "BILLING_REVIEW_R126_EN",
        "BILLING_REVIEW_R126_IT",
        "BILLING_STATEMENT_R125_EN",
        "BILLING_STATEMENT_R125_IT",
        "BILLING_RECONCILIATION_R124_EN",
        "BILLING_RECONCILIATION_R124_IT",
        "BILLING_DRAFTS_R123_EN",
        "BILLING_DRAFTS_R123_IT",
        "BILLING_PREVIEW",
        "CAPTURE_FINALIZATION_R154_EN",
        "CAPTURE_FINALIZATION_R154_IT",
        "SOURCE_CONSISTENCY_R153_EN",
        "SOURCE_CONSISTENCY_R153_IT",
        "RECOVERY_S3_POSTCHECK_R150_EN",
        "RECOVERY_S3_POSTCHECK_R150_IT",
        "COORDINATED_CAPTURE_R121_EN",
        "COORDINATED_CAPTURE_R121_IT",
        "COORDINATED_CAPTURE_R120_EN",
        "COORDINATED_CAPTURE_R120_IT",
        "RECOVERY_EXCLUSION_R119_EN",
        "RECOVERY_EXCLUSION_R119_IT",
        "COORDINATED_CAPTURE_R118_EN",
        "COORDINATED_CAPTURE_R118_IT",
        "RECOVERY_FINAL_VERIFICATION_R117_EN",
        "RECOVERY_FINAL_VERIFICATION_R117_IT",
        "PROJECT",
        "ROADMAP",
        "OCI_MIRROR_IMPORT",
        "OCI_REMOTE_PULL",
        "OCI_REPLICATION_EN",
        "OCI_REPLICATION_IT",
        "STORAGE",
        "S3_RECOVERY_EN",
        "S3_RECOVERY_IT",
        "S3_RECOVERY_VERIFY_EN",
        "S3_RECOVERY_VERIFY_IT",
        "RECOVERY_R98_EN",
        "RECOVERY_R98_IT",
        "RECOVERY_R99_EN",
        "RECOVERY_R99_IT",
        "RECOVERY_R113_EN",
        "RECOVERY_R113_IT",
        "RECOVERY_READINESS_R114_EN",
        "RECOVERY_READINESS_R114_IT",
        "RECOVERY_DRILL_R115_EN",
        "RECOVERY_DRILL_R115_IT",
        "LEDGER",
        "REPOSITORY_MAINTENANCE",
        "MIRROR",
        "MIRROR_RECONCILIATION_EN",
        "MIRROR_RECONCILIATION_IT",
        "MIRROR_AUDIT_EN",
        "MIRROR_AUDIT_IT",
    ],
}
ENDPOINT_CATEGORIES = {
    "USER": ["/api/login", "/api/me", "/api/tenants", "/files/", "/api/ci/", "/auth/token"],
    "ADMIN": ["/api/admin/", "/api/users", "/api/tenants", "/api/billing/"],
    "DEPLOYMENT": ["/healthz", "/api/info", "/api/login", "/api/admin/settings/"],
    "DEVELOPER": ["/api/", "/auth/token", "/v2/", "/repositories/", "/snapshots/"],
    "SECURITY": ["/api/admin/audit", "/api/login", "/api/me/password", "/api/tenants/{slug}/credentials"],
    "PROJECT": ["/healthz", "/api/info", "/api/tenants", "/api/admin/"],
}


def endpoints():
    routes = []
    for path in (ROOT / "packsphere").glob("*.py"):
        txt = path.read_text(encoding="utf-8")
        for m in re.finditer(r"@(?:app|router)\.(get|post|put|patch|delete|head)\(\s*[\'\"]([^\'\"]+)", txt):
            routes.append((m.group(1).upper(), m.group(2), path.name))
    return sorted(set(routes), key=lambda x: (x[1], x[0]))


def prose_sections(kind, lang):
    it = lang == "IT"
    common = [
        (
            "Prerequisites and access" if not it else "Prerequisiti e accesso",
            [
                "Use a trusted HTTPS origin. Ask an administrator for an account and tenant membership. Obtain an access token through POST /api/login and send Authorization: Bearer <token> on private requests. Never include credentials in support tickets or screenshots."
                if not it
                else "Utilizzare un indirizzo HTTPS attendibile. Richiedere all’amministratore account e appartenenza al tenant. Ottenere un token da POST /api/login e inviare Authorization: Bearer <token> nelle richieste private. Non inserire credenziali in ticket o screenshot.",
                "Open /docs on the running instance for the authoritative OpenAPI request schemas and examples; validate endpoint availability against your deployed build."
                if not it
                else "Aprire /docs sull’istanza in esecuzione per schemi ed esempi OpenAPI effettivi; verificare sempre la disponibilità degli endpoint sulla build installata.",
            ],
        ),
    ]
    kinddata = {
        "USER": [
            (
                "Getting started" if not it else "Primo accesso",
                [
                    "1. Ask for an account and a tenant assignment. 2. Authenticate using /api/login. 3. Verify your identity with GET /api/me. 4. Check visible tenants with GET /api/tenants. 5. Upload only approved data and confirm successful publication."
                    if not it
                    else "1. Richiedere account e assegnazione tenant. 2. Autenticarsi su /api/login. 3. Verificare l’identità con GET /api/me. 4. Consultare i tenant disponibili con GET /api/tenants. 5. Caricare soltanto dati autorizzati e verificare la pubblicazione."
                ],
            ),
            (
                "Upload, retrieve and publish artifacts"
                if not it
                else "Caricamento, download e pubblicazione artefatti",
                [
                    "Upload using POST /api/tenants/{slug}/artifacts/{name}. Include a visibility parameter when required. Inspect the tenant artifacts listing after a successful response. Public artifacts are reachable at /files/{slug}/{name}; private access requires credentials. For APT/RPM publishing, first stage artifacts, then use /api/tenants/{slug}/publish. Treat signing and external distribution as experimental until separately validated."
                    if not it
                    else "Caricare con POST /api/tenants/{slug}/artifacts/{name}. Indicare la visibilità quando necessario. Dopo il successo, verificare l’elenco degli artefatti del tenant. I file pubblici sono raggiungibili da /files/{slug}/{name}; gli accessi privati richiedono credenziali. Per APT/RPM prima caricare i pacchetti, quindi usare /api/tenants/{slug}/publish. Firma e distribuzione esterna rimangono sperimentali fino a collaudo."
                ],
            ),
            (
                "Read-only WebDAV access" if not it else "Accesso WebDAV in sola lettura",
                [
                    "Create a dedicated WebDAV token with POST /api/me/dav-tokens, store the resulting secret immediately, and mount the dedicated WebDAV endpoint using the client supported by your operating system. The endpoint is read-only; edits and deletes must use the authenticated API. Revoke unused tokens with DELETE /api/me/dav-tokens/{token_id}."
                    if not it
                    else "Creare un token WebDAV dedicato tramite POST /api/me/dav-tokens, custodire immediatamente il segreto e montare l’endpoint WebDAV con il client del sistema operativo. Il servizio è in sola lettura; modifiche e cancellazioni devono utilizzare API autorizzate. Revocare i token inutilizzati con DELETE /api/me/dav-tokens/{token_id}."
                ],
            ),
            (
                "Common errors and recovery" if not it else "Errori comuni e recupero",
                [
                    "401: token missing or expired; authenticate again. 403: insufficient role or tenant membership; contact the administrator. 404: incorrect resource or visibility; verify tenant and artifact name. 413: upload limit exceeded; request a permitted configuration change. 409: conflicting state, quota or idempotency; verify the existing object before retrying. Never retry publication blindly after an ambiguous network failure."
                    if not it
                    else "401: token assente o scaduto; autenticarsi nuovamente. 403: ruolo o appartenenza insufficienti; contattare l’amministratore. 404: risorsa o visibilità errata; controllare tenant e nome. 413: limite di upload; richiedere una modifica autorizzata. 409: conflitto di stato, quota o idempotenza; verificare l’oggetto esistente prima di riprovare. Evitare ripubblicazioni automatiche dopo errori di rete ambigui."
                ],
            ),
        ],
        "ADMIN": [
            (
                "Secure initial administration" if not it else "Amministrazione iniziale sicura",
                [
                    "Set a strong PACKSPHERE_JWT_SECRET and bootstrap password before first run. Bootstrap only operates with an empty users table. Create ordinary users, associate them with tenants, assign minimum required rights, and remove bootstrap credentials after initialization. Keep administrative APIs behind HTTPS and restricted network access."
                    if not it
                    else "Impostare PACKSPHERE_JWT_SECRET robusto e password bootstrap prima del primo avvio. Il bootstrap funziona soltanto con la tabella utenti vuota. Creare utenti, associare tenant, assegnare i permessi minimi e rimuovere le credenziali bootstrap dopo l’inizializzazione. Proteggere le API amministrative tramite HTTPS e accesso di rete limitato."
                ],
            ),
            (
                "Audit search, retention and manual purge" if not it else "Ricerca audit, retention e purge manuale",
                [
                    "Open Administration > Audit. Default retention is 365 days and initial page size 10. Filter by actor, tenant, action, outcome and time range. Preview purge by UTC cutoff or number of newest records to keep before confirmation. Review scope carefully: deletion is irreversible. The automatic audit maintenance worker runs independently of backups. Export filtered events to CSV for authorized review."
                    if not it
                    else "Aprire Amministrazione > Audit. Retention predefinita 365 giorni e 10 righe per pagina. Filtrare per attore, tenant, azione, esito e intervallo temporale. Visualizzare l’anteprima del purge per data UTC oppure per numero di record recenti da conservare. Verificare attentamente l’ambito: la cancellazione è irreversibile. Il worker di manutenzione audit opera indipendentemente dai backup. Esportare i record filtrati in CSV solo per finalità autorizzate."
                ],
            ),
            (
                "Jobs, quotas, backups and restore" if not it else "Job, quote, backup e ripristino",
                [
                    "Review /api/admin/jobs for failures and retries. Configure admission limits using /api/admin/settings/limits; storage reservations must be reconciled after interrupted uploads. Schedule database backups and verify download integrity. A database-only backup does not replace a full artifact-storage backup; perform disaster-recovery drills before production use."
                    if not it
                    else "Controllare /api/admin/jobs per errori e retry. Configurare limiti tramite /api/admin/settings/limits; le prenotazioni devono essere riconciliate dopo upload interrotti. Pianificare backup del database e verificare l’integrità dei download. Un backup del solo database non sostituisce quello degli artefatti; eseguire esercitazioni di disaster recovery prima della produzione."
                ],
            ),
        ],
        "DEPLOYMENT": [
            (
                "Choose a deployment topology" if not it else "Scelta dell’architettura di installazione",
                [
                    "Available targets are Docker, Podman, Kubernetes, and native Linux. Provision PostgreSQL and persistent storage first. The wizard generates deployment files; it does not automatically provision external PostgreSQL, certificates, or production HA. Always separate application secrets from the source repository."
                    if not it
                    else "I target sono Docker, Podman, Kubernetes e Linux nativo. Predisporre PostgreSQL e storage persistente. Il wizard genera file di deployment ma non configura automaticamente PostgreSQL esterno, certificati o HA di produzione. Tenere i segreti fuori dal repository."
                ],
            ),
            (
                "Run the installation wizard" if not it else "Eseguire il wizard di installazione",
                [
                    "From the project root run: python3 scripts/install_packsphere.py --mode docker --output-dir ./generated. Replace docker with podman, kubernetes or native as appropriate. For noninteractive installation supply PACKSPHERE_BOOTSTRAP_PASSWORD, PACKSPHERE_DB_PASSWORD and other required environment variables through a protected secret manager. Inspect generated files before using --apply."
                    if not it
                    else "Dalla radice eseguire: python3 scripts/install_packsphere.py --mode docker --output-dir ./generated. Sostituire docker con podman, kubernetes oppure native. Per esecuzioni non interattive definire PACKSPHERE_BOOTSTRAP_PASSWORD, PACKSPHERE_DB_PASSWORD e le altre variabili richieste tramite un gestore di segreti. Verificare i file generati prima di usare --apply."
                ],
            ),
            (
                "Kubernetes ingress and TLS" if not it else "Ingress Kubernetes e TLS",
                [
                    "Set PACKSPHERE_INGRESS_TLS_SECRET to reference an existing namespaced TLS Secret, or omit it to leave spec.tls absent and use the ingress-controller default certificate when configured. NGINX and HAProxy ingress classes are supported; select workload nodeSelectors independently. Validate that HTTPS really terminates at the desired controller and that proxy headers are trusted only from designated proxies."
                    if not it
                    else "Impostare PACKSPHERE_INGRESS_TLS_SECRET per riferire un TLS Secret del namespace, oppure ometterlo per non generare spec.tls e utilizzare il certificato predefinito del controller, se configurato. Sono supportati ingress NGINX e HAProxy e nodeSelector indipendenti per workload. Verificare realmente HTTPS e considerare attendibili gli header proxy soltanto da proxy autorizzati."
                ],
            ),
            (
                "Post-deployment verification" if not it else "Verifiche dopo il deployment",
                [
                    "Verify GET /healthz and GET /api/info, log in as the bootstrap admin, create a restricted test tenant, upload and download a small artifact, test a backup, and inspect audit logs. Exercise rollback before deploying repositories externally. Validate DNS, persistent volumes, ingress, TLS and database restore separately."
                    if not it
                    else "Verificare GET /healthz e GET /api/info, autenticarsi come amministratore iniziale, creare un tenant di prova con permessi limitati, caricare e scaricare un piccolo artefatto, provare un backup e consultare l’audit. Provare il rollback prima di pubblicare repository esterni. Verificare separatamente DNS, volumi persistenti, ingress, TLS e ripristino database."
                ],
            ),
        ],
        "DEVELOPER": [
            (
                "Development environment" if not it else "Ambiente di sviluppo",
                [
                    'Install Python 3.11 or newer. Use pip install -e ".[dev]" and start tests with pytest. Run ruff check . and python scripts/check_release.py before packaging. Core APIs are defined in packsphere/app.py and the ASGI application is built through create_app(Settings(...)). Never hardcode build or revision labels.'
                    if not it
                    else 'Installare Python 3.11 o successivo. Usare pip install -e ".[dev]" ed eseguire pytest. Prima del packaging eseguire ruff check . e python scripts/check_release.py. Le API principali sono in packsphere/app.py e l’app ASGI usa create_app(Settings(...)). Non inserire versioni o revisioni fisse nella UI.'
                ],
            ),
            (
                "Extension and data integrity" if not it else "Estensioni e integrità dati",
                [
                    "Implement a new artifact adapter with validation, immutable staging, digest verification and atomic publish. Scope authorization and accounting by tenant. Use persistent admission reservations around upload; recover leaked reservations after crashes. Queue jobs require lease tokens, heartbeat, ownership checks and idempotent external effects. Never assume a PostgreSQL lease alone fences writes to S3."
                    if not it
                    else "Implementare nuovi adattatori con validazione, staging immutabile, verifica digest e pubblicazione atomica. Autorizzazioni e contabilizzazione sono sempre per tenant. Utilizzare prenotazioni persistenti in fase upload e recuperare quelle abbandonate. I job richiedono lease token, heartbeat, verifica della proprietà e operazioni esterne idempotenti. Un lease PostgreSQL non impedisce da solo scritture obsolete su S3."
                ],
            ),
            (
                "CI and release discipline" if not it else "CI e disciplina dei rilasci",
                [
                    "The authoritative version is VERSION with REVISION and BUILD_INFO. Update release metadata and regenerate every PDF manual together, then verify text, TOC, page counts and diagram rendering. Package sources with licensing metadata and run the existing CI tasks. Production certification requires real package managers, OCI clients and Kubernetes integration tests."
                    if not it
                    else "VERSION, REVISION e BUILD_INFO sono le fonti della release. Aggiornare i metadati e rigenerare tutti i manuali PDF insieme; controllare testi, indici, numero di pagine e schemi. Distribuire i sorgenti con metadati di licenza e verificare la CI. La certificazione richiede test reali con package manager, client OCI e Kubernetes."
                ],
            ),
        ],
        "SECURITY": [
            (
                "Threat model and trust boundaries" if not it else "Modello delle minacce e confini di fiducia",
                [
                    "Threats include compromised tenant credentials, tampered OCI blobs, malicious package metadata, exposed deployment secrets, upload denial of service and stale distributed workers. Enforce tenant authorization on every operation and validate digests before serving artifacts. Keep all external inputs untrusted."
                    if not it
                    else "Le minacce includono credenziali tenant compromesse, blob OCI alterati, metadati pacchetto malevoli, segreti di installazione esposti, denial of service da upload e worker distribuiti obsoleti. Verificare autorizzazioni tenant su ogni operazione e digest prima di servire artefatti. Trattare gli input esterni come non attendibili."
                ],
            ),
            (
                "Credential and incident response" if not it else "Credenziali e risposta agli incidenti",
                [
                    "Rotate leaked JWT secrets, passwords, CI credentials and WebDAV tokens. Disable affected access, collect an authorized audit export, preserve database and artifact snapshots, and document the affected tenant/time window. The audit system is best-effort and does not yet guarantee fail-closed privileged operations or immutable offsite storage."
                    if not it
                    else "Ruotare JWT secret, password, credenziali CI e token WebDAV compromessi. Disabilitare gli accessi coinvolti, acquisire un export audit autorizzato, conservare snapshot di database e artefatti e documentare tenant e intervallo interessati. L’audit è best-effort e non garantisce ancora fail-closed o conservazione offsite immutabile."
                ],
            ),
            (
                "Deployment safety checklist" if not it else "Checklist di sicurezza deployment",
                [
                    "Require HTTPS, protected PostgreSQL, least privilege, restricted administrator APIs, resource limits, persistent backup and restore validation. Verify audit purge settings, set retention according to policy, and monitor worker queues. Do not claim production-ready HA, cryptographic repository signing or vulnerability scanning without end-to-end tests."
                    if not it
                    else "Richiedere HTTPS, PostgreSQL protetto, privilegio minimo, API admin limitate, limiti di risorse e backup persistenti con ripristino verificato. Controllare purge audit, retention secondo policy e code worker. Non considerare certificati HA, firma dei repository o scansioni vulnerabilità senza test end-to-end."
                ],
            ),
        ],
        "PROJECT": [
            (
                "System boundaries" if not it else "Confini del sistema",
                [
                    "FastAPI serves the application and API. PostgreSQL stores accounts, tenants, policies, audit, reservations and durable job state. POSIX-compatible or S3 storage retains artifacts. Background workers process jobs, audit maintenance and backup activities. Kubernetes or Compose orchestrates independent processes; successful local tests do not certify multi-node HA."
                    if not it
                    else "FastAPI espone applicazione e API. PostgreSQL memorizza account, tenant, policy, audit, prenotazioni e stato dei job. Storage POSIX oppure S3 conserva gli artefatti. Worker in background eseguono job, manutenzione audit e backup. Kubernetes o Compose coordina i processi; i test locali non certificano l’HA multinodo."
                ],
            ),
            (
                "Artifact lifecycle" if not it else "Ciclo di vita dell’artefatto",
                [
                    "The intended lifecycle is authenticate, authorize tenant, reserve quota, stream temporary payload, verify digest, publish immutable content, commit metadata, and emit audit/accounting events. Recovery must reconcile partially completed steps. OCI and APT/RPM still contain backend-specific pathways and are not uniformly S3-native."
                    if not it
                    else "Il ciclo previsto è autenticazione, autorizzazione tenant, prenotazione quota, streaming temporaneo, verifica digest, pubblicazione immutabile, commit metadati ed emissione eventi audit/accounting. Il recovery deve riconciliare i passaggi parziali. OCI e APT/RPM conservano percorsi specifici non uniformemente S3-native."
                ],
            ),
            (
                "Roadmap and production gates" if not it else "Roadmap e condizioni per la produzione",
                [
                    "Critical outstanding areas: unified quotas across formats, S3-native OCI and package repositories, fencing of external writes, validated HA failover, full artifact backups and guided restore, repository signing, client interoperability, real billing settlement and complete license audit. Verify these separately before exposing public tenants."
                    if not it
                    else "Aree critiche aperte: quote unificate tra formati, OCI e package repository completamente S3-native, fencing delle scritture esterne, failover HA collaudato, backup integrali e restore guidato, firma repository, interoperabilità client, fatturazione reale e audit completo delle licenze. Collaudare tutto prima dell’apertura a tenant pubblici."
                ],
            ),
        ],
    }
    return common + kinddata[kind]


class Schema(Flowable):
    def __init__(self, kind, lang):
        super().__init__()
        self.kind = kind
        self.lang = lang
        self.width = 166 * mm
        self.height = 49 * mm

    def draw(self):
        canv = self.canv
        names = (
            ["Client", "API / RBAC", "PostgreSQL", "Storage / Jobs"]
            if self.lang == "EN"
            else ["Client", "API / RBAC", "PostgreSQL", "Storage / Job"]
        )
        for i, n in enumerate(names):
            x = i * 40 * mm + 2 * mm
            canv.setFillColor(colors.HexColor("#e8f0f8"))
            canv.setStrokeColor(BLUE)
            canv.roundRect(x, 13 * mm, 35 * mm, 24 * mm, 4 * mm, stroke=1, fill=1)
            canv.setFillColor(NAVY)
            canv.setFont(BOLD, 8)
            canv.drawCentredString(x + 17.5 * mm, 25 * mm, n)
            if i < 3:
                canv.setStrokeColor(BLUE)
                canv.line(x + 35 * mm, 25 * mm, x + 40 * mm, 25 * mm)
                canv.line(x + 38 * mm, 27 * mm, x + 40 * mm, 25 * mm)
                canv.line(x + 38 * mm, 23 * mm, x + 40 * mm, 25 * mm)
        canv.setFillColor(MUTED)
        canv.setFont(REG, 8)
        canv.drawString(2 * mm, 5 * mm, "Source-based architecture schematic / Schema architetturale, non screenshot")


styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="PBody", fontName=REG, fontSize=9.1, leading=14, spaceAfter=7, textColor=NAVY))
styles.add(
    ParagraphStyle(
        name="PHead",
        fontName=BOLD,
        fontSize=15,
        leading=20,
        textColor=NAVY,
        spaceBefore=16,
        spaceAfter=9,
        keepWithNext=1,
    )
)
styles.add(
    ParagraphStyle(
        name="PSub",
        fontName=BOLD,
        fontSize=10.5,
        leading=14,
        textColor=BLUE,
        spaceBefore=9,
        spaceAfter=5,
        keepWithNext=1,
    )
)
styles.add(ParagraphStyle(name="PSmall", fontName=REG, fontSize=7.5, leading=11, textColor=MUTED, spaceAfter=5))
styles.add(
    ParagraphStyle(name="PCode", fontName=REG, fontSize=7.6, leading=11, textColor=NAVY, spaceAfter=5, wordWrap="CJK")
)
styles.add(
    ParagraphStyle(name="PTOC", fontName=REG, fontSize=9.2, leading=14, leftIndent=8, firstLineIndent=-8, spaceAfter=5)
)


class ManualDoc(BaseDocTemplate):
    def __init__(self, filename, kind, lang):
        super().__init__(
            str(filename),
            pagesize=A4,
            rightMargin=22 * mm,
            leftMargin=22 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
            title=f"PackSphere {KINDS[kind][0 if lang == 'EN' else 1]} {RELEASE}",
            author=AUTHOR,
        )
        self.kind = kind
        self.lang = lang
        self.heading_counter = 0
        frame = Frame(
            22 * mm,
            20 * mm,
            PAGE_W - 44 * mm,
            PAGE_H - 40 * mm,
            id="normal",
            leftPadding=0,
            bottomPadding=0,
            rightPadding=0,
            topPadding=0,
        )
        self.addPageTemplates([PageTemplate(id="pages", frames=[frame], onPage=self.paint)])

    def beforeDocument(self):
        self.heading_counter = 0

    def paint(self, canvas, doc):
        canvas.saveState()
        if doc.page == 1:
            canvas.drawImage(str(COVER), 0, 0, width=PAGE_W, height=PAGE_H, mask="auto", preserveAspectRatio=False)
            # Artistic application masthead appears BEFORE the manual name.
            panel_h = 102 * mm
            canvas.setFillColor(colors.HexColor("#0c213c"))
            canvas.rect(0, PAGE_H - panel_h, PAGE_W, panel_h, fill=1, stroke=0)
            canvas.setFillColor(colors.HexColor("#4d9ccb"))
            canvas.rect(17 * mm, PAGE_H - 41 * mm, PAGE_W - 34 * mm, 0.65 * mm, fill=1, stroke=0)
            if LOGO.exists():
                from PIL import Image as PILImage

                with PILImage.open(LOGO) as logo_image:
                    iw, ih = logo_image.size
                # Maintain the actual PackSphere logo aspect ratio.
                lw = 29 * mm
                lh = min(29 * mm, lw * ih / iw)
                canvas.drawImage(
                    str(LOGO),
                    17 * mm,
                    PAGE_H - 38 * mm,
                    width=lw,
                    height=lh,
                    mask="auto",
                    preserveAspectRatio=True,
                    anchor="c",
                )
            canvas.setFillColor(colors.white)
            canvas.setFont(BOLD, 25)
            canvas.drawString(51 * mm, PAGE_H - 27 * mm, "PackSphere")
            canvas.setFillColor(colors.HexColor("#8fc9f1"))
            canvas.setFont(REG, 9)
            canvas.drawString(51 * mm, PAGE_H - 34 * mm, "ARTIFACT & REPOSITORY PLATFORM")
            title = KINDS[self.kind][0 if self.lang == "EN" else 1]
            canvas.setFillColor(colors.white)
            canvas.setFont(BOLD, 17)
            lines = [""]
            for bit in title.split(" "):
                candidate = (lines[-1] + " " + bit).strip()
                if pdfmetrics.stringWidth(candidate, BOLD, 17) > PAGE_W - 34 * mm:
                    lines.append(bit)
                else:
                    lines[-1] = candidate
            y = PAGE_H - 52 * mm
            for line in lines:
                canvas.drawString(17 * mm, y, line)
                y -= 7.5 * mm
            canvas.setFont(REG, 8)
            date_label = "Release date" if self.lang == "EN" else "Data di rilascio"
            license_label = "License" if self.lang == "EN" else "Licenza"
            for row in [
                f"Version {RELEASE}  |  Build {BUILD}",
                f"{AUTHOR}  |  {EMAIL}",
                f"{date_label}: {RELEASE_DATE} (UTC)",
                REPOSITORY,
                f"{license_label}: EUPL-1.2  |  {self.lang}",
            ]:
                canvas.drawString(17 * mm, y, row)
                y -= 5.5 * mm
            if y < PAGE_H - panel_h + 2 * mm:
                raise ValueError("Cover metadata must remain in the upper panel")
        else:
            canvas.setStrokeColor(colors.HexColor("#cad5e0"))
            canvas.line(22 * mm, 16 * mm, PAGE_W - 22 * mm, 16 * mm)
            canvas.setFont(REG, 7.5)
            canvas.setFillColor(MUTED)
            canvas.drawString(22 * mm, 11.5 * mm, f"PackSphere {RELEASE}  |  {self.lang}  |  {self.kind}")
            canvas.drawRightString(PAGE_W - 22 * mm, 11.5 * mm, str(doc.page))
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and getattr(flowable, "_is_heading", False):
            self.heading_counter += 1
            anchor = f"h{self.heading_counter}"
            self.canv.bookmarkPage(anchor)
            self.notify("TOCEntry", (0, flowable.getPlainText(), self.page, anchor))


def heading(txt):
    p = Paragraph(escape(txt), styles["PHead"])
    p._is_heading = True
    return p


def para(txt, style="PBody"):
    return Paragraph(escape(txt).replace("\n", "<br/>"), styles[style])


def chapter_sources(kind, lang):
    """Resolve language once and preserve the declared order of each domain."""
    if lang not in {"IT", "EN"}:
        raise ValueError("Unsupported manual language")
    names = ["OPERATIONS_R327", "OPERATIONS_R328", "OPERATIONS_R329", "OPERATIONS_R330", *SOURCES[kind]]
    for base in dict.fromkeys(re.sub(r"_(IT|EN)$", "", name) for name in names):
        shared = base in {"CONFIGURATION_RECOVERY", "ENCRYPTED_SECRETS_RECOVERY"}
        src = DOC / (f"{base}.md" if shared else f"{base}_{lang}.md")
        if not src.is_file() or not src.read_text(encoding="utf-8").strip():
            raise ValueError(f"{kind}-{lang}: missing or empty chapter {src.name}")
        yield base, src


def read_markdown(path, lang):
    content = path.read_text(encoding="utf-8")
    if path.stem == "CONFIGURATION_RECOVERY":
        content = "\n".join(line for line in content.splitlines() if line.startswith(f"**{lang}**"))
    elif path.stem == "ENCRYPTED_SECRETS_RECOVERY":
        title = "English" if lang == "EN" else "Italiano"
        content = content.partition("## " + title)[2].partition("\n## ")[0]
    if not content.strip():
        raise ValueError(f"No {lang} text for {path.name}")
    sections = []
    title = path.stem
    body = []
    for line in content.splitlines():
        if line.startswith("# "):
            if body:
                sections.append((title, body))
                body = []
            title = line[2:].strip()
        elif line.startswith("## "):
            if body:
                sections.append((title, body))
                body = []
            title = line[3:].strip()
        elif line.strip():
            body.append(line.strip())
    if body:
        sections.append((title, body))
    return sections


def table(data, widths=None):
    t = Table([[para(str(c), "PSmall") for c in row] for row in data], colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7eff7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.7, BLUE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fc")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def build(kind, lang):
    file = DOC / f"PackSphere-{kind}-{lang}.pdf"
    d = ManualDoc(file, kind, lang)
    story = [Spacer(1, PAGE_H - 40 * mm), PageBreak()]
    meta = "Document information" if lang == "EN" else "Informazioni sul documento"
    story.append(heading(meta))
    rows = [
        ["Field" if lang == "EN" else "Campo", "Value" if lang == "EN" else "Valore"],
        ["Version", RELEASE],
        ["Build", BUILD],
        ["Creator", AUTHOR],
        ["Email", EMAIL],
        ["Release date (UTC)", RELEASE_DATE],
        ["GitHub repository", REPOSITORY],
        ["License", "EUPL-1.2"],
        ["Document type", kind],
        ["Language", lang],
    ]
    story.append(table(rows, [48 * mm, 113 * mm]))
    story.append(Spacer(1, 7 * mm))
    story.append(
        para(
            "Document generated from the release source. Diagrams are schematics, not screenshots of a live instance. The deployed OpenAPI specification remains authoritative for executable request fields."
            if lang == "EN"
            else "Documento generato dai sorgenti della release. Gli schemi sono rappresentazioni tecniche, non screenshot di un’istanza attiva. La specifica OpenAPI dell’installazione è il riferimento per i campi eseguibili delle richieste."
        )
    )
    story.append(heading("Contents" if lang == "EN" else "Indice"))
    toc = TableOfContents()
    toc.levelStyles = [styles["PTOC"]]
    story.append(toc)
    story.append(PageBreak())
    story.append(heading("Architecture and working model" if lang == "EN" else "Architettura e modello operativo"))
    story.append(Schema(kind, lang))
    story.append(
        para(
            "Data and control flow: authenticated clients access FastAPI, which enforces tenant permissions, writes transactional metadata to PostgreSQL and coordinates artifact storage and durable workers."
            if lang == "EN"
            else "Flusso dati e controllo: i client autenticati accedono a FastAPI, che applica i permessi tenant, memorizza metadati transazionali su PostgreSQL e coordina storage e worker persistenti."
        )
    )
    for title, paragraphs in prose_sections(kind, lang):
        story.append(heading(title))
        for block in paragraphs:
            story.append(para(block))
    story.append(heading("Operational examples" if lang == "EN" else "Esempi operativi"))
    snippets = [
        ("Health check" if lang == "EN" else "Verifica di salute", "curl -fsS https://HOST/healthz"),
        ("API documentation" if lang == "EN" else "Documentazione API", "https://HOST/docs"),
        ("Release metadata" if lang == "EN" else "Metadati rilascio", "curl -fsS https://HOST/api/info"),
    ]
    for title, code in snippets:
        story.append(para(title, "PSub"))
        story.append(para(code, "PCode"))
    if kind in ("ADMIN", "SECURITY"):
        story.append(para("Audit administration / Amministrazione audit", "PSub"))
        for cmd in [
            "GET /api/admin/audit?page=1&page_size=10",
            "PATCH /api/admin/audit/settings",
            "POST /api/admin/audit/purge?dry_run=true",
            "POST /api/admin/audit/purge?dry_run=false",
        ]:
            story.append(para(cmd, "PCode"))
    story.append(
        heading("Verified API route reference" if lang == "EN" else "Riferimento alle rotte API rilevate dal codice")
    )
    story.append(
        para(
            "The following paths are extracted from Python route decorators in this release. Some require a platform administrator or specific tenant role. Consult /docs for parameter and schema details."
            if lang == "EN"
            else "Le rotte seguenti sono estratte dai decoratori Python di questa release. Alcune richiedono ruolo amministratore o permessi tenant. Consultare /docs per dettagli su parametri e schemi."
        )
    )
    keys = ENDPOINT_CATEGORIES[kind]
    api = [(method, path) for method, path, _ in endpoints() if any(path.startswith(k) for k in keys)]
    if kind == "DEVELOPER":
        api = [(m, p) for m, p, _ in endpoints()]
    for start in range(0, len(api), 16):
        rows = [["HTTP", "Route" if lang == "EN" else "Rotta"]] + [[m, p] for m, p in api[start : start + 16]]
        story.append(table(rows, [22 * mm, 139 * mm]))
        story.append(Spacer(1, 5 * mm))
    story.append(
        heading("Detailed source-derived reference" if lang == "EN" else "Approfondimenti dai documenti sorgente")
    )
    # Incorporate all existing domain-specific Markdown, excluding stale version-only introductory lines.
    for name, src in chapter_sources(kind, lang):
        story.append(para(name.replace("_", " ").title(), "PSub"))
        content = read_markdown(src, lang)
        if not content:
            raise ValueError(f"Chapter without body: {src.name}")
        for sub, lines in content:
            story.append(para(sub, "PSub"))
            for raw in lines:
                if re.search(r"Version(?:e)? 0\.1\.0-r[12]\b|PackSphere 0\.1\.0-r[12]\b", raw):
                    continue
                if raw.startswith("```"):
                    continue
                raw = re.sub(r"\*\*|`", "", raw)
                if raw.startswith(("- ", "* ")):
                    raw = "• " + raw[2:]
                story.append(para(raw, "PBody"))
    story.append(
        heading("Limitations and validation checklist" if lang == "EN" else "Limitazioni e checklist di verifica")
    )
    limits = (
        [
            "This is a development release, not a certified public multi-tenant production service.",
            "Verify restore, multi-node concurrency, OCI client compatibility, repository signatures, ingress TLS, token rotation and audit retention in your target environment.",
            "Do not use simulated diagrams as evidence of actual GUI or infrastructure state.",
        ]
        if lang == "EN"
        else [
            "Questa release è in sviluppo, non è certificata per la produzione multi-tenant pubblica.",
            "Verificare restore, concorrenza multinodo, compatibilità client OCI, firma repository, TLS Ingress, rotazione token e retention audit nell’ambiente di destinazione.",
            "Gli schemi illustrativi non sono prove dello stato dell’interfaccia o dell’infrastruttura reale.",
        ]
    )
    for item in limits:
        story.append(para("• " + item))
    d.multiBuild(story)
    return file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        from pypdf import PdfReader

        for kind in KINDS:
            for lang in ("EN", "IT"):
                file = DOC / f"PackSphere-{kind}-{lang}.pdf"
                r = PdfReader(str(file))
                if len(r.pages) < 5:
                    raise ValueError(f"{file}: manual requires at least five pages, got {len(r.pages)}")
                text = "\n".join(p.extract_text() or "" for p in r.pages)
                for token in (RELEASE, BUILD, AUTHOR, EMAIL, REPOSITORY):
                    if token not in text:
                        raise ValueError(f"{file}: required release metadata missing: {token}")
                normalized = "".join(text.split())
                for base, _ in chapter_sources(kind, lang):
                    if "".join(base.replace("_", " ").title().split()) not in normalized:
                        raise ValueError(f"{file}: missing chapter {base}")
        print("Manual verification succeeded: 12 documents; >=5 pages; required metadata present")
    else:
        for kind in KINDS:
            for lang in ("EN", "IT"):
                p = build(kind, lang)
                print(p, p.stat().st_size)


if __name__ == "__main__":
    main()
