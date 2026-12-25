## PackSphere 0.1.0 · First stable release

Host APT, RPM and OCI repositories, mirror upstream content and manage tenant files. The release includes the previously qualified r333 packages, a Debian 13 template for unprivileged Proxmox containers and container images for Linux amd64 and arm64.

| Platform | Download |
| --- | --- |
| Proxmox VE with Debian 13 support | `packsphere-0.1.0-333-debian-13-amd64.tar.zst`, `packsphere-pct-create.sh` and [instructions](https://github.com/desalvo/packsphere/blob/v0.1.0/packaging/proxmox/README.md) |
| Ubuntu 24.04 and Debian 13 amd64 | Select the DEB named for the distribution. The Python ABIs differ. |
| Rocky Linux 9 and 10 x86_64 | One RPM for both systems, with Python 3.12 |
| Docker, Podman, Kubernetes | `ghcr.io/desalvo/packsphere:0.1.0` or load the matching `.docker.tar.zst` locally. Deployment files are in the deploy archive. |
| Python 3.11+ | Wheel and source distribution |

Check SHA256SUMS before installing. Keep third-party notices. The validation archive records the five original package checksums, audit, version and upgrade tests. The rebuild report identifies the new CI run. The separate LXC report covers two fresh instances and one restart on an isolated Linux runner. Check networking and storage locally before production. HA tests used virtual machines. Paid mode is disabled by default. Stripe tests use simulated responses. FatturaPA exports local XML only.

## Italiano

Prima versione stabile con gestione di file, repository APT, RPM e OCI, mirror e storage locale o S3. I pacchetti r333 conservano le impronte già verificate. Scegliere il DEB specifico per la distribuzione. L’RPM è comune a Rocky Linux 9 e 10. Per Proxmox usare il template LXC amd64 e la [guida italiana](https://github.com/desalvo/packsphere/blob/v0.1.0/packaging/proxmox/README.md). Le immagini per amd64 e arm64 sono disponibili anche come archivi per il caricamento locale.

Controllare SHA256SUMS prima di installare. Sono inclusi i 12 manuali bilingui e i rapporti di verifica. Il test LXC usa un runner isolato. I test HA e fencing usano VM. Il servizio parte gratuito, Stripe è simulato in prova e FatturaPA genera XML senza invio. Per i mirror preferire HTTPS o FTPS.

[Manuals / Manuali](https://github.com/desalvo/packsphere/blob/v0.1.0/docs/MANUALS.md) · [Validation / Verifiche](https://github.com/desalvo/packsphere/blob/v0.1.0/docs/validation/r333/RESULTS.md)
