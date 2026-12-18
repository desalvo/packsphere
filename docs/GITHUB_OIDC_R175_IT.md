# Autorizzazione GitHub Actions OIDC — r175

PackSphere scambia token OIDC verificati emessi da GitHub con credenziali brevi e limitate al tenant. Il token viene validato con issuer GitHub Actions, audience configurata, algoritmo RS256 e JWKS; quindi viene applicata una allowlist esatta con ID numerico del repository, ref Git, tenant e scope. Restrizioni opzionali consentono di vincolare ID del proprietario, `job_workflow_ref` ed `events`.

Sono ammessi gli eventi `push`, `workflow_dispatch`, `release` e `schedule`; `pull_request`, `pull_request_target`, `merge_group` ed eventi sconosciuti vengono rifiutati. I ref devono essere letterali, di tipo `refs/heads/...` o `refs/tags/...`, senza wildcard, traversal o caratteri di controllo. Gli scope devono essere identificatori letterali minuscoli.

Esempio: `[{"tenant":"example","repository_id":"123","repository_owner_id":"456","ref":"refs/heads/main","events":["push"],"scopes":["upload"]}]`.

Configurare in modo protetto la variabile già disponibile `PACKSPHERE_GITHUB_OIDC_RULES`. Nei workflow GitHub limitare i permessi a `id-token: write` e a quelli strettamente indispensabili; ove possibile fissare i workflow riutilizzabili tramite commit immutabili. Prima della produzione eseguire un test reale di exchange da GitHub Actions. Questa funzionalità non costituisce certificazione della rete o della disponibilità JWKS.
