## Corrente r325 — baseline v1

**[████░░░░░░] 44.2% stimato**, 85.82/194 punti.
B11: 0.55 → 0.80 dopo verifica del worker e del campionamento corrente; +1.00
punto ponderato. Pesi e perimetro invariati. Sensibilità convenzionale ±0.10 sulle
quote parziali: 36.1–52.3%, non un intervallo statistico.
42 test mirati, nessuna validazione di precisione temporale esatta o produzione.
I valori successivi in questo documento sono storici.

## Aggiornamento r306 — baseline v1 invariata nel metodo

Stima aggiornata: **40.7% (78.95/194 punti)**. Incremento riconosciuto soltanto alle frazioni di B12 e B31 per evidenza locale; B12 e B31 restano parziali e richiedono rispettivamente riconciliazione crash-gap e browser E2E. Valore storico r305: 39,8%.

# PackSphere — baseline riproducibile di completamento globale (v1, r305)

**Stima globale per il perimetro documentato: 39.8%** (sensibilità alle valutazioni parziali: **32.1–47.4%**). Questa è una **stima di pianificazione pesata**, NON una percentuale oggettivamente misurata né un attestato di readiness produttiva.

## Barra di avanzamento globale

`[████████░░░░░░░░░░░░] 39.8% — STIMA prodotto totale documentato`

**Denominatore:** 194 punti convenzionali, **numeratore:** 77.15 punti; 24 Cxx + 41 Bxx, tutte le categorie incluse (core, infrastructure, extension, commercial, release). La revisione del software resta **r305**: questa distribuzione aggiorna solo i documenti di valutazione.

## Metodo

- Ogni Cxx verificata localmente riceve peso 2 e quota 0,85, conservando 0,15 per verifica end-to-end/operativa; l'evidenza e i limiti sono riportati nel JSON.
- Ogni Bxx ha peso da 1 a 5 in base a complessità/ampiezza stimata e un punteggio di completamento 0–1 prudente, deciso sulla base dello stato documentato e non del semplice testo "parziale".
- Formula: `100 * Σ(peso × quota_completata) / Σ(peso)`.
- La fascia 32.1–47.4% è un'analisi di sensibilità convenzionale di ±0,10 sulle quote parziali; **non** un intervallo di confidenza statistico.
- Le Cxx rappresentano capacità presenti; le Bxx rappresentano lavoro aggiuntivo o criteri residui. Il loro intreccio rende questa una **proxy gestionale** anziché una misura fisica del prodotto.
- La definizione del prodotto non è un capitolato congelato. Nuove funzionalità o decisioni (soprattutto estensioni e commercio) cambieranno il denominatore; mantenere la versione `global_scope_weighted_v1` per tracciare i confronti.
- I pesi sono giudizi di pianificazione, non ore o story point calibrati su effort reale. Non usare questa stima per affermare che DR, HA, sicurezza, packaging o release sono pronti.

## Tracciabilità e aggiornamento

Il file macchina `docs/PRODUCT_COMPLETION_BASELINE_V1.json` conserva i 65 obiettivi individuali, peso, quota, motivazione, evidenze e limiti; chi riprende lo sviluppo deve aggiornare questi campi quando ottiene nuove prove, mantenere lo storico e ricalcolare con la formula. Nuovi requisiti vanno aggiunti esplicitamente al perimetro, senza retrodatare percentuali. **Non dichiarare aumenti in assenza di evidenza.**

### Baseline test

Ultima suite integrale: **r301, 1.471 test passati, coverage 77,66%**; ultima evidenza Ruff **1.700 segnalazioni r301**. Test mirati delle r302–r305 non sostituiscono la full suite. Mancano prove su ambienti reali di DR/HA, PostgreSQL, S3 e installazione completa.

## Aggiornamento r307

Stima 42,0% = 81,45/194 punti (rispetto a 40,7% r306); B11 da 0 a 0,55 (+2,2 punti) e B13 da 0,4 a 0,5 (+0,3 punti). Il campionamento hourly è approssimativo, test locale, nessuna integrazione reale time-weighted, DR/HA o S3 certificata.
