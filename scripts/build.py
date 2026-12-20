import argparse
import csv
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seo
import legale

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SITE = ROOT / "site"
TEMPLATE = ROOT / "scripts" / "template.html"
INDICI = ROOT / "data" / "indici.json"
NS = "{http://www.acquirenteunico.it/schemas/SII_AU/OffertaRetail/01}"
BASE = "https://www.ilportaleofferte.it/portaleOfferte/resources/opendata/csv"

PESI_FASCE = {"01": 0.33, "02": 0.31, "03": 0.36, "91": 0.67}
CANALI = {"01": "Online", "02": "Qualsiasi canale", "03": "Negozio", "04": "Telefono", "05": "Agenti", "99": "Altro"}

ESCLUSIONI = re.compile(
    r"\bsoci\b|socio|dipendent|convenzion|associat|iscritt|tesserat|"
    r"gi[aà] client|client[ie] gi[aà]|rinegozi|cambio prodotto|cambio offerta|"
    r"fibra|internet|dual\b|abbinat|congiunt|"
    r"auto elettric|veicol|wallbox|pompa di calore|fotovolt|accumul|"
    r"condomin|over ?75|vulnerab|bonus sociale|segnalat|amico|member|club|"
    r"possessor|titolar[ei] di carta|carta fedelt",
    re.I,
)
VINCOLI = re.compile(
    r"(?:acquist|sottoscri|aderisc|abbonat|attiva(?:no|re) anche)\w*[^.;]{0,90}"
    r"(?:assicur|polizz|caldai|climatizzator|manutenzion|prodott\w* (?:aggiuntiv|abbinat)|servizi\w* (?:aggiuntiv|abbinat|a pagamento))",
    re.I,
)
SCONTO_OK = re.compile(r"sdd|sepa|rid\b|domicili|addebito|bollett|fattur|e-?mail|online|digital|elettronic|web", re.I)
SCONTO_NO = re.compile(r"attivazion|benvenut|welcome|una tantum|primo anno|1° anno|soci|fibra|dual|segnal|amic|club|rientr|fedelt|regolarit|internet|mobile|caldaia|assicur|luce e gas|gas e luce|abbinat", re.I)

NOMI = {
    "dolomitienergia": "Dolomiti Energia", "octopusenergy": "Octopus Energy", "eniplenitude": "Plenitude",
    "enel": "Enel Energia", "a2a": "A2A Energia", "a2aenergia": "A2A Energia", "edison": "Edison",
    "engie": "Engie", "sorgenia": "Sorgenia", "iren": "Iren", "irenlucegas": "Iren", "hera": "Hera Comm",
    "heracomm": "Hera Comm", "acea": "Acea Energia", "aceaenergia": "Acea Energia", "pulsee": "Pulsee",
    "illumia": "Illumia", "lene": "Lene", "magisenergia": "Magis Energia", "nenenergia": "NeN",
    "wekiwi": "Wekiwi", "eon-energia": "E.ON", "eon": "E.ON", "estra": "Estra", "agsm": "Agsm Aim",
    "agsmaim": "Agsm Aim", "vivienergia": "Vivi Energia", "accendilucegas": "Accendi Luce e Gas",
    "alperia": "Alperia", "duferco": "Duferco Energia", "dufercoenergia": "Duferco Energia",
    "argos": "Argos", "fastweb": "Fastweb Energia", "tim": "TIM Energia", "iliad": "Iliad Energia",
    "segnoverde": "Segno Verde", "nwg": "NWG Energia", "e-distribuzione": "Enel",
}


def t(el, path, default=None):
    v = el.findtext(path)
    return v.strip() if v and v.strip() else default


def num(s, default=0.0):
    try:
        return float(str(s).replace(",", "."))
    except (TypeError, ValueError):
        return default


def data_ora(s):
    return dt.datetime.strptime(s, "%d/%m/%Y_%H:%M:%S")


def venditore(o):
    url = t(o, "DettaglioOfferta/Contatti/URL_SITO_VENDITORE") or t(o, "DettaglioOfferta/Contatti/URL_OFFERTA") or ""
    host = re.sub(r"^https?://", "", url.lower()).split("/")[0].replace("www.", "")
    parti = host.split(".")
    chiave = parti[-2] if len(parti) >= 2 else parti[0]
    if chiave in NOMI:
        return NOMI[chiave]
    for k, v in NOMI.items():
        if k in host:
            return v
    return chiave.replace("-", " ").title() if chiave else "Venditore " + t(o, "IdentificativiOfferta/PIVA_UTENTE", "")


def ora_italiana():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Europe/Rome")).replace(tzinfo=None)
    except Exception:
        utc = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)

        def ultima_domenica(mese):
            g = dt.datetime(utc.year, mese, 31, 1)
            return g - dt.timedelta(days=(g.weekday() + 1) % 7)

        estate = ultima_domenica(3) <= utc < ultima_domenica(10)
        return utc + dt.timedelta(hours=2 if estate else 1)


