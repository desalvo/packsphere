# Proxmox VE · PackSphere 0.1.0

## Italiano

Template di sistema LXC per Proxmox VE con supporto Debian 13 amd64 aggiornato. Richiede un archivio abilitato per template CT, uno storage per il disco e una rete privata. Il contenitore è non privilegiato, senza nesting, Docker o chiavi SSH preinstallate. Usa SQLite, uno storage locale, un worker per la coda e uno per gli eventi. Le credenziali e il certificato TLS autofirmato nascono al primo avvio. Il servizio parte gratuito.

Scaricare dalla [release](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) il template `packsphere-0.1.0-333-debian-13-amd64.tar.zst`, `SHA256SUMS` e `packsphere-pct-create.sh`. Verificare le impronte dalla pagina della release e scegliere un ID libero. Dal nodo Proxmox, come root nella directory dei file, adattare ID, storage disco, bridge e storage template. L’esempio crea e avvia il CT 333 con 2 core, 2 GiB di RAM, disco da 16 GiB e DHCP. Controllare prima lo script.

```bash
grep '  packsphere-pct-create.sh$' SHA256SUMS | sha256sum -c -
bash packsphere-pct-create.sh 333 local-lvm vmbr0 local
```

Per l’importazione manuale caricare il file tar.zst in *CT Templates* e usare *Create CT*, Debian amd64, CT non privilegiato, eth0 con DHCP o indirizzo statico. Per accedere alla console usare `pct enter 333`. Il login root via password è bloccato nel template. Configurare il nome DNS scelto nel CT.

```bash
pct exec 333 -- openssl x509 -in /etc/packsphere/tls.crt -noout -fingerprint -sha256
pct exec 333 -- grep '^PACKSPHERE_BOOTSTRAP_PASSWORD=' /etc/packsphere/packsphere.env
```

Eseguire l’ultimo comando solo in una sessione privata. Confrontare l’impronta prima di inserire la password su `https://<IP-CT>/` come `admin`. Cambiare la password dall’applicazione e rimuovere la variabile iniziale dal file. Prima dell’esposizione esterna impostare PACKSPHERE_PUBLIC_BASE_URL, sostituire tls.crt e tls.key con un certificato attendibile e riavviare nginx, packsphere e le due unità packsphere-task. Conservare /etc/packsphere e /var/lib/packsphere nel backup. Per nuove istanze usare il template originale. Clonare un CT già avviato duplica chiavi e dati.

## English

Use a current Proxmox VE node supporting Debian 13 amd64. Download the template, checksum manifest and creation script listed above. Review their release digests and run the first block as root from the download directory with a free CT ID, root disk storage, private bridge and template storage. The example creates an unprivileged 2-core CT with 2 GiB RAM, 16 GiB disk and DHCP. No nesting is necessary. For manual import upload the tar.zst to *CT Templates* and select it in *Create CT*. Configure eth0 and a hostname. The template includes SQLite, local storage and queue and event workers.

Use the second block privately on the host. Compare the SHA-256 certificate fingerprint before logging in at `https://<CT-IP>/` as `admin`. Change the password and remove the bootstrap variable from the environment file. Set PACKSPHERE_PUBLIC_BASE_URL and replace the self-signed certificate and key in /etc/packsphere before external access. Restart nginx, packsphere and both packsphere-task units. Use `pct enter 333` for local administration. Back up /etc/packsphere and /var/lib/packsphere. Create each instance from the clean archive to obtain unique credentials.

The release test boots the exported root filesystem in unprivileged LXC on an isolated Ubuntu runner. Proxmox storage selection, bridges, firewall and DHCP remain site-specific.
