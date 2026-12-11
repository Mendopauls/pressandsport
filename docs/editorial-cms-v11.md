# Editorial CMS V1.1 — cloud draft staging

Modifica additiva. La tabella pubblica per Data API contiene soltanto bozze private protette da RLS, proprietario e controllo allowlist verificata. Nessun accesso anonimo, nessun delete, nessuna modifica diretta a owner/revision, nessun endpoint di pubblicazione. Il helper di autorizzazione è in uno schema non esposto. Il client riusa la configurazione e la sessione della console Press & Sport, senza chiavi privilegiate.

Pannello: admin/editorial-cms-v11.html (solo branch di sviluppo fino al rilascio). Login, elenco, editor, salvataggio, controllo concorrenza per revisione, anteprima testuale ed esportazione JSON per il generatore V1. Non è ancora l'anteprima HTML definitiva. L'importazione immagini e l'approvazione per revisione, la generazione PR autenticata e la pubblicazione programmata sono fasi distinte ancora da completare.

La migrazione è conservata in sql/editorial_cms_v11.sql; se applicata tramite Management API, non riapplicarla manualmente. Verificare RLS, grant, accesso admin, negazione utenti non amministratori e anon. Nessuna bozza reale nel repository pubblico, nessun intervento su P&S Newsletter o Viral Studio.