def scarica(url, dest, tentativi=3):
    req = urllib.request.Request(url, headers={"User-Agent": "lagiungladellebollette.it (open data ARERA)"})
    for i in range(tentativi):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                dest.write_bytes(r.read())
            return True
        except Exception as e:
            print(f"  tentativo {i + 1} fallito per {url}: {e}")
            time.sleep(5 * (i + 1))
    return False


def scarica_open_data(oggi):
    RAW.mkdir(parents=True, exist_ok=True)
    for indietro in range(0, 4):
        g = oggi - dt.timedelta(days=indietro)
        ym, ymd = g.strftime("%Y_%m"), g.strftime("%Y%m%d")
        file = {
            "E": (f"{BASE}/offerteML/{ym}/PO_Offerte_E_MLIBERO_{ymd}.xml", RAW / "offerte_E.xml"),
            "G": (f"{BASE}/offerteML/{ym}/PO_Offerte_G_MLIBERO_{ymd}.xml", RAW / "offerte_G.xml"),
            "PE": (f"{BASE}/parametriML/{ym}/PO_Parametri_Mercato_Libero_E_{ymd}.csv", RAW / "parametri_E.csv"),
            "PG": (f"{BASE}/parametriML/{ym}/PO_Parametri_Mercato_Libero_G_{ymd}.csv", RAW / "parametri_G.csv"),
        }
        print(f"Scarico gli open data del {g:%d/%m/%Y}")
        if all(scarica(u, p) for u, p in file.values()):
            return g, {k: p for k, (u, p) in file.items()}
    raise SystemExit("Open data non disponibili negli ultimi 4 giorni")


def file_locali(cartella):
    c = Path(cartella)
    trova = lambda pat: next(iter(sorted(c.glob(pat))), None)
    file = {"E": trova("*Offerte_E_MLIBERO*.xml"), "G": trova("*Offerte_G_MLIBERO*.xml"),
            "PE": trova("*Parametri_Mercato_Libero_E*.csv"), "PG": trova("*Parametri_Mercato_Libero_G*.csv")}
    if not all(file.values()):
        raise SystemExit(f"Mancano file in {cartella}: {file}")
    m = re.search(r"(\d{8})", file["E"].name)
    giorno = dt.datetime.strptime(m.group(1), "%Y%m%d").date() if m else dt.date.today()
    return giorno, file


def parametri(path):
    with open(path, encoding="utf-8") as f:
        return {r["nome_parametro"]: num(r["valore"]) for r in csv.DictReader(f)}


def carica(path):
    root = ET.parse(path).getroot()
    for x in root.iter():
        x.tag = x.tag.replace(NS, "")
    return root.findall("offerta")


def motivo_esclusione(o, adesso, mercato):
    d = "DettaglioOfferta/"
    if t(o, d + "TIPO_CLIENTE") != "01":
        return "non domestica"
    if t(o, d + "DOMESTICO_RESIDENTE", "03") not in ("01", "03"):
        return "solo non residenti"
    if t(o, d + "OFFERTA_SINGOLA", "SI") != "SI":
        return "solo abbinata"
    if t(o, d + "TIPO_OFFERTA") not in ("01", "02"):
        return "tipo prezzo non gestito"
    ini, fin = t(o, "ValiditaOfferta/DATA_INIZIO"), t(o, "ValiditaOfferta/DATA_FINE")
    if not ini or not fin or not (data_ora(ini) <= adesso <= data_ora(fin)):
        return "non valida oggi"
    att = {x.text for x in o.findall(d + "TIPOLOGIA_ATT_CONTR")}
    if not att & {"01", "99"}:
        return "non per cambio fornitore"
    testi = [t(o, d + "NOME_OFFERTA", ""), t(o, d + "DESCRIZIONE", "")]
    testi += [t(c, "DESCRIZIONE", "") for c in o.findall("CondizioniContrattuali") if t(c, "LIMITANTE") == "01"]
    if ESCLUSIONI.search(" ".join(testi)):
        return "riservata o condizionata"
    if VINCOLI.search(" ".join(testi)):
        return "abbinata a un prodotto da comprare"
    if o.find("ComponentiRegolate/CODICE") is not None:
        return "componenti regolate aggiuntive"
    zo = o.find("ZoneOfferta")
    if zo is not None and not zo.findall("REGIONE") and (zo.findall("PROVINCIA") or zo.findall("COMUNE")):
        return "solo locale"
    if mercato == "luce" and t(o, "TipoPrezzo/TIPOLOGIA_FASCE", "01") not in ("01", "03", "91"):
        return "fasce non gestite"
    if t(o, d + "TIPO_OFFERTA") == "02":
        idx = [t(r, "IDX_PREZZO_ENERGIA") for r in o.findall("RiferimentiPrezzoEnergia")]
        coef = [num(t(r, "COEFFICIENTE"), 1) for r in o.findall("RiferimentiPrezzoEnergia")]
        atteso = "12" if mercato == "luce" else "14"
        if idx != [atteso] or any(abs(c - 1) > 1e-9 for c in coef):
            return "indice non gestito"
    return None


