# PackSphere — manuali PDF completi / Complete PDF manuals

**Versione / Version: 0.1.0-r326 • EUPL-1.2**

Questi sono i **12 manuali PDF integrali**, già presenti nel repository GitHub sotto `docs/PackSphere-*.pdf`, non i file `.part` tecnici. Ciascun collegamento apre un singolo PDF completo e scaricabile (circa 3,6 MB). I PDF includono copertina, indice, diagrammi e riferimenti tecnici ricavati dai sorgenti.

These links point to the **12 complete, downloadable PDFs**, not reconstruction fragments.

| Documento / Document | Italiano | English |
|---|---|---|
| Manuale utente / User manual | [PDF italiano](PackSphere-USER-IT.pdf) | [English PDF](PackSphere-USER-EN.pdf) |
| Manuale amministratore / Administrator manual | [PDF italiano](PackSphere-ADMIN-IT.pdf) | [English PDF](PackSphere-ADMIN-EN.pdf) |
| Guida all’installazione e al deployment / Deployment guide | [PDF italiano](PackSphere-DEPLOYMENT-IT.pdf) | [English PDF](PackSphere-DEPLOYMENT-EN.pdf) |
| Manuale sviluppatore e API / Developer and API manual | [PDF italiano](PackSphere-DEVELOPER-IT.pdf) | [English PDF](PackSphere-DEVELOPER-EN.pdf) |
| Manuale sicurezza e operazioni / Security and operations manual | [PDF italiano](PackSphere-SECURITY-IT.pdf) | [English PDF](PackSphere-SECURITY-EN.pdf) |
| Guida all’architettura e al progetto / Architecture and project guide | [PDF italiano](PackSphere-PROJECT-IT.pdf) | [English PDF](PackSphere-PROJECT-EN.pdf) |

**Download:** aprire il link, quindi utilizzare il pulsante *Download raw file* di GitHub; in alternativa usare il link [Raw](https://raw.githubusercontent.com/desalvo/packsphere/main/docs/PackSphere-USER-IT.pdf) per il manuale utente italiano.

**Internal source parts:** `docs/.pdf-parts/` contains recovery chunks only. Users should **not** download or concatenate these by hand: use the links above. The full standalone PDFs at `docs/` are authoritative.

**Document validation:** `python scripts/build_manuals.py --check` checks all 12 actual PDF files, with at least 5 readable pages each and matching version/build/author/project metadata. The quality CI executes this check and rejects missing, stale or invalid PDFs.

**Release scope:** Development documentation, not production or HA/DR certification. Some operational procedures require staging tests before deployment. See [handoff](../HANDOFF.md) and [development status](DEVELOPMENT_STATUS.md).
