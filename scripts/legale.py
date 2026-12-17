import html
import json
from pathlib import Path

FONT = """@font-face{font-family:"Schibsted Grotesk";font-weight:400;font-display:swap;src:url(fonts/schibsted-grotesk-latin-400-normal.woff2) format("woff2")}
@font-face{font-family:"Schibsted Grotesk";font-weight:600;font-display:swap;src:url(fonts/schibsted-grotesk-latin-600-normal.woff2) format("woff2")}
@font-face{font-family:"Schibsted Grotesk";font-weight:800;font-display:swap;src:url(fonts/schibsted-grotesk-latin-800-normal.woff2) format("woff2")}
@font-face{font-family:"Chivo Mono";font-weight:600;font-display:swap;src:url(fonts/chivo-mono-latin-600-normal.woff2) format("woff2")}"""

PAGINA = """<!DOCTYPE html>
<html lang="it" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>try{{if(localStorage.getItem('giungla-tema')==='dark')document.documentElement.dataset.theme='dark'}}catch(e){{}}</script>
<title>{titolo} | La giungla delle bollette</title>
<meta name="description" content="{descr}">
<link rel="canonical" href="https://lagiungladellebollette.it/{url}">
<link rel="icon" href="favicon.ico" sizes="48x48">
<link rel="icon" href="logo.svg" type="image/svg+xml">
<link rel="icon" href="favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="site.webmanifest">
<meta name="theme-color" content="#00b66b">
<link rel="preload" href="fonts/schibsted-grotesk-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
{base}
<style>
.ph{{background:var(--gr);color:#0b0b0b}}
.ph h1{{font-size:clamp(36px,5.6vw,62px)}}
.ph p{{font-weight:600;margin:12px 0 0}}
.ph .cta{{margin-top:20px}}
.ph .palm{{right:-30px;top:-30px;width:300px;color:#00804b;transform:rotate(8deg) scaleX(-1)}}
@media(max-width:640px){{.ph .palm{{width:170px;right:-50px;top:-20px}}}}
.testo{{font-size:17px;line-height:1.65}}
.testo h2{{font-size:clamp(22px,2.6vw,28px);margin:40px 0 10px}}
.testo h2:first-child{{margin-top:0}}
.testo p,.testo ul{{margin:0 0 14px;max-width:68ch}}
.testo li{{margin:6px 0}}
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">{simboli}</svg>
{header}
<section class="ph band">
  <svg class="deco palm" viewBox="-40 -60 280 220" aria-hidden="true"><use href="#p-palm"/></svg>
  <div class="wrap"><h1>{titolo}</h1><p>Ultimo aggiornamento: {data}</p><a class="cta" href="./#classifica">← Torna alla classifica</a></div>
</section>
<main class="testo band"><div class="wrap">
{corpo}
</div></main>
{footer}
{stats}
<script>
const testa = document.querySelector('.top');
addEventListener('scroll', () => testa.classList.toggle('small', scrollY > 40), {{passive: true}});
</script>
</body>
</html>
"""


def parti(template, logo, email, agg, fonti):
    s = template.replace("__FONT__", FONT).replace("__LOGO__", logo).replace("__EMAIL__", html.escape(email))
    i = s.index("<style>")
    base = s[i:s.index("</style>", i) + 8]
    i = s.index("<style>\n.top{")
    header = s[i:s.index("</header>", i) + 9].replace('href="#su"', 'href="./"')
    for k in ("classifica", "mercato", "andamento", "come"):
        header = header.replace(f'href="#{k}"', f'href="./#{k}"')
    i = s.index("<style>\n.ft{")
    footer = s[i:s.index("</footer>", i) + 9]
    footer = footer.replace('<span id="agg"></span>', html.escape(agg)).replace('<span id="fonti"></span>', html.escape(fonti))
    return base, header, footer


def config(root):
    p = root / "scripts" / "legale.json"
    c = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    mancanti = [k for k in ("titolare", "email") if not c.get(k)]
    if mancanti:
        print("ATTENZIONE: completa " + ", ".join(mancanti) + " in scripts/legale.json")
    return {"titolare": c.get("titolare") or "[nome e cognome da inserire]", "email": c.get("email") or "[email da inserire]", "aggiornato": c.get("aggiornato", "15 dicembre 2026"), "cloudflare": (c.get("cloudflare_token") or "").strip()}