def prezzi(o, mercato):
    tf = t(o, "TipoPrezzo/TIPOLOGIA_FASCE", "01") if mercato == "luce" else "01"
    per_fascia, comune, fisso, una_tantum = {}, 0.0, 0.0, 0.0
    unita_var = "03" if mercato == "luce" else "04"
    for c in o.findall("ComponenteImpresa"):
        macro = t(c, "MACROAREA")
        for ip in c.findall("IntervalloPrezzi"):
            if ip.find("PeriodoValidita") is not None or ip.find("CONSUMO_DA") is not None or ip.find("CONSUMO_A") is not None:
                return None
            u, p, f = t(ip, "UNITA_MISURA"), num(t(ip, "PREZZO")), t(ip, "FASCIA_COMPONENTE")
            if macro == "05":
                if u in ("01", "05"):
                    una_tantum += p
                    continue
                return None
            if u == unita_var and macro in ("02", "04", "06"):
                if f and tf != "01":
                    per_fascia[f] = per_fascia.get(f, 0.0) + p
                else:
                    comune += p
            elif u == "01" and macro in ("01", "06"):
                fisso += p
            elif p == 0:
                continue
            else:
                return None
    if tf == "03":
        if set(per_fascia) != {"01", "02", "03"}:
            return None
        unit = comune + sum(per_fascia[k] * PESI_FASCE[k] for k in per_fascia)
    elif tf == "91":
        if set(per_fascia) != {"01", "91"}:
            return None
        unit = comune + per_fascia["01"] * PESI_FASCE["01"] + per_fascia["91"] * PESI_FASCE["91"]
    else:
        unit = comune
    return unit, fisso, una_tantum


def sconti(o, unit, fisso):
    applicati = []
    for s in o.findall("Sconto"):
        if t(s, "VALIDITA") != "01" or s.find("PeriodoValidita") is not None:
            continue
        cond = t(s, "Condizione/CONDIZIONE_APPLICAZIONE")
        testo = " ".join(filter(None, [t(s, "NOME"), t(s, "DESCRIZIONE"), t(s, "Condizione/DESCRIZIONE_CONDIZIONE")]))
        if SCONTO_NO.search(testo):
            continue
        if cond not in ("00", "01", "03") and not (cond == "99" and SCONTO_OK.search(testo)):
            continue
        ok = False
        for p in s.findall("PrezziSconto"):
            if num(t(p, "VALIDO_DA"), 0) > 0 or num(t(p, "VALIDO_FINO"), 0) not in (0, 999999, 999999999):
                continue
            tip, u, v = t(p, "TIPOLOGIA"), t(p, "UNITA_MISURA"), num(t(p, "PREZZO"))
            if tip == "03" and u == "06" and 0 < v < 50:
                unit *= 1 - v / 100
                ok = True
            elif tip in ("01", "03") and u in ("03", "04") and 0 < v < 0.2:
                unit -= v
                ok = True
            elif tip == "01" and u == "01" and 0 < v < 300:
                fisso -= v
                ok = True
        if ok:
            applicati.append(t(s, "NOME", "Sconto"))
    return unit, max(fisso, 0.0), applicati


def mesi_blocco(o):
    d = int(num(t(o, "DettaglioOfferta/DURATA"), -1))
    if 0 < d < 99:
        return d
    testo = " ".join([t(o, "DettaglioOfferta/NOME_OFFERTA", ""), t(o, "DettaglioOfferta/DESCRIZIONE", "")]).lower()
    parole = {"dieci anni": 120, "cinque anni": 60, "quattro anni": 48, "tre anni": 36, "due anni": 24, "un anno": 12}
    for k, v in parole.items():
        if k in testo:
            return v
    m = re.search(r"(\d{2,3})\s*(mesi|m\b)", testo) or re.search(r"(?:fiss[oa]|fix|time)\s*(?:luce|gas)?\s*(\d{2,3})\b", testo)
    if m and 6 <= int(m.group(1)) <= 120:
        return int(m.group(1))
    return None


def dominio(u):
    h = re.sub(r"^https?://", "", (u or "").strip().lower()).split("/")[0].replace("www.", "")
    return h, ".".join(h.split(".")[-2:])


