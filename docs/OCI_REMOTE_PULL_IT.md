# Acquisizione verificata da registry OCI remoto (r84)

`packsphere-oci-remote-pull https://registry.example namespace/image stable /secure/new-oci-layout --token-file /secure/registry-token` scarica un grafo OCI in una directory **nuova**. Sono consentiti solo registri HTTPS; i redirect vengono bloccati e il token deve trovarsi in un file protetto (0600). I digest di manifest e layer vengono verificati e un limite massimo ai byte protegge dai download eccessivi. In caso di errore, lo staging viene eliminato. Nessuna directory esistente viene sovrascritta.

Per importare nel registry PackSphere, utilizzare `packsphere-oci-layout-import /secure/new-oci-layout https://packsphere.example tenant project --tag stable --token-file /secure/publish-token`: il percorso applicativo mantiene quote e autorizzazioni. **Non è ancora una replica automatica schedulata registry-to-registry**. Mancano negoziazione delle challenge, pull paralleli e ripresa dopo crash; occorre un bearer token preemesso.
