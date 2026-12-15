#!/usr/bin/env python3
"""
Genera una guía EPG (XMLTV) solo con los canales de canales.txt.

1. Descarga las guías públicas de fuentes.txt.
2. Empareja cada canal tuyo con un canal de esas guías (por nombre,
   por indicativo de estación tipo WABC/KTRK, o por alias.txt).
3. Escribe public/guide.xml.gz y public/guide.xml con IDs fijos,
   más reporte.txt con los canales encontrados y los que faltan.

Solo usa la biblioteca estándar de Python 3.
"""
import datetime as dt
import difflib
import gzip
import io
import os
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.abspath(__file__))
DIAS = int(os.environ.get("EPG_DIAS", "3"))          # días de programación
UMBRAL = float(os.environ.get("EPG_UMBRAL", "0.90"))  # parecido mínimo de nombres
SALIDA = os.path.join(BASE, "public")

QUITAR = r"\b(hd|fhd|uhd|sd|lq|4k|h|tv|television|televisión|channel|canal|network|east|este|latam|latino|america|américa|internacional|int|us|usa|mx|mexico|méxico|op\d)\b"


def leer_lista(nombre):
    ruta = os.path.join(BASE, nombre)
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        return [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]


def sin_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def normalizar(t, fuerte=False):
    t = sin_acentos(t.lower()).replace("&", " and ").replace("+", " plus ")
    t = re.sub(r"\.(\w{2})$", " ", t)  # sufijos de ID como ".mx"
    t = re.sub(r"[^a-z0-9]+", " ", t)
    if fuerte:
        t = re.sub(QUITAR, " ", t)
    return re.sub(r"\s+", " ", t).strip()


def crear_id(nombre):
    return re.sub(r"[^A-Za-z0-9]+", ".", sin_acentos(nombre)).strip(".") + ".epg"


def indicativo(nombre):
    """Indicativo de estación de USA (WABC, KTRK, KCAL...)."""
    for m in re.findall(r"\b([KW][A-Z]{2,3})(?:-?(?:DT|TV|CD|LD))?\b", nombre):
        if m not in {"WEST", "KIDS", "WILD", "WORLD", "WAPA", "WIN", "WE", "KANAL", "WBFS"}:
            return m
    return None


def casi_igual(a, b):
    """Acepta solo errores de escritura en palabras largas, no palabras distintas."""
    ta, tb = a.split(), b.split()
    if len(ta) != len(tb):
        return False
    for x, y in zip(ta, tb):
        if x != y and not (min(len(x), len(y)) >= 5 and difflib.SequenceMatcher(None, x, y).ratio() >= 0.8):
            return False
    return True


def descargar(url):
    print(f"  Descargando {url}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 epg-xui"})
    with urllib.request.urlopen(req, timeout=180) as r:
        datos = r.read()
    if datos[:2] == b"\x1f\x8b":
        datos = gzip.decompress(datos)
    return datos


def leer_canales_fuente(datos):
    canales = {}
    for _, el in ET.iterparse(io.BytesIO(datos), events=("end",)):
        if el.tag == "channel":
            nombres = [d.text.strip() for d in el.findall("display-name") if d.text]
            icono = el.find("icon")
            canales[el.get("id")] = {
                "nombres": nombres,
                "icono": icono.get("src") if icono is not None else None,
            }
            el.clear()
        elif el.tag == "programme":
            el.clear()
    return canales