def avvisi(mod, sconti_applicati, pagamenti=()):
    out = []
    canali = {CANALI.get(m, "Altro") for m in mod}
    if not {"Online", "Qualsiasi canale"} & canali:
        if canali == {"Negozio"}:
            out.append("Solo in negozio")
        elif canali == {"Agenti"}:
            out.append("Solo con agente")
        elif canali == {"Telefono"}:
            out.append("Solo al telefono")
        else:
            out.append("Non attivabile online")
    testo = " ".join(sconti_applicati)
    if pagamenti and set(pagamenti) <= {"01", "02"}:
        out.append("Solo con addebito sul conto")
    elif re.search(r"sdd|sepa|rid\b|domicili|addebito", testo, re.I):
        out.append("Prezzo con addebito sul conto")
    if re.search(r"bollett|fattur|e-?mail|digital|elettronic|web", testo, re.I):
        out.append("Prezzo con bolletta via email")
    return out


def elabora(path, mercato, adesso):
    offerte, esclusi, pag_cnt = [], {}, {}
    for o in carica(path):
        motivo = motivo_esclusione(o, adesso, mercato)
        if motivo:
            esclusi[motivo] = esclusi.get(motivo, 0) + 1
            if motivo == "abbinata a un prodotto da comprare":
                print(f"  {mercato}, esclusa perché abbinata: {venditore(o)} | {t(o, 'DettaglioOfferta/NOME_OFFERTA', '')}")
            continue
        p = prezzi(o, mercato)
        if p is None:
            esclusi["struttura prezzi complessa"] = esclusi.get("struttura prezzi complessa", 0) + 1
            continue
        unit, fisso, una = p
        unit, fisso, sc = sconti(o, unit, fisso)
        fisso_tipo = t(o, "DettaglioOfferta/TIPO_OFFERTA") == "01"
        disp = sum(num(t(x, "VALORE_DISP")) for x in o.findall("Dispacciamento") if t(x, "TIPO_DISPACCIAMENTO") == "99")
        lim = (0.06, 0.45) if mercato == "luce" and fisso_tipo else (0.25, 2.0) if fisso_tipo else (-0.02, 0.15) if mercato == "luce" else (-0.05, 0.5)
        rif = 2700 if mercato == "luce" else 1400
        if not fisso_tipo and unit * rif + fisso < 20:
            esclusi["dati incompleti"] = esclusi.get("dati incompleti", 0) + 1
            continue
        if not (lim[0] <= unit <= lim[1]) or not (0 <= fisso <= 400) or una > 200 or disp > 0.05:
            esclusi["valori fuori scala"] = esclusi.get("valori fuori scala", 0) + 1
            continue
        zo = o.find("ZoneOfferta")
        regioni = sorted({r.text for r in zo.findall("REGIONE")}) if zo is not None and zo.findall("REGIONE") else None
        if regioni and len(regioni) >= 20:
            regioni = None
        mod = [m.text for m in o.findall("DettaglioOfferta/ModalitaAttivazione/MODALITA")]
        pag = sorted({x.text.strip() for x in o.iter("MODALITA_PAGAMENTO") if x.text and x.text.strip()})
        pag_cnt[",".join(pag) or "nessuno"] = pag_cnt.get(",".join(pag) or "nessuno", 0) + 1
        car = o.find("CaratteristicheOfferta")
        cmin = num(t(car, "CONSUMO_MIN"), 0) if car is not None else 0
        cmax = num(t(car, "CONSUMO_MAX"), 0) if car is not None else 0
        url = t(o, "DettaglioOfferta/Contatti/URL_OFFERTA") or t(o, "DettaglioOfferta/Contatti/URL_SITO_VENDITORE") or ""
        if url and not url.startswith("http"):
            url = "https://" + url if "." in url else ""
        h_off, b_off = dominio(url)
        h_ven, b_ven = dominio(t(o, "DettaglioOfferta/Contatti/URL_SITO_VENDITORE"))
        via = h_off if url and b_ven and "." in h_off and b_off != b_ven else None
        offerte.append({
            "cod": t(o, "IdentificativiOfferta/COD_OFFERTA"),
            "piva": t(o, "IdentificativiOfferta/PIVA_UTENTE"),
            "vend": venditore(o),
            "nome": t(o, "DettaglioOfferta/NOME_OFFERTA", ""),
            "tipo": "fisso" if fisso_tipo else "variabile",
            "unit": round(unit, 6),
            "extra": round(disp, 6),
            "fisso": round(fisso, 2),
            "una": round(una, 2),
            "penale": any(t(c, "TIPOLOGIA_CONDIZIONE") == "05" for c in o.findall("CondizioniContrattuali")),
            "mesi": mesi_blocco(o) if fisso_tipo else None,
            "canali": sorted({CANALI.get(m, "Altro") for m in mod}),
            "canale_note": t(o, "DettaglioOfferta/ModalitaAttivazione/DESCRIZIONE"),
            "web": bool({"01", "02"} & set(mod)),
            "url": url,
            "via": via,
            "sito": h_ven if via else None,
            "scade": data_ora(t(o, "ValiditaOfferta/DATA_FINE")).strftime("%Y-%m-%d"),
            "regioni": regioni,
            "cmin": cmin,
            "cmax": cmax,
            "sconti": sc,
            "avvisi": avvisi(mod, sc, pag),
        })
    print(f"  {mercato}, metodi di pagamento dichiarati: {dict(sorted(pag_cnt.items()))}")
    visti, uniche = {}, []
    for x in sorted(offerte, key=lambda x: (len(x["nome"]), x["nome"])):
        k = (x["piva"], x["tipo"], round(x["unit"], 4), x["fisso"], x["penale"], x["extra"], tuple(x["regioni"] or []))
        if k in visti:
            continue
        visti[k] = True
        uniche.append(x)
    return uniche, esclusi


