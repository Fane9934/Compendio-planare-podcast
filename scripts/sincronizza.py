"""Copia audio e testi dalla cartella Drive in audio/ e testi/ e aggiorna episodi.json."""
import io, json, os, re, sys, urllib.parse, urllib.request, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

API = "https://www.googleapis.com/drive/v3/files"
ROOT = Path(__file__).resolve().parent.parent
ESTENSIONI = (".mp3", ".m4a", ".ogg", ".opus", ".wav", ".aac", ".flac")
TESTI = (".txt", ".md", ".docx", ".pdf")
DOC_GOOGLE = "application/vnd.google-apps.document"
LIMITE = 100 * 1024 * 1024  # limite di GitHub per file


def leggi(url):
    return urllib.request.urlopen(url, timeout=300)


def id_cartella(valore):
    """Accetta sia il link della cartella sia il solo ID."""
    m = re.search(r"(?:folders/|[?&]id=)([\w-]+)", valore)
    return m.group(1) if m else valore.strip()


def elenco(cartella, chiave):
    file, pagina = [], None
    while True:
        p = {"q": f"'{cartella}' in parents and trashed=false", "key": chiave,
             "pageSize": 1000,
             "fields": "nextPageToken,files(id,name,mimeType,size,md5Checksum,createdTime,modifiedTime)"}
        if pagina:
            p["pageToken"] = pagina
        with leggi(API + "?" + urllib.parse.urlencode(p)) as r:
            dati = json.load(r)
        file += dati.get("files", [])
        pagina = dati.get("nextPageToken")
        if not pagina:
            return file


def numero_e_titolo(nome):
    base = Path(nome).stem.replace("_", " ").strip()
    # vale "06 - Titolo" e anche "Episodio 6 - Titolo" o "Ep. 6"
    m = re.match(r"^(?:(?:episodio|ep\b)\.?\s*)?(\d+)\s*[-–—.:)]*\s*(.*)$", base, re.IGNORECASE)
    if m:
        return int(m.group(1)), m.group(2) or f"Episodio {int(m.group(1))}"
    return None, base


def contenuto(f, chiave):
    if f.get("mimeType") == DOC_GOOGLE:
        url = f"{API}/{f['id']}/export?" + urllib.parse.urlencode({"mimeType": "text/plain", "key": chiave})
    else:
        url = f"{API}/{f['id']}?" + urllib.parse.urlencode({"alt": "media", "key": chiave})
    with leggi(url) as r:
        return r.read()


def testo_da_docx(dati):
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(dati)) as z:
        radice = ET.fromstring(z.read("word/document.xml"))
    return "\n".join("".join(t.text or "" for t in p.iter(w + "t")) for p in radice.iter(w + "p"))


def tipo(f):
    nome = f["name"].lower()
    if f.get("mimeType") == DOC_GOOGLE or nome.endswith(TESTI):
        return "testo"
    return "audio" if nome.endswith(ESTENSIONI) else None


def nome_e_titolo(f):
    # Un documento Google non ha estensione: non va tagliato al primo punto.
    nome = f["name"] + (".gdoc" if f.get("mimeType") == DOC_GOOGLE else "")
    return numero_e_titolo(nome)


def copia(f, chiave, vecchi):
    """Scarica il file se è nuovo o cambiato; restituisce percorso e versione."""
    ext = Path(f["name"]).suffix.lower()
    if tipo(f) == "audio":
        percorso = f"audio/{f['id']}{ext}"
    else:
        percorso = f"testi/{f['id']}{'.pdf' if ext == '.pdf' and f.get('mimeType') != DOC_GOOGLE else '.txt'}"
    versione = f.get("md5Checksum") or f.get("modifiedTime", "")
    destinazione = ROOT / percorso
    if vecchi.get(percorso) != versione or not destinazione.exists():
        print("Scarico", f["name"])
        dati = contenuto(f, chiave)
        if ext == ".docx" and f.get("mimeType") != DOC_GOOGLE:
            dati = testo_da_docx(dati).encode()
        destinazione.write_bytes(dati)
    return percorso, versione


def sincronizza(cartella, chiave):
    indice = ROOT / "episodi.json"
    vecchi = {}
    for e in json.loads(indice.read_text(encoding="utf-8")):
        for campo in ("audio", "testo"):
            if e.get(campo):
                vecchi[e[campo]] = e["v_" + campo]
    remoti = [f for f in elenco(cartella, chiave) if tipo(f)]
    # Una cartella non più condivisa risulta vuota: meglio fermarsi che cancellare tutto.
    if not remoti and vecchi:
        sys.exit("La cartella Drive risulta vuota: controlla la condivisione. Non cancello nulla.")

    for cartella_locale in ("audio", "testi"):
        (ROOT / cartella_locale).mkdir(exist_ok=True)
    episodi, usati = [], set()
    # prima gli audio, poi i testi da abbinare
    for f in sorted(remoti, key=lambda f: (tipo(f) != "audio", f["name"])):
        if int(f.get("size", 0)) >= LIMITE:
            print(f"::warning::{f['name']} supera i 100 MB: saltato")
            continue
        campo = tipo(f)
        numero, titolo = nome_e_titolo(f)
        percorso, versione = copia(f, chiave, vecchi)
        usati.add(percorso)
        compagno = None
        if campo == "testo":  # stesso numero, oppure stesso titolo
            compagno = next((e for e in episodi if not e["testo"] and (
                e["numero"] == numero if numero is not None and e["numero"] is not None
                else e["titolo"].lower() == titolo.lower())), None)
        if compagno is None:
            compagno = {"id": f["id"], "numero": numero, "titolo": titolo, "audio": None,
                        "testo": None, "data": f.get("createdTime", "")[:10]}
            episodi.append(compagno)
        compagno[campo] = percorso
        compagno["v_" + campo] = versione

    for percorso in set(vecchi) - usati:
        (ROOT / percorso).unlink(missing_ok=True)

    episodi.sort(key=lambda e: (e["numero"] is None, e["numero"] or 0, e["data"], e["titolo"]))
    indice.write_text(json.dumps(episodi, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(episodi)} episodi")


if __name__ == "__main__":
    chiave = os.environ.get("GDRIVE_API_KEY", "").strip()
    cartella = id_cartella(os.environ.get("DRIVE_FOLDER", ""))
    if not chiave or not re.fullmatch(r"[\w-]{10,}", cartella):
        print("::warning::Chiave o link della cartella Drive mancanti: pubblico la pagina così com'è.")
    else:
        sincronizza(cartella, chiave)
