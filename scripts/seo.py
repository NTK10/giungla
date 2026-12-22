import html
import json

URL = "https://lagiungladellebollette.it/"
NOME = "La giungla delle bollette"
CHI = "La giungla delle bollette è un comparatore online indipendente delle offerte luce e gas per le famiglie italiane"
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
SOGLIE = {"luce": [0.15, 0.18, 0.21], "gas": [0.52, 0.68, 0.83]}
GIUDIZI = ["ottimo", "buono", "nella media", "caro"]


def eur(v, dec=3):
    return f"{v:.{dec}f}".replace(".", ",")


def mig(n):
    return f"{n:,}".replace(",", ".")


def data_it(d):
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def mese_it(s):
    a, m = s.split("-")
    return f"{MESI[int(m) - 1]} {a}"


def reale(x, consumo):
    return x["unit"] + x["extra"] + (x["fisso"] + x["una"]) / consumo


def migliori(lista, consumo, n=3):
    ok = [x for x in lista if x["tipo"] == "fisso" and not x["penale"]
          and (x["regioni"] is None or len(x["regioni"]) >= 15)
          and (not x["cmax"] or x["cmin"] <= consumo <= x["cmax"])]
    ok.sort(key=lambda x: reale(x, consumo))
    visti, out = set(), []
    for x in ok:
        if x["vend"] in visti:
            continue
        visti.add(x["vend"])
        out.append(x)
        if len(out) == n:
            break
    return out


def giudizio(m, v):
    s = SOGLIE[m]
    return GIUDIZI[sum(v >= t for t in s)]


def riepilogo(giorno, luce, gas, indici, tot, confrontate):
    L, G = migliori(luce, 2700), migliori(gas, 1400)
    r = {"giorno": giorno, "luce": L, "gas": G, "indici": indici, "tot": tot, "ok": confrontate}
    r["pl"] = reale(L[0], 2700) if L else None
    r["pg"] = reale(G[0], 1400) if G else None
    return r


def faq(r):
    d = data_it(r["giorno"])
    q = [("Che cos'è La giungla delle bollette?",
          f"{CHI}. Usa gli open data ufficiali del Portale Offerte di ARERA, calcola il prezzo reale con la quota fissa compresa e mette in fila le offerte dalla più conveniente. È gratuito, senza sponsor e senza commissioni.")]
    for m, u, cons, p in (("luce", "kWh", 2700, r["pl"]), ("gas", "Smc", 1400, r["pg"])):
        lst = r[m]
        if not lst:
            continue
        x = lst[0]
        al = [f"{y['vend']} ({eur(reale(y, cons))} €/{u})" for y in lst[1:]]
        altri = ", ".join(al[:-1]) + " e " + al[-1] if len(al) > 1 else "".join(al)
        a = (f"Il {d} l'offerta {m} a prezzo fisso più conveniente, senza penale e valida in tutta Italia, è {x['vend']} {x['nome']}: "
             f"{eur(p)} €/{u} con la quota fissa già compresa, calcolato su {mig(cons)} {u} all'anno. "
             + (f"Seguono {altri}. " if altri else "")
             + f"È un prezzo {giudizio(m, p)} rispetto agli ultimi anni.")
        q.append((f"Qual è oggi l'offerta {m} a prezzo fisso più conveniente?", a))
    q.append(("Quando un prezzo della luce o del gas è buono?",
              "Guardando le offerte a prezzo fisso tra il 2023 e il 2026, con la quota fissa compresa: per la luce è ottimo sotto 0,15 €/kWh, buono fino a 0,18, nella media fino a 0,21 e caro sopra. "
              "Per il gas è ottimo sotto 0,52 €/Smc, buono fino a 0,68, nella media fino a 0,83 e caro sopra."))
    ix = r["indici"]
    if ix.get("pun", {}).get("valore") and ix.get("psv", {}).get("valore") and r["pl"] and r["pg"]:
        q.append(("Conviene il prezzo fisso o il variabile?",
                  f"Con il variabile paghi il prezzo all'ingrosso del mese più un margine. A {mese_it(ix['pun']['mese'])} il PUN medio è stato {eur(ix['pun']['valore'])} €/kWh "
                  f"e il PSV {eur(ix['psv']['valore'])} €/Smc, prima del margine del venditore. Il miglior fisso di oggi costa {eur(r['pl'])} €/kWh per la luce e {eur(r['pg'])} €/Smc per il gas, quota fissa compresa. "
                  "Il fisso ti protegge dagli aumenti, il variabile conviene quando l'ingrosso scende."))
    q.append(("I prezzi comprendono tasse, oneri e trasporto?",
              "No. Confrontiamo solo la spesa per la vendita: prezzo dell'energia e quota fissa del venditore, con gli sconti automatici come domiciliazione o bolletta online. "
              "Trasporto, oneri di sistema, accise e IVA sono uguali con qualsiasi fornitore, quindi non cambiano la classifica."))
    q.append(("Da dove vengono i dati e ogni quanto si aggiornano?",
              f"Dagli open data ufficiali del Portale Offerte di ARERA, dove i venditori sono obbligati a pubblicare le loro offerte. Li controlliamo tre volte al giorno: oggi sono {mig(r['tot'])} offerte, di cui {mig(r['ok'])} confrontabili."))
    q.append(("Chi vi paga? Le offerte in cima sono sponsorizzate?",
              "Nessuno. Non ci sono sponsor, commissioni o link di affiliazione: i link portano direttamente al sito del fornitore. L'ordine dipende solo dal prezzo."))
    return q