STORICO = ROOT / "data" / "storico.json"
PREZZI_STORICI = ROOT / "data" / "prezzi_storici.csv"
MENSILI_EXTRA = ROOT / "data" / "indici_mensili.json"


def indici_mensili():
    serie = {}
    if PREZZI_STORICI.exists():
        righe = PREZZI_STORICI.read_bytes().decode("cp1252", errors="replace").splitlines()
        for r in righe[1:]:
            c = r.split(";")
            if len(c) < 3 or not re.fullmatch(r"\d{6}", c[0].strip()):
                continue
            m = f"{c[0][:4]}-{c[0][4:6]}"
            pun, psv = num(c[1], None), num(c[2], None)
            if pun and psv:
                serie[m] = {"pun": pun, "psv": psv}
    if MENSILI_EXTRA.exists():
        for m, v in json.loads(MENSILI_EXTRA.read_text(encoding="utf-8")).items():
            serie[m] = {**serie.get(m, {}), **v}
    return [{"m": m, **v} for m, v in sorted(serie.items())]


def valore_giorno(lista, consumo):
    validi = [x for x in lista if x["tipo"] == "fisso" and not x["penale"]
              and (x["regioni"] is None or len(x["regioni"]) >= 15)
              and (not x["cmax"] or x["cmin"] <= consumo <= x["cmax"])]
    if not validi:
        return None
    return round(min(x["unit"] + x["extra"] + (x["fisso"] + x["una"]) / consumo for x in validi), 4)


def punto(giorno, luce, gas, indici):
    p = {"d": giorno.isoformat(), "luce": valore_giorno(luce, 2700), "gas": valore_giorno(gas, 1400)}
    for k in ("pun", "psv"):
        if indici.get(k, {}).get("valore") is not None:
            p[k] = indici[k]["valore"]
    return p


