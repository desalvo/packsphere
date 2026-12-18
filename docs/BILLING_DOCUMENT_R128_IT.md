# Documento amministrativo del billing (r128)

PackSphere esporta un prospetto JSON deterministico, non fiscale, soltanto per bozze del tenant revisionate e non annullate, tramite `GET /api/tenants/{slug}/billing/drafts/{draft_id}/document.json`. Si applicano le autorizzazioni tenant esistenti. La risposta contiene un checksum del payload canonico, il digest immutabile della bozza e la testa della catena di revisione; un secondo header SHA-256 protegge i byte scaricati. Le bozze o gli storici alterati sono rifiutati.

Il prospetto **non è una fattura fiscale**, non contiene istruzioni di pagamento e non attiva incassi. Una bozza annullata non è più esportabile. Questa funzionalità non implementa provider di pagamento, numerazione fiscale o riconciliazione degli incassi.
