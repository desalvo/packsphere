# Coordinated S3 configuration restore — r149

Il comando di staging supporta `--apply-bucket-configuration` per applicare esplicitamente la configurazione S3 attestata **dopo** la verifica degli oggetti ripristinati. Il comportamento predefinito resta la sola anteprima. Il bucket deve superare il preflight; un’applicazione parziale richiede riconciliazione dell’operatore. Non vengono attivati servizi né eliminate automaticamente le impostazioni.
