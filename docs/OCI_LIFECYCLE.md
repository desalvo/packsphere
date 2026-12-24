# OCI lifecycle and replication · Ciclo di vita e replica OCI

[CI `049eb45`](https://github.com/desalvo/packsphere/actions/runs/51596932319) · OCI Distribution 1.1.1 passed all 73 applicable cases with six conditional skips. Docker 28.0.4, Podman 4.9.3 and Apptainer 1.6.1 completed an authenticated image round trip. ORAS, crane and Skopeo also passed. [Reports and scope · Rapporti e limiti](validation/r328/RESULTS.md)

## English

PackSphere supports a tested subset of Distribution v2 on shared POSIX storage. Set repository visibility to private before pushing confidential data. The default is public. Configure the external HTTPS origin in `public_base_url` so clients can authenticate against the advertised realm. On HTTPS, the version probe at `/v2/` challenges unauthenticated clients with HTTP 401 and the configured Bearer realm. A successful login returns 200 on the probe. Its unscoped token grants no repository access. Clients request scoped tokens for each repository. Anonymous pull tokens are valid for two minutes and apply only to public content. Making a repository private immediately blocks these tokens.

| Request | Access and effect |
| --- | --- |
| `GET /v2/_catalog?n=100&last=tenant%2Fproject` | Tenant service credential. Follow the next Link within the same tenant. |
| `GET /v2/{tenant}/{project}/referrers/{digest}?artifactType=...` | Repository read access. Returns an OCI index of manifests with this subject. |
| `GET /api/oci/{tenant}/{project}/lifecycle` | Authenticated repository inventory with tags, immutable manifests and blob totals. |
| `DELETE /v2/{tenant}/{project}/manifests/{tag-or-digest}` | Publisher. Remove the tag first. Untagged manifests remain retrievable by digest until explicitly removed. Index references protect a digest. Subject links are weak and may precede or outlive the referenced manifest. A protected deletion returns 405 on the registry endpoint. |
| `DELETE /v2/{tenant}/{project}/blobs/{digest}` | Publisher. Rejects referenced blobs and blobs within the 24-hour grace period. |
| `POST /api/oci/{tenant}/{project}/gc?grace_seconds=86400&limit=1000` | Publisher. Preview by default. Append `&dry_run=false` to apply, then repeat when truncated. |

Every immutable manifest protects its layers and configuration. Upload, duplicate publication and manifest removal restart the affected blob's retention period. Select a grace period between 60 seconds and 365 days that exceeds the longest upload-to-manifest delay. An open download keeps a pinned descriptor. Collection requires a valid graph and accepts at most 100,000 entries per category and 64 MiB of manifest data per repository. Use a single shared filesystem with working flock, atomic rename and fsync. Keep storage private to the application.

Removal stages files under `.deleting`. A database receipt, usage change and ownership release commit together. Historical ingress charges remain. A new upload after collection starts a new accounting lifetime. Interrupted deletion blocks mutation until an authorized GC apply restores uncommitted files or discards committed staging. Preview never applies recovery. Resolve pending publication intents using the verified metering reconciliation workflow first. Never edit journal directories by hand.

## Italiano

Il registro supporta un sottoinsieme verificato di Distribution v2 su storage POSIX condiviso. La lettura è pubblica per impostazione iniziale. Impostare la visibilità privata prima di caricare contenuti riservati. Configurare in `public_base_url` l'origine HTTPS esterna per la negoziazione delle credenziali. Su HTTPS, `/v2/` risponde ai client anonimi con HTTP 401 e indica il realm Bearer configurato. La verifica dopo il login restituisce 200. Il token iniziale non concede accesso ai repository. Per ciascun repository il client richiede un token specifico. I token anonimi per il download durano due minuti e valgono soltanto per contenuti pubblici. Rendere privato un repository ne blocca immediatamente l'utilizzo.

Il catalogo richiede un token di servizio del tenant. I referrer seguono la visibilità del repository e accettano il filtro `artifactType`. Per eliminare un manifest occorre il permesso di pubblicazione. Rimuovere prima i tag e gli indici che lo indicano. Un referrer può precedere o sopravvivere al manifest di destinazione. Il registro risponde con 405 quando una protezione impedisce la rimozione. Anche i manifest privi di tag proteggono configurazioni e layer finché non vengono eliminati esplicitamente tramite digest.

La GC mostra un'anteprima. Per applicarla aggiungere `&dry_run=false` e ripetere se il risultato indica `truncated`. L'attesa predefinita è di 24 ore e riparte a ogni caricamento, ripubblicazione o rimozione del manifest. Scegliere da 60 secondi a 365 giorni, superando il tempo massimo previsto fra caricamento e pubblicazione. Un download già aperto mantiene il file leggibile. La scansione richiede un grafo valido e ammette fino a 100.000 elementi per categoria e 64 MiB di manifest per repository.

Il filesystem condiviso deve garantire flock, rename atomico e fsync. La rimozione sposta i file in `.deleting`. La transazione registra l'esito, aggiorna l'occupazione e libera la quota mantenendo lo storico del traffico. Una nuova pubblicazione dopo la raccolta avvia un nuovo conteggio. Dopo un'interruzione, applicare la GC per ripristinare i file senza conferma o rimuovere i residui già confermati. L'anteprima non effettua il ripristino. Riconciliare prima le pubblicazioni pendenti. Evitare modifiche manuali agli archivi.

## Remote pull · Acquisizione remota

```bash
packsphere-oci-remote-pull https://registry.example org/tools stable /secure/new-layout \
  --bearer-realm https://auth.example/token --bearer-service registry.example \
  --basic-file /secure/source-basic --max-layer-bytes 1073741824
packsphere-oci-layout-import /secure/new-layout https://packages.example tenant project \
  --token-file /secure/destination-token --max-layer-bytes 1073741824
```

Choose a pre-issued source token or the pinned HTTPS realm and service. Optional Basic credentials (`username:password`, mode 0600) go only to that exact issuer. Only `repository:org/tools:pull` is requested here. On a new 401 the client allows one exchange and retry per resource. Redirects are blocked. Replica definitions accept `source_bearer_realm`, `source_bearer_service` and optional `source_basic_file` in place of `source_token_file`. Set `max_layer_bytes` for both stages. The default is 500 MiB per layer, the maximum 100 GiB, with a separate 20 GiB default download budget. Allow disk space for the layout plus one private snapshot of the largest layer. Destination quotas and request limits still apply.

Scegliere un token sorgente preemesso oppure configurare esplicitamente il realm HTTPS e il servizio. Il file Basic facoltativo (`utente:password`, permessi 0600) viene inviato solo al realm autorizzato per ottenere un token di sola lettura. Una nuova risposta 401 consente un solo rinnovo per richiesta. I redirect sono bloccati. Nella replica sostituire `source_token_file` con `source_bearer_realm`, `source_bearer_service` e, se necessario, `source_basic_file`. Il limite `max_layer_bytes` vale per entrambe le fasi. Il valore iniziale è 500 MiB per layer, il massimo 100 GiB e il limite totale iniziale per il download 20 GiB. Riservare spazio per il layout e per una copia temporanea del layer più grande. Restano validi i limiti e le quote della destinazione.

## Evidence · Verifiche

| Client | Verified scope · Perimetro verificato |
| --- | --- |
| ORAS 1.2.3 Linux amd64 | Local HTTPS, verified certificate and realm, private push, tag list, pull, byte comparison · HTTPS locale, certificato e realm verificati, pubblicazione privata, elenco tag, scaricamento e confronto dei byte |
| crane 0.20.3 Linux amd64 | Private HTTPS push from an empty OCI base with a scoped registry token, digest lookup, pull to OCI layout, digest and file verification · Pubblicazione tramite HTTPS privato da base OCI vuota con token di repository, lettura digest, download del layout e verifica di digest e file |
| Skopeo 1.18.0 Linux amd64 | Authenticated HTTPS copy to a private repository, private and public pulls preserving all digests, anonymous access denied after switching back to private · Pubblicazione HTTPS autenticata, download privato e pubblico con verifica dei digest, rifiuto del token anonimo dopo il ritorno alla visibilità privata |
| PackSphere Python | Loopback HTTPS Bearer challenge and 129 MiB streamed round trip · Negoziazione Bearer su HTTPS locale e trasferimento in streaming di 129 MiB in entrambe le direzioni |
| Docker, Podman, Apptainer | Private HTTPS round trip with SIF extraction. Versions in the CI artifact `oci-clients` · Trasferimento HTTPS privato e verifica del contenuto SIF. Versioni nel rapporto CI |
| [Distribution v1.1.1](https://github.com/opencontainers/distribution-spec/tree/a139cc423184af6078077b9b7ee336eddbd03f8f/conformance) | Pull, push, discovery and management. See `oci-conformance` for each case · Lettura, scrittura, ricerca e gestione. Esiti per singola prova |

The upstream runner skips certificate verification. Separate client tests use a temporary CA. The registry offers an upload session instead of automatically mounting blobs across repositories. Retention and protected references can prevent deletion. Check the reports for the commit being qualified. A passing run covers that profile and does not confer external certification.

La suite ufficiale disattiva la verifica dei certificati. I test separati dei client usano una CA temporanea. In caso di mount tra repository il registro offre una sessione di upload. I vincoli di conservazione e i riferimenti protetti possono impedire la cancellazione. Verificare i rapporti relativi al commit in esame. Le prove riguardano il profilo indicato e non costituiscono una certificazione esterna.

```bash
PACKSPHERE_TEST_ORAS=/absolute/path/to/oras PACKSPHERE_TEST_CRANE=/absolute/path/to/crane \
  PACKSPHERE_TEST_SKOPEO=/absolute/path/to/skopeo PACKSPHERE_TEST_LARGE_LAYER=1 \
  python -m pytest -q tests/test_oci_oras.py tests/test_oci_tls_transfer.py \
  tests/test_oci_bearer.py tests/test_oci_lifecycle.py
```