def main():
    mios = leer_lista("canales.txt")
    fuentes = leer_lista("fuentes.txt")
    alias = {}
    for l in leer_lista("alias.txt"):
        if "=" in l:
            a, b = l.split("=", 1)
            alias[a.strip().lower()] = b.strip()
    if not mios or not fuentes:
        sys.exit("Faltan canales.txt o fuentes.txt")

    print(f"{len(mios)} canales, {len(fuentes)} fuentes")
    datos_fuentes, indice = [], []  # indice: (fuente, id, nombre_norm, nombre_fuerte, nombres)
    for i, url in enumerate(fuentes):
        try:
            datos = descargar(url)
        except Exception as e:  # una fuente caída no detiene todo
            print(f"  !! No se pudo descargar: {e}")
            datos_fuentes.append(None)
            continue
        datos_fuentes.append(datos)
        for cid, info in leer_canales_fuente(datos).items():
            for n in info["nombres"] + [cid]:
                indice.append((i, cid, normalizar(n), normalizar(n, True), info))

    # Índices por fuente: se busca fuente por fuente, en el orden de fuentes.txt,
    # así una coincidencia en México/Latinoamérica siempre gana a USA o España.
    por_id = {}
    fuentes_idx = [dict(norm={}, fuerte={}, cs={}, orden={}) for _ in fuentes]
    for e in indice:
        d = fuentes_idx[e[0]]
        d["norm"].setdefault(e[2], e)
        if e[3]:
            d["fuerte"].setdefault(e[3], e)
            d["orden"].setdefault(" ".join(sorted(e[3].split())), e)
        for tok in re.findall(r"\b([kw][a-z]{2,3})\b", e[2]):
            d["cs"].setdefault(tok, e)
        por_id.setdefault(e[1].lower(), e)
    for d in fuentes_idx:
        d["claves"] = [k for k in d["fuerte"] if len(k) >= 3 and re.search("[a-z]", k)]
    todos_norm = {}
    for d in fuentes_idx:
        for k, v in d["norm"].items():
            todos_norm.setdefault(k, v)

    def buscar_en(d, nombre):
        e = d["norm"].get(normalizar(nombre))
        if e:
            return e, "exacto"
        cs = indicativo(nombre)
        if cs and cs.lower() in d["cs"]:
            return d["cs"][cs.lower()], f"indicativo {cs}"
        f = normalizar(nombre, True)
        if f and len(f) >= 3 and re.search("[a-z]", f):
            e = d["fuerte"].get(f)
            if e:
                return e, "nombre"
            e = d["orden"].get(" ".join(sorted(f.split())))
            if e and len(f.split()) >= 2:
                return e, "mismas palabras"
            if len(f) >= 5:
                for c in difflib.get_close_matches(f, d["claves"], n=5, cutoff=UMBRAL):
                    if casi_igual(f, c):
                        return d["fuerte"][c], f"parecido a '{c}'"
        return None, ""

    emparejados, faltan = {}, []
    for nombre in mios:
        e, como = None, ""
        a = alias.get(nombre.lower())
        if a:
            e = por_id.get(a.lower()) or todos_norm.get(normalizar(a))
            if not e:
                for d in fuentes_idx:
                    e = d["fuerte"].get(normalizar(a, True))
                    if e:
                        break
            como = "alias"
        else:
            for d in fuentes_idx:
                e, como = buscar_en(d, nombre)
                if e:
                    break
        if e:
            emparejados[nombre] = (e, como)
        else:
            faltan.append(nombre)

    # Qué ID de origen alimenta qué IDs míos (uno de origen puede servir a varios)
    destino = {}
    for nombre, (e, _) in emparejados.items():
        destino.setdefault((e[0], e[1]), []).append(nombre)

    ahora = dt.datetime.now(dt.timezone.utc)
    desde, hasta = ahora - dt.timedelta(hours=6), ahora + dt.timedelta(days=DIAS)

    def en_rango(t):
        try:
            m = re.match(r"(\d{14})\s*([+-]\d{4})?", t or "")
            d = dt.datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
            off = m.group(2) or "+0000"
            delta = dt.timedelta(hours=int(off[1:3]), minutes=int(off[3:5]))
            d = d.replace(tzinfo=dt.timezone.utc) - (delta if off[0] == "+" else -delta)
            return d
        except Exception:
            return None

    tv = ET.Element("tv", {"generator-info-name": "epg-xui"})
    for nombre, (e, _) in emparejados.items():
        ch = ET.SubElement(tv, "channel", {"id": crear_id(nombre)})
        ET.SubElement(ch, "display-name").text = nombre
        if e[4]["icono"]:
            ET.SubElement(ch, "icon", {"src": e[4]["icono"]})

    total = 0
    for i, datos in enumerate(datos_fuentes):
        if not datos:
            continue
        for _, el in ET.iterparse(io.BytesIO(datos), events=("end",)):
            if el.tag != "programme":
                if el.tag == "channel":
                    el.clear()
                continue
            nombres = destino.get((i, el.get("channel")))
            if nombres:
                ini, fin = en_rango(el.get("start")), en_rango(el.get("stop"))
                if ini and fin and fin > desde and ini < hasta:
                    for n in nombres:
                        p = ET.fromstring(ET.tostring(el))
                        p.set("channel", crear_id(n))
                        tv.append(p)
                        total += 1
            el.clear()

    os.makedirs(SALIDA, exist_ok=True)
    xml = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(tv, encoding="utf-8")
    with open(os.path.join(SALIDA, "guide.xml"), "wb") as f:
        f.write(xml)
    with gzip.open(os.path.join(SALIDA, "guide.xml.gz"), "wb") as f:
        f.write(xml)

    lineas = [
        f"Generado: {ahora:%Y-%m-%d %H:%M} UTC",
        f"Canales con guía: {len(emparejados)} de {len(mios)}  |  Programas: {total}",
        "",
        "== CON GUÍA (tu canal -> ID para XUI  <=  canal de la fuente [cómo]) ==",
    ]
    for nombre, (e, como) in sorted(emparejados.items()):
        origen = re.sub(r"^.*epg_ripper_|\.xml(\.gz)?$", "", fuentes[e[0]])
        lineas.append(f"{nombre} -> {crear_id(nombre)}  <=  {e[1]} ({origen}) [{como}]")
    lineas += ["", f"== SIN GUÍA ({len(faltan)}) ==", *sorted(faltan)]
    with open(os.path.join(BASE, "reporte.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    with open(os.path.join(SALIDA, "index.html"), "w", encoding="utf-8") as f:
        f.write('<meta charset="utf-8"><h1>EPG para XUI</h1>'
                '<p><a href="guide.xml.gz">guide.xml.gz</a> | <a href="guide.xml">guide.xml</a></p>'
                f"<pre>{chr(10).join(lineas[:2])}</pre>")
    print("\n".join(lineas[:2]))


if __name__ == "__main__":
    main()
