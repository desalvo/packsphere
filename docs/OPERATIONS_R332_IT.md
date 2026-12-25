# PackSphere r332 · Verifica del prodotto

## Prima di installare

Aprire il rapporto di qualificazione del commit scelto. Controllare che il commit, il numero di esecuzione e i digest dei pacchetti coincidano. Il profilo di prodotto v2 mantiene tutti i 65 obiettivi e i 194 punti. Il punteggio completo richiede il superamento delle prove di quel commit. Il modello storico v1 resta consultabile.

## Modalità gratuita e predisposizione commerciale

Lasciare disattivati i piani a pagamento in Utenti e limiti. Per usare il servizio gratuito e per la qualifica non servono chiavi Stripe. Il laboratorio usa dati generati al momento e simula il servizio remoto. Verifica blocco iniziale, privilegi amministrativi, persistenza dopo il riavvio, ripetizione di richieste, notifiche firmate, riconciliazione e disattivazione. La qualifica non abilita addebiti. Le istruzioni r331 sul collegamento a Stripe descrivono una configurazione facoltativa.

In Contabilità selezionare una bozza revisionata e preparare il file XML. Verificare anagrafiche, ammontare, numero e data prima di consegnarlo al proprio sistema fiscale. La CI verifica gli esempi FPA12 e FPR12 contro lo schema XSD 1.2.3. Il flusso termina con il download. Restano esterni firma, emissione e invio allo SdI.

## Alta disponibilità su più nodi

Controllare entrambi i rapporti della stessa esecuzione. Il test crash interrompe il guest primario. Il test fence isola la replica in entrambe le direzioni e blocca una promozione prematura. Il supervisore deve fermare il vecchio writer e verificare il rilascio del disco. Ogni coppia deve recuperare entrambi i lavori e rifiutare i vecchi permessi. La promozione in laboratorio è manuale e la scadenza del lease è accelerata. Prima di un impiego reale verificare l’esclusione delle scritture sullo storage del sito.
