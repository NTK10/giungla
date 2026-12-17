# La giungla delle bollette

Comparatore indipendente delle offerte luce e gas, costruito sugli open data ufficiali del Portale Offerte ARERA. Ogni notte scarica i dati, ricalcola le offerte e pubblica il sito, senza server da gestire.

## Come funziona

```
GitHub Actions (ogni notte alle 6:17 ora italiana)
  1. scripts/build.py scarica dal Portale Offerte:
     offerte luce e gas (XML) + parametri regolati (CSV)
  2. filtra le offerte domestiche valide oggi e attivabili da tutti
  3. calcola prezzo medio, quota fissa, sconti automatici, penali
  4. controlli di sicurezza: se qualcosa non torna il sito NON viene aggiornato
  5. genera site/index.html e site/dati.json e li pubblica su GitHub Pages
```

Nessuna libreria esterna: serve solo Python 3.10 o più recente.

## Metterlo online (circa 20 minuti, una volta sola)

1. Crea un account su github.com e un repository nuovo, per esempio `giungla-bollette` (pubblico, così GitHub Pages è gratis).
2. Carica tutti i file di questa cartella nel repository, compresa la cartella nascosta `.github`.
3. Nel repository vai su **Settings → Pages** e in "Source" scegli **GitHub Actions**.
4. Vai su **Actions → Aggiorna offerte → Run workflow** per il primo aggiornamento. Dopo un paio di minuti il sito è online all'indirizzo che GitHub mostra in Settings → Pages.
5. Dominio: dal tuo registrar aggiungi questi record DNS per `lagiungladellebollette.it`:
   - 4 record **A** verso `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - un record **CNAME** `www` verso `TUONOMEUTENTE.github.io`
   Poi in Settings → Pages scrivi il dominio in "Custom domain" e spunta "Enforce HTTPS".

Da lì in poi si aggiorna da solo. Se una notte qualcosa va storto (ARERA non pubblica i file o ne cambia il formato) il sito resta con i dati del giorno prima e GitHub ti manda una mail di errore.

## Provarlo sul computer

```
python scripts/build.py                    scarica i dati di oggi
python scripts/build.py --locale CARTELLA  usa file già scaricati
```

Poi apri `site/index.html` nel browser.

## Grafico "Come cambiano i prezzi"

Ogni notte il miglior prezzo fisso di luce e gas (quota fissa compresa, famiglia media, senza penale) viene aggiunto a `data/storico.json`, che GitHub salva nel repository. Il grafico mostra settimana, mese e anno.

Per non partire da zero, la prima volta lancia a mano il workflow (Actions → Aggiorna offerte → Run workflow) scrivendo **52** in "settimane": scarica un file a settimana dell'ultimo anno dal Portale Offerte e ricostruisce lo storico. Ci mette una ventina di minuti. Se ARERA non conserva i file più vecchi, quelle settimane vengono saltate.

`python scripts/build.py --anteprima` riempie il grafico con dati di esempio, chiaramente segnalati, solo finché lo storico vero è vuoto: serve per vedere la grafica in locale.

## Indici PUN e PSV

`data/prezzi_storici.csv` è il file "Prezzi storici" del Portale Offerte (medie mensili di PUN e PSV dal 2020): disegna la liana scura del mercato all'ingrosso nel grafico. I mesi che il file non ha ancora si aggiungono a mano in `data/indici_mensili.json`, per esempio `"2026-12": {"pun": 0.25, "psv": 0.95}`. L'ultimo mese disponibile diventa anche il valore mostrato nella sezione "Fisso o variabile".


## Regole di calcolo e limiti noti

- Costo annuo = prezzo energia × consumo + quota fissa + costi una tantum, meno gli sconti automatici (domiciliazione, bolletta online). Per la luce si aggiunge il dispacciamento regolato preso dal file parametri ARERA.
- Fasce orarie pesate con il profilo ARERA: F1 33%, F2 31%, F3 36%.
- Offerte variabili stimate con l'ultimo PUN (con perdite di rete del 10%) o PSV mensile.
- Escluse: offerte riservate (soci, dipendenti, già clienti, abbinate ad altri servizi), solo locali, a scaglioni, con prezzi che cambiano dopo i primi mesi, con componenti regolate fatturate a parte (le seconde si potranno includere quando sarà chiara la codifica ARERA), con valori anomali.
- Escluse anche le offerte che valgono solo se compri un altro prodotto (assicurazione, caldaia, manutenzione): il log del build le elenca una per una, così si controlla che il filtro non sbagli.
- Bollini gialli sulle schede: "Solo in negozio", "Solo con agente", "Solo al telefono", "Non attivabile online", "Solo con addebito sul conto" quando l'offerta non accetta altri metodi di pagamento, e "Prezzo con addebito sul conto" o "Prezzo con bolletta via email" quando il prezzo mostrato comprende quegli sconti.
- I nomi dei venditori sono ricavati dal sito web dichiarato: si correggono nel dizionario `NOMI` in `scripts/build.py`.
- I dati sono quelli dichiarati dai venditori: il sito invita sempre a controllare la scheda sintetica prima di firmare.
