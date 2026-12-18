# PackSphere — Sicurezza e limiti

Le password usano Argon2 con pwdlib. JWT HS256 con issuer e scadenza. La membership controlla le API; i file privati richiedono autenticazione. Mancano ancora revoca token, quote sicure in concorrenza, antivirus, rate limiting, firma GPG automatica, OIDC, transazioni di upload complete e billing download. Non usare ancora come servizio pubblico multiutente.

Versione 0.1.0-r1 · EUPL-1.2

## r105: pubblicazioni mirror in stato incerto

La verifica del lease fallita dopo lo swap non dimostra che lo swap non sia avvenuto. Non cancellare automaticamente lo snapshot né ripristinare CURRENT: verificare i registri persistenti e gli inventari. Il barrier non revoca scritture di processi isolati.


r142: Ogni pacchetto RPM è verificato singolarmente; basta una firma mancante per bloccare la pubblicazione.
