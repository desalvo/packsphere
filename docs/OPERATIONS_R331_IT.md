# PackSphere 0.1.0 r331 · Guida operativa

## Configurazione gratuita

Le nuove installazioni e gli aggiornamenti dalla r330 partono con i piani a pagamento disattivati. Non servono chiavi Stripe. Il connettore non cambia le quote, i permessi o il piano dei tenant esistenti. Il simulatore locale resta indipendente. L’opzione scelta da un amministratore persiste nel database.

## Prova di un abbonamento

Usare un account Stripe di prova e due prezzi ricorrenti distinti per Starter e Team. Configurare tramite il gestore dei segreti PACKSPHERE_STRIPE_STARTER_PRICE, PACKSPHERE_STRIPE_TEAM_PRICE, PACKSPHERE_STRIPE_TEST_KEY e PACKSPHERE_STRIPE_WEBHOOK_SECRET. Impostare PACKSPHERE_PUBLIC_BASE_URL sull’origine HTTPS della console. Avviare una prima istanza API per inizializzare le due tabelle opzionali prima di aggiungere repliche. Il connettore rifiuta le chiavi live.

Registrare POST /api/stripe/webhook nell’account di prova per checkout.session.completed, checkout.session.expired, customer.subscription.created, customer.subscription.updated e customer.subscription.deleted. Conservare il corpo originale e l’intestazione Stripe-Signature. Sincronizzare gli orologi. Il corpo può raggiungere 512 KiB. Eventi scaduti, senza firma o live vengono rifiutati.

In Utenti e limiti attivare i piani di prova. In Contabilità scegliere il tenant e il piano. Aprire il pagamento di prova su Stripe, controllare importo e periodicità e usare soltanto dati sintetici. I dati della carta restano presso il fornitore. Usare Verifica abbonamento anche dopo un ritorno interrotto o un evento mancante. La riconciliazione legge stato e prezzo da Stripe senza modificare il registro delle simulazioni.

La disattivazione da /api/admin/settings/payments blocca nuove richieste, verifiche e notifiche. Non annulla le sessioni già aperte o gli abbonamenti del fornitore. Chiuderli nell’ambiente di prova Stripe prima di disattivare. Se un avvio rimane incerto per 23 ore, controllarlo sul fornitore prima di riprovare. Includere le due tabelle stripe_test nel backup SQL.

## Esportazione FatturaPA

In Contabilità aprire una bozza revisionata. Come amministratore espandere FatturaPA XML e indicare fornitore, cliente, codice destinatario, numero, data, progressivo ed esigibilità IVA. Verificare i dati prima del download. Occorrono valuta EUR, imponibile positivo e IVA coerente. L’XML TD01 contiene una riga di servizio per il periodo e riprende il totale revisionato senza modificare la bozza.

Il profilo copre soggetti con partita IVA italiana, regime RF01, FPR12 e FPA12. Non gestisce esenzioni, controparti estere, ritenute, bollo e ulteriori riferimenti di gara. Per tali casi usare un sistema fiscale dedicato. La numerazione e la verifica fiscale restano a carico dell’operatore. Nessuna firma, emissione automatica, conservazione o trasmissione allo SdI. La CI verifica due esempi rispetto allo schema ordinario 1.2.3. Il controllo XSD non garantisce l’accettazione fiscale.

## Repository e OCI su S3

POSIX resta il valore predefinito. Per adottare S3 installare l’opzione s3 e configurare PACKSPHERE_STORAGE_BACKEND=s3 con bucket privato, endpoint, cifratura e credenziali. Tutti i nodi devono usare lo stesso database, bucket e modalità. Migrare separatamente gli eventuali file generici. Fermare gli scrittori e salvare database, bucket e directory originale prima del passaggio.

1. Con le directory oci e repositories sotto PACKSPHERE_STORAGE_ROOT eseguire una volta packsphere-registry initialize. Il comando importa i contenuti, verifica gli oggetti e crea il catalogo SQL. Rifiuta una seconda inizializzazione.
2. Impostare PACKSPHERE_REGISTRY_BACKEND=s3 su API e worker. Usare una directory privata e persistente per nodo. Su un nodo sostitutivo scegliere una directory vuota ed eseguire packsphere-registry restore. Verificare URL correnti e immutabili, tag, visibilità e digest prima di ammettere il traffico.
3. Salvare la tabella registry_catalog insieme agli oggetti registry/v1. Ripristinare allo stesso punto mantenendo il nome del bucket. Il backup dei soli file generici non basta. Non eliminare gli oggetti referenziati. Anche quelli superati restano disponibili per il recupero e occupano spazio.
4. Se si riceve 503 fermare gli scrittori e usare packsphere-registry status. Una generazione pendente impedisce l’accesso. Sulla directory originale eseguire packsphere-registry recover per ripetere una transazione registrata integra. Se la directory è persa o è cambiata prima della registrazione ripristinare il backup coordinato. Non azzerare manualmente lo stato pendente.

Il database serializza le pubblicazioni e S3 conserva i dati. Per i programmi OCI, APT e RPM occorre una copia di lavoro locale, comprese le sessioni di upload. Riservare spazio per due copie durante il ripristino. La prima implementazione calcola i digest della copia e serializza le richieste per nodo. Evitare scritture esterne e strumenti POSIX indipendenti. Prima di tornare alla r330 fermare i produttori e ripristinare una copia POSIX verificata insieme al database e alla configurazione corrispondenti.
