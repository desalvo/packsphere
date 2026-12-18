# Firma dei repository — IT

Configurare GnuPG con una chiave privata attendibile nel worker di pubblicazione. La chiave pubblica va distribuita ai client tramite un canale attendibile. Fornire il fingerprint completo (40 caratteri, o più se supportato) alla API di pubblicazione.

PackSphere firma APT `Release` producendo `Release.gpg` e `InRelease`, e firma RPM `repodata/repomd.xml` con una firma ASCII separata. Prima dell'attivazione controlla le firme con il keyring configurato e il fingerprint richiesto. È possibile pubblicare senza firme per sviluppo locale, ma la modalità pubblica richiede una policy operativa che le imponga. La firma dei singoli pacchetti RPM è distinta dalla firma dei metadati e non è ancora implementata.

Per APT configurare `Signed-By`; per RPM impostare `gpgcheck=1` e `repo_gpgcheck=1`. Proteggere le chiavi private, evitando di montarle sui pod pubblici.