def aggiorna_storico(nuovi):
    st = json.loads(STORICO.read_text(encoding="utf-8")) if STORICO.exists() else []
    per_giorno = {x["d"]: x for x in st}
    for n in nuovi:
        per_giorno[n["d"]] = {**per_giorno.get(n["d"], {}), **n}
    st = sorted(per_giorno.values(), key=lambda x: x["d"])[-400:]
    STORICO.parent.mkdir(parents=True, exist_ok=True)
    STORICO.write_text(json.dumps(st, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return st


def ricostruisci_storico(settimane, oggi):
    nuovi = []
    for k in range(settimane, 0, -1):
        g = oggi - dt.timedelta(days=7 * k)
        ym, ymd = g.strftime("%Y_%m"), g.strftime("%Y%m%d")
        e, gp = RAW / f"st_E_{ymd}.xml", RAW / f"st_G_{ymd}.xml"
        RAW.mkdir(parents=True, exist_ok=True)
        ok = scarica(f"{BASE}/offerteML/{ym}/PO_Offerte_E_MLIBERO_{ymd}.xml", e, 2) and scarica(f"{BASE}/offerteML/{ym}/PO_Offerte_G_MLIBERO_{ymd}.xml", gp, 2)
        if not ok:
            print(f"  storico: file del {g} non disponibili, salto")
            continue
        adesso = dt.datetime.combine(g, dt.time(12, 0))
        luce, _ = elabora(e, "luce", adesso)
        gas, _ = elabora(gp, "gas", adesso)
        nuovi.append({"d": g.isoformat(), "luce": valore_giorno(luce, 2700), "gas": valore_giorno(gas, 1400)})
        e.unlink(missing_ok=True)
        gp.unlink(missing_ok=True)
        print(f"  storico {g}: luce {nuovi[-1]['luce']} gas {nuovi[-1]['gas']}")
    return nuovi


def esempio_storico(oggi, finale):
    import random
    rnd = random.Random(7)
    ancore = {"luce": [(365, 0.135), (300, 0.152), (190, 0.138), (150, 0.131), (90, 0.196), (60, 0.187), (30, 0.194), (0, finale["luce"])],
              "gas": [(365, 0.46), (300, 0.57), (190, 0.48), (150, 0.50), (90, 0.63), (60, 0.645), (30, 0.652), (0, finale["gas"])]}
    def interp(a, k):
        for (k1, v1), (k2, v2) in zip(a, a[1:]):
            if k2 <= k <= k1:
                return v1 + (v2 - v1) * (k1 - k) / (k1 - k2)
        return a[-1][1]
    out = []
    for k in range(365, -1, -1):
        g = oggi - dt.timedelta(days=k)
        out.append({"d": g.isoformat(),
                    "luce": round(interp(ancore["luce"], k) * (1 + rnd.uniform(-0.003, 0.003)) if k else finale["luce"], 4),
                    "gas": round(interp(ancore["gas"], k) * (1 + rnd.uniform(-0.003, 0.003)) if k else finale["gas"], 4)})
    return out


NOMI_ESC = {
    "non domestica": "Per aziende, non per la casa",
    "riservata o condizionata": "Riservate o legate ad altri servizi",
    "abbinata a un prodotto da comprare": "Valide solo se compri anche altro, come un'assicurazione o una caldaia",
    "componenti regolate aggiuntive": "Con componenti fatturate a parte",
    "struttura prezzi complessa": "Prezzi a scaglioni o che cambiano nel tempo",
    "solo locale": "Valide solo in alcuni comuni",
    "solo abbinata": "Solo insieme luce e gas",
    "indice non gestito": "Legate a indici diversi da PUN e PSV",
    "valori fuori scala": "Con valori anomali",
    "dati incompleti": "Con dati incompleti",
}

PAGINA_COME = """<!DOCTYPE html>
<html lang="it" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>try{{if(localStorage.getItem('giungla-tema')==='dark')document.documentElement.dataset.theme='dark'}}catch(e){{}}</script>
<title>Come funziona e domande frequenti | La giungla delle bollette</title>
<meta name="description" content="Da dove vengono i dati, come calcoliamo il prezzo reale delle offerte luce e gas, quali offerte escludiamo e le risposte alle domande più frequenti.">
<link rel="canonical" href="https://lagiungladellebollette.it/come-funziona">
<link rel="icon" href="favicon.ico" sizes="48x48">
<link rel="icon" href="logo.svg" type="image/svg+xml">
<link rel="icon" href="favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="site.webmanifest">
<meta name="theme-color" content="#00b66b">
<meta property="og:title" content="Come funziona | La giungla delle bollette">
<meta property="og:description" content="Da dove vengono i dati, come calcoliamo il prezzo reale delle offerte luce e gas e quali offerte escludiamo.">
<meta property="og:url" content="https://lagiungladellebollette.it/come-funziona">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary_large_image">
<meta property="og:image" content="https://lagiungladellebollette.it/og.png">
<link rel="preload" href="fonts/schibsted-grotesk-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
<script type="application/ld+json">{jsonld}</script>
{base}
<style>
.ph{{background:var(--gr);color:#0b0b0b}}
.ph h1{{font-size:clamp(36px,5.6vw,62px)}}
.ph p{{font-weight:600;margin:12px 0 0;font-size:clamp(17px,1.8vw,19px);max-width:60ch}}
.ph .palm{{right:-30px;top:-30px;width:300px;color:#00804b;transform:rotate(8deg) scaleX(-1)}}
.ph .cta{{margin-top:20px}}
.ph{{padding-top:clamp(40px,5vw,72px);padding-bottom:clamp(110px,12vw,180px)}}
.ph .wrap{{display:flex;align-items:center;min-height:clamp(220px,22vw,340px)}}
.ph .prato{{position:absolute;left:0;bottom:-2px;height:clamp(110px,12vw,180px);aspect-ratio:1855/360;background:url(prato.webp) no-repeat left bottom/100% 100%;-webkit-mask-image:linear-gradient(90deg,#000 93%,transparent);mask-image:linear-gradient(90deg,#000 93%,transparent);z-index:0;pointer-events:none}}
.ph .htx{{max-width:min(640px,56%)}}
.ph .tuc{{position:absolute;right:0;bottom:0;z-index:1;width:clamp(320px,38vw,560px);height:auto;pointer-events:none}}
@media(max-width:760px){{.ph{{padding-bottom:210px}}.ph .wrap{{min-height:0}}.ph .htx{{max-width:100%}}.ph .tuc{{width:250px}}.ph .prato{{height:90px}}}}
</style>
</head>
<body>
{sprite}
{header}
<section class="ph band">
  <div class="prato" aria-hidden="true"></div>
  <img class="tuc" src="tucano-lente.webp" width="1000" height="811" alt="Il tucano della giungla controlla le offerte con la lente d'ingrandimento">
  <div class="wrap"><div class="htx"><h1>Come funziona</h1><p>Da dove vengono i dati, come calcoliamo il prezzo reale e quali offerte lasciamo fuori. In fondo le domande più frequenti.</p><a class="cta" href="./#classifica">Vai alla classifica di oggi</a></div></div>
</section>
{corpo}
{footer}
{stats}
<script>
const testa = document.querySelector('.top');
addEventListener('scroll', () => testa.classList.toggle('small', scrollY > 40), {{passive: true}});
const on = document.querySelector('.top nav a.on');
if (on) on.parentElement.scrollLeft = on.offsetLeft - 70;
</script>
</body>
</html>
"""


def pagina_come(home, corpo, luce, gas, esclusi, cdispd, domande, lc, agg, fonti, logo):
    tot = sum(sum(v.values()) for v in esclusi.values()) + len(luce) + len(gas)
    righe = "".join(f"<div><span>{html.escape(n)}</span><b>{seo.mig(v)}</b></div>"
                    for k, n in NOMI_ESC.items() if (v := esclusi["luce"].get(k, 0) + esclusi["gas"].get(k, 0)))
    corpo = (corpo.replace("__CD__", f"{cdispd:.4f}".replace(".", ","))
             .replace("__NTOT__", seo.mig(tot)).replace("__NOK__", seo.mig(len(luce) + len(gas)))
             .replace("__ESCLUSI__", righe).replace("__FAQ__", seo.sezione_faq(domande))
             .replace("<h2>Come funziona</h2>", "<h2>In tre passi</h2>")
             .replace('<details class="det box">', '<details class="det box" open>'))
    i = home.index('<svg width="0"')
    sprite = home[i:home.index("</svg>", i) + 6]
    base, header, footer = legale.parti(home, logo, lc["email"], agg, fonti)
    header = header.replace('class="pg"', 'class="pg on" aria-current="page"')
    return PAGINA_COME.format(jsonld=seo.jsonld_come(domande), base=base, sprite=sprite, header=header, corpo=corpo, footer=footer, stats=legale.statistiche(lc))


PREDEFINITI = {"extra": 0, "una": 0, "sconti": [], "avvisi": [], "regioni": None, "cmin": 0, "cmax": 0, "via": None, "sito": None, "penale": False, "mesi": None}


def snello(x):
    return {k: v for k, v in x.items() if k not in ("piva", "canale_note") and not (k in PREDEFINITI and v == PREDEFINITI[k])}


def statico_hero(luce, gas):
    out = []
    for m, lista, u, c in (("luce", luce, "kWh", 2700), ("gas", gas, "Smc", 1400)):
        b = seo.migliori(lista, c, 1)
        if not b:
            continue
        x = b[0]
        out.append(f'<article class="hc"><div class="hh"><h2>{"Luce" if m == "luce" else "Gas"}</h2></div>'
                   f'<p>Il prezzo fisso più conveniente di oggi è <b>{seo.eur(seo.reale(x, c))} €/{u}</b>, quota fissa compresa: '
                   f'{html.escape(x["vend"])}, {html.escape(x["nome"])}.</p></article>')
    return "".join(out)


def statico_lista(luce, gas):
    out = []
    for m, lista, u, c in (("luce", luce, "kWh", 2700), ("gas", gas, "Smc", 1400)):
        out.append(f'<h3>Le offerte {m} a prezzo fisso più convenienti di oggi</h3>')
        for i, x in enumerate(seo.migliori(lista, c, 5), 1):
            durata = f"bloccato {x['mesi']} mesi, " if x.get("mesi") else ""
            out.append(f'<article class="of box"><div class="rk">{i}</div><div><div class="vn">{html.escape(x["vend"])}</div><div class="nm">{html.escape(x["nome"])}</div></div>'
                       f'<div class="pz"><b>{seo.eur(seo.reale(x, c))} €</b><span>per {u}, quota fissa compresa, {durata}senza penale</span></div></article>')
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--locale", help="cartella con file open data già scaricati")
    ap.add_argument("--min-offerte", type=int, default=30)
    ap.add_argument("--storico", type=int, default=0, help="ricostruisce lo storico scaricando N settimane passate")
    ap.add_argument("--anteprima", action="store_true", help="se lo storico è corto usa dati di esempio nel grafico")
    a = ap.parse_args()
    adesso = ora_italiana()
    giorno, file = file_locali(a.locale) if a.locale else scarica_open_data(adesso.date())
    if a.locale:
        adesso = dt.datetime.combine(giorno, dt.time(12, 0))
    pe, pg = parametri(file["PE"]), parametri(file["PG"])
    luce, esc_l = elabora(file["E"], "luce", adesso)
    gas, esc_g = elabora(file["G"], "gas", adesso)
    for nome, lista in (("luce", luce), ("gas", gas)):
        fissi = sum(1 for x in lista if x["tipo"] == "fisso")
        print(f"{nome}: {len(lista)} offerte valide ({fissi} a prezzo fisso)")
        if fissi < a.min_offerte / 3 or len(lista) < a.min_offerte:
            raise SystemExit(f"Troppe poche offerte di {nome}: controllo di sicurezza fallito, sito non aggiornato")
    indici = json.loads(INDICI.read_text(encoding="utf-8")) if INDICI.exists() else {}
    mensili = indici_mensili()
    for k, nome in (("pun", "GME, PUN Index media mensile"), ("psv", "PSV day-ahead media mensile")):
        ult = [x for x in mensili if x.get(k)]
        if ult and ult[-1]["m"] >= indici.get(k, {}).get("mese", ""):
            indici[k] = {"valore": ult[-1][k], "mese": ult[-1]["m"], "fonte": nome}
    nuovi = ricostruisci_storico(a.storico, giorno) if a.storico else []
    storico = aggiorna_storico(nuovi + [punto(giorno, luce, gas, indici)])
    esempio = False
    if a.anteprima and len(storico) < 8:
        storico, esempio = esempio_storico(giorno, storico[-1]), True
    dati = {
        "aggiornato": giorno.isoformat(),
        "generato": adesso.strftime("%Y-%m-%d %H:%M"),
        "cdispd": pe.get("cdispd", 0),
        "lambda": pe.get("lambda", 0.1),
        "indici": indici,
        "voci": json.loads((ROOT / "data" / "voci_regolate.json").read_text(encoding="utf-8")),
        "storico": storico,
        "mensili": mensili[-72:],
        "storico_esempio": esempio,
        "luce": luce,
        "gas": gas,
        "esclusi": {"luce": esc_l, "gas": esc_g},
    }
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "dati.json").write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    js = json.dumps({**dati, "luce": [snello(x) for x in luce], "gas": [snello(x) for x in gas]}, ensure_ascii=False, separators=(",", ":"))
    logo = (ROOT / "scripts" / "logo.svg").read_text(encoding="utf-8")
    (SITE / "logo.svg").write_text(logo, encoding="utf-8")
    for f in (ROOT / "scripts" / "icone").iterdir():
        (SITE / f.name).write_bytes(f.read_bytes())
    (SITE / "giungla.svg").write_text((ROOT / "scripts" / "giungla.svg").read_text(encoding="utf-8"), encoding="utf-8")
    tot = sum(sum(v.values()) for v in (esc_l, esc_g)) + len(luce) + len(gas)
    rs = seo.riepilogo(giorno, luce, gas, indici, tot, len(luce) + len(gas))
    domande = seo.faq(rs)
    (SITE / "og.png").write_bytes((ROOT / "scripts" / "og.png").read_bytes())
    (SITE / "robots.txt").write_text(seo.robots(), encoding="utf-8")
    (SITE / "sitemap.xml").write_text(seo.sitemap(rs), encoding="utf-8")
    (SITE / "llms.txt").write_text(seo.llms(rs, domande), encoding="utf-8")
    fonti = "; ".join(x for x in (indici.get("pun", {}).get("fonte"), indici.get("psv", {}).get("fonte")) if x) or "non disponibili"
    agg = f"Dati del Portale Offerte del {seo.data_it(giorno)}, controllati tre volte al giorno."
    lc = legale.genera(ROOT, SITE, logo, TEMPLATE.read_text(encoding="utf-8"), (ROOT / "scripts" / "fronde.svg").read_text(encoding="utf-8"), agg, fonti)
    tpl = TEMPLATE.read_text(encoding="utf-8")
    a, b = tpl.index("<!--PAGINA-COME-->"), tpl.index("<!--/PAGINA-COME-->")
    corpo_come, tpl = tpl[a + len("<!--PAGINA-COME-->"):b], tpl[:a] + tpl[b + len("<!--/PAGINA-COME-->"):]
    pagina = tpl.replace("__FONT__", legale.FONT).replace("__EMAIL__", html.escape(lc["email"])).replace("__STATS__", legale.statistiche(lc)).replace("__HEAD__", seo.testa(rs, [])).replace("__FAQ__", seo.sezione_faq(domande)).replace("__LOGO__", logo).replace("__PIANTE__", (ROOT / "scripts" / "piante.svg").read_text(encoding="utf-8") + (ROOT / "scripts" / "fronde.svg").read_text(encoding="utf-8")).replace("__DATI__", js.replace("</", "<\\/")).replace("__HERO__", statico_hero(luce, gas)).replace("__LISTA__", statico_lista(luce, gas))
    (SITE / "index.html").write_text(pagina, encoding="utf-8")
    come = pagina_come(pagina, corpo_come.replace("__PIANTE__", ""), luce, gas, {"luce": esc_l, "gas": esc_g}, pe.get("cdispd", 0), domande, lc, agg, fonti, logo)
    (SITE / "come-funziona.html").write_text(come, encoding="utf-8")
    for f in ("tucano-lente.webp", "prato.webp"):
        (SITE / f).write_bytes((ROOT / "scripts" / f).read_bytes())
    (SITE / "CNAME").write_text("lagiungladellebollette.it\n", encoding="utf-8")
    print(f"Sito generato in {SITE} con i dati del {giorno:%d/%m/%Y}")


if __name__ == "__main__":
    main()