def statistiche(c):
    if not c["cloudflare"]:
        return ""
    return f"<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" data-cf-beacon='{json.dumps({'token': c['cloudflare']})}'></script>"


def privacy(c):
    t, e = html.escape(c["titolare"]), html.escape(c["email"])
    stat = ""
    if c["cloudflare"]:
        stat = ("<h2>Statistiche di visita</h2><p>Per sapere quante persone usano il sito usiamo Cloudflare Web Analytics, di Cloudflare, Inc. (Stati Uniti). "
                "Non usa cookie, non salva nulla sul tuo dispositivo e non ti segue su altri siti: conta solo visite, pagine viste, Paese e tipo di dispositivo in forma aggregata. "
                "Per farlo il tuo browser contatta i server di Cloudflare, che vedono l'indirizzo IP come qualsiasi server web. La base giuridica è il legittimo interesse a capire come viene usato il sito. "
                "Puoi leggere come Cloudflare tratta i dati nella sua <a href=\"https://www.cloudflare.com/it-it/privacypolicy/\" rel=\"noopener\">informativa privacy</a>.</p>")
    return f"""<p>Questo sito è fatto per non raccogliere dati su di te. Qui trovi cosa succede quando lo visiti, in parole semplici. È l'informativa prevista dall'articolo 13 del Regolamento UE 2016/679 (GDPR).</p>
<h2>Chi è il titolare</h2>
<p>{t}, contattabile all'indirizzo <a href="mailto:{e}">{e}</a>.</p>
<h2>Cosa non raccogliamo</h2>
<ul><li>Non ci sono account, moduli o iscrizioni.</li><li>Non usiamo cookie di profilazione, pubblicità o pixel di tracciamento.</li><li>Non usiamo strumenti di statistica che ti identificano.</li><li>I caratteri tipografici sono ospitati sul sito stesso, senza richieste a Google.</li></ul>{stat}
<h2>I dati tecnici della visita</h2>
<p>Il sito è ospitato da GitHub Pages, servizio di GitHub, Inc. (Stati Uniti). Come ogni server web, GitHub registra l'indirizzo IP e i dati tecnici delle richieste per motivi di sicurezza e funzionamento del servizio. Noi non abbiamo accesso a questi registri. Il trasferimento verso gli Stati Uniti avviene secondo le garanzie descritte nella <a href="https://docs.github.com/it/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener">informativa privacy di GitHub</a>. La base giuridica è il legittimo interesse a rendere il sito disponibile e sicuro.</p>
<h2 id="cookie">Cookie e memoria del browser</h2>
<p>Il sito non installa cookie. Per comodità salva nel tuo browser (con la funzione <i>localStorage</i>) le scelte che fai nella classifica: luce o gas, consumi, regione, filtri, voci della bolletta da aggiungere al prezzo, tema chiaro o scuro e, se li inserisci, i prezzi della tua bolletta. Questi dati restano solo sul tuo dispositivo e non vengono mai inviati a noi o ad altri.</p>
<p>Si tratta di uno strumento tecnico usato solo per un servizio che hai chiesto tu, quindi secondo le Linee guida del Garante privacy su cookie e altri strumenti di tracciamento (10 giugno 2021) non serve il consenso né un banner. Puoi cancellare queste preferenze quando vuoi dalle impostazioni del browser, alla voce dati dei siti.</p>
<h2>Link ai fornitori</h2>
<p>I pulsanti "Vai all'offerta" portano all'indirizzo che il fornitore ha dichiarato per quell'offerta. Di solito è il suo sito, a volte un altro sito, per esempio un comparatore: in quel caso lo segnaliamo nei dettagli dell'offerta. Da lì valgono le informative privacy e i cookie di quei siti, che non controlliamo. Nei link non aggiungiamo codici di tracciamento o di affiliazione.</p>
<h2>I tuoi diritti</h2>
<p>Puoi chiedere in ogni momento accesso, rettifica, cancellazione, limitazione od opposizione al trattamento (articoli 15 a 22 del GDPR) scrivendo a <a href="mailto:{e}">{e}</a>. Se ritieni che i tuoi dati siano trattati in modo non corretto puoi presentare reclamo al <a href="https://www.garanteprivacy.it" rel="noopener">Garante per la protezione dei dati personali</a>.</p>
<h2>Modifiche</h2>
<p>Se in futuro aggiungeremo statistiche, una newsletter o spazi sponsor, questa pagina verrà aggiornata prima di attivarli.</p>"""


