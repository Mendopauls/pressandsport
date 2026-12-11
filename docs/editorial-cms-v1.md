# Press & Sport Editorial CMS — V1 staging

## Decisione architetturale
Il sito pubblico rimane statico: URL e SEO esistenti invariati. Questo primo incremento è un editor desktop locale con generatore deterministico, non un CMS cloud già collegato. Riutilizza il modello HTML e CSS esistente. Nessuna modifica a newsletter, Sender, Supabase, coda social o Viral Studio.

## Avvio Windows
Da un checkout del branch feature/editorial-cms-v1, con Python 3.10+ e Tkinter:
- python scripts/editorial_cms_gui.py
- python -m unittest discover -s tests -p test_editorial_cms.py -v

Salvare le bozze fuori dal repository pubblico (cartella PressSport-Editorial-Drafts nella home). Titolo, slug, descrizione, categoria, autore, data, tag, corpo, copertina locale opzionale, alt e credito. Supportati titoli ##, ###, grassetto, liste separate da righe vuote e fonti HTTPS. Le foto devono essere già presenti in assets e avere diritti verificati. Non vengono caricati file da Drive automaticamente.

## Flusso
1. Aprire/salvare la bozza JSON; verificare fonti, crediti e diritti.
2. Anteprima locale in browser.
3. Verifica dry run (nessuna scrittura).
4. Genera staging, conferma esplicita: crea la nuova pagina e aggiorna homepage, sitemap e catalogo nel checkout. Nessun commit, push, deploy o invio social.
5. Revisione diff e PR separata solo dopo approvazione del contenuto. Merge e verifica URL live distinti.

CLI alternativa: python scripts/editorial_cms.py percorso-bozza.json (dry run); aggiungere --stage --approve soltanto per staging locale.

## Non incluso in V1
Auth cloud, Supabase/RLS, editor WYSIWYG, upload immagini, modifica di articoli pubblicati, sincronizzazione Drive/Viral Studio, scheduler, pubblicazione live. Il catalogo iniziale recupera metadati dei tre articoli pubblici senza riscriverli. Il modulo non richiede nuovi abbonamenti. La bozza "L'AI scrive il tabellino" resta in Drive, non viene inserita nel repository pubblico prima della revisione. Prossimo incremento: collegare la console protetta esistente a un backend autorizzato per bozze e generazione PR, con approvazione per revisione e verifica deploy.