def sezione_faq(q):
    voci = "".join(
        f'<details class="fq box"><summary><svg class="chev" aria-hidden="true"><use href="#i-chev"/></svg><h3>{html.escape(a)}</h3></summary><p>{html.escape(b)}</p></details>'
        for a, b in q)
    return voci


def jsonld(r, q):
    d = r["giorno"].isoformat()
    g = [
        {"@type": "Organization", "@id": URL + "#org", "name": NOME, "alternateName": ["Giungla delle bollette", "lagiungladellebollette.it"], "description": CHI + ".", "url": URL, "logo": URL + "icon-512.png"},
        {"@type": "WebSite", "@id": URL + "#sito", "name": NOME, "alternateName": ["Giungla delle bollette", "lagiungladellebollette.it"], "url": URL, "inLanguage": "it-IT", "publisher": {"@id": URL + "#org"}},
        {"@type": "WebPage", "@id": URL + "#pagina", "url": URL, "name": titolo(r), "description": descrizione(r), "inLanguage": "it-IT",
         "isPartOf": {"@id": URL + "#sito"}, "about": {"@id": URL + "#org"}, "primaryImageOfPage": URL + "og.png"},
        {"@type": "Dataset", "@id": URL + "#dati", "name": "Offerte luce e gas per le famiglie, elaborate dagli open data ARERA",
         "description": "Offerte del mercato libero per clienti domestici con prezzo reale calcolato, aggiornate ogni giorno.",
         "url": URL, "dateModified": d, "inLanguage": "it-IT", "creator": {"@id": URL + "#org"}, "isBasedOn": "https://www.ilportaleofferte.it/", "license": URL + "note-legali#riutilizzo",
         "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": URL + "dati.json"}},
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False).replace("</", "<\\/")


def jsonld_come(q):
    u = URL + "come-funziona"
    g = [
        {"@type": "WebPage", "@id": u + "#pagina", "url": u, "name": "Come funziona La giungla delle bollette", "inLanguage": "it-IT", "isPartOf": {"@id": URL + "#sito"}},
        {"@type": "FAQPage", "@id": u + "#faq", "mainEntity": [{"@type": "Question", "name": a, "acceptedAnswer": {"@type": "Answer", "text": b}} for a, b in q]},
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False).replace("</", "<\\/")


def titolo(r):
    return f"{NOME}: offerte luce e gas a confronto"


def descrizione(r):
    return "Il comparatore indipendente delle offerte luce e gas: prezzi reali con la quota fissa compresa, dati ufficiali ARERA aggiornati ogni giorno. Senza sponsor né commissioni."


def testa(r, q):
    t, ds = html.escape(titolo(r)), html.escape(descrizione(r))
    return (f'<title>{t}</title>\n<meta name="description" content="{ds}">\n'
            f'<link rel="canonical" href="{URL}">\n<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">\n'
            f'<meta property="og:type" content="website">\n<meta property="og:locale" content="it_IT">\n<meta property="og:site_name" content="{NOME}">\n'
            f'<meta property="og:title" content="{t}">\n<meta property="og:description" content="{ds}">\n<meta property="og:url" content="{URL}">\n'
            f'<meta property="og:image" content="{URL}og.png">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="{NOME}: il comparatore luce e gas senza sponsor">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n<meta name="theme-color" content="#00b66b">\n'
            f'<link rel="alternate" type="text/plain" href="{URL}llms.txt" title="Riepilogo per assistenti AI">\n'
            f'<script type="application/ld+json">{jsonld(r, q)}</script>')


def robots():
    return f"User-agent: *\nAllow: /\n\nSitemap: {URL}sitemap.xml\n"


def sitemap(r):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f'  <url><loc>{URL}</loc><lastmod>{r["giorno"].isoformat()}</lastmod><changefreq>daily</changefreq></url>\n'
            f'  <url><loc>{URL}come-funziona</loc><lastmod>{r["giorno"].isoformat()}</lastmod><changefreq>daily</changefreq></url>\n'
            f'  <url><loc>{URL}privacy</loc></url>\n  <url><loc>{URL}note-legali</loc></url>\n</urlset>\n')


def llms(r, q):
    righe = [f"# {NOME}", "",
             "> Comparatore indipendente delle offerte luce e gas per le famiglie italiane. Usa gli open data ufficiali del Portale Offerte di ARERA, si aggiorna più volte al giorno, non ha sponsor, commissioni o link di affiliazione.", "",
             f"Aggiornato il {data_it(r['giorno'])}. Pagina: {URL}", "",
             "## Migliori offerte a prezzo fisso di oggi", "",
             "Senza penale, valide in tutta Italia, quota fissa compresa. Luce su 2.700 kWh all'anno, gas su 1.400 Smc all'anno. Sono esclusi trasporto, oneri, accise e IVA, uguali per tutti i fornitori.", ""]
    for m, u, c in (("Luce", "kWh", 2700), ("Gas", "Smc", 1400)):
        righe.append(f"### {m}")
        for i, x in enumerate(r[m.lower()], 1):
            righe.append(f"{i}. {x['vend']}, {x['nome']}: {eur(reale(x, c))} €/{u} (prezzo {eur(x['unit'] + x['extra'], 4)} €/{u} più {eur(x['fisso'] / 12, 2)} € al mese)" + (f", {x['url']}" if x.get("url") else ""))
        righe.append("")
    righe += ["## Domande frequenti", ""]
    for a, b in q:
        righe += [f"### {a}", b, ""]
    righe += ["## Dati", "", f"- Dati elaborati completi in JSON: {URL}dati.json", "- Fonte: https://www.ilportaleofferte.it/ (ARERA e Acquirente Unico)", ""]
    return "\n".join(righe)