def note(c):
    e = html.escape(c["email"])
    return f"""<h2>Cos'è questo sito</h2>
<p>La giungla delle bollette è un comparatore gratuito e indipendente delle offerte di luce e gas del mercato libero per i clienti domestici. Ha solo uno scopo informativo: non vendiamo energia, non siamo intermediari e nessun contratto passa da qui. Non è una consulenza.</p>
<h2>Da dove vengono i dati</h2>
<p>Le offerte vengono dagli open data del <a href="https://www.ilportaleofferte.it/" rel="noopener">Portale Offerte</a>, gestito da Acquirente Unico per conto di ARERA, dove i venditori sono obbligati a pubblicarle. I prezzi all'ingrosso (PUN e PSV) vengono dalle pubblicazioni di ARERA e GME. Li scarichiamo ed elaboriamo automaticamente tre volte al giorno.</p>
<p>I dati li dichiarano i venditori e possono contenere errori, ritardi o condizioni non riportate. Il calcolo del prezzo reale è nostro e comprende prezzo dell'energia, quota fissa e sconti automatici del venditore. Trasporto, oneri, accise, IVA e canone RAI sono uguali con tutti i fornitori: puoi aggiungerli dai filtri, e in quel caso sono una stima con i valori ARERA per un cliente tipo (casa di residenza, contatore da 3 kW).</p>
<p>Lasciamo fuori le offerte che non si possono confrontare in modo onesto, per esempio quelle riservate a soci o già clienti, quelle valide solo se compri anche un altro prodotto (come un'assicurazione o una caldaia) e quelle con prezzi che cambiano dopo pochi mesi. Alcune condizioni dichiarate dai venditori, come l'attivazione solo in negozio o il pagamento solo con addebito sul conto, le segnaliamo con un bollino sull'offerta. L'elenco completo è nella pagina <a href="come-funziona">Come funziona</a>.</p>
<p>Prima di firmare controlla sempre prezzo, durata, penali e condizioni nella scheda sintetica del fornitore.</p>
<h2>Indipendenza</h2>
<p>L'ordine della classifica dipende solo dal prezzo calcolato. Nessun fornitore paga per comparire o per stare più in alto e i link non contengono codici di affiliazione. Se un giorno ci saranno spazi sponsor, saranno sempre indicati come tali, separati dalla classifica e senza effetto sull'ordine delle offerte.</p>
<h2>Responsabilità</h2>
<p>Facciamo il possibile perché i dati siano corretti e aggiornati, ma non possiamo garantirlo. Non rispondiamo di decisioni prese solo sulla base di questo sito, né dei contenuti dei siti esterni a cui rimandiamo. Nomi e marchi dei fornitori appartengono ai rispettivi titolari e sono citati solo per identificare le offerte.</p>
<h2 id="riutilizzo">Riutilizzo</h2>
<p>I dati elaborati sono scaricabili in <a href="dati.json">formato JSON</a> e puoi riutilizzarli liberamente, anche per scopi commerciali, a una sola condizione: citare come fonte ARERA, Portale Offerte, e questo sito.</p>
<h2>Contatti</h2>
<p>Per segnalare un errore in un'offerta o per qualsiasi domanda scrivi a <a href="mailto:{e}">{e}</a>.</p>"""


def genera(root, site, logo, template, simboli, agg, fonti):
    c = config(root)
    fd = site / "fonts"
    fd.mkdir(parents=True, exist_ok=True)
    for f in (root / "scripts" / "fonts").glob("*.woff2"):
        (fd / f.name).write_bytes(f.read_bytes())
    base, header, footer = parti(template, logo, c["email"], agg, fonti)
    for url, titolo, descr, corpo in (
        ("privacy", "Privacy e cookie", "Come La giungla delle bollette tratta i dati: niente account, niente cookie, niente tracciamento.", privacy(c)),
        ("note-legali", "Note legali", "Fonte dei dati, metodo di calcolo, indipendenza e responsabilità di La giungla delle bollette.", note(c)),
    ):
        pagina = PAGINA.format(titolo=titolo, descr=descr, url=url, base=base, simboli=simboli, header=header, footer=footer, data=c["aggiornato"], corpo=corpo, stats=statistiche(c))
        (site / f"{url}.html").write_text(pagina, encoding="utf-8")
    return c
