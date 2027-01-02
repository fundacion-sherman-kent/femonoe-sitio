# -*- coding: utf-8 -*-
"""Arma el tablero de FEMÓNOE: una sola página, sin servidor y sin tokens.

Lee lo que ya hay en el depósito —padrón, series, alertas, señales y calendario—
y escribe `tablero/index.html` con los datos adentro, para que abra con doble
clic y para que el robot la pueda regenerar todos los días.

Qué muestra, y por qué en ese orden:

1. **El mosaico de los 33 y el mapa al lado**, que son la entrada.
2. **Las alertas**, cada una con la chispa de 30 días de la serie que la disparó
   —con su umbral punteado— y la barra de plazo.
3. **El marcador por banda de Kent**: de las que la casa dijo «probable»,
   cuántas ocurrieron.
4. **El calendario institucional.**
5. **La ficha de cada Estado**, que se abre al tocar su celda o su país en el
   mapa.

Identidad: manual de la casa, sin un solo color de fuera. Fondo claro, franja
blanca con el logotipo enlazado y la línea violeta, y **el naranja reservado** a
la alerta vencida sin evidencia suficiente.

  python tablero.py          escribe tablero/index.html
"""
import csv
import json
import shutil
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from disarm import lectura as lectura_disarm  # noqa: E402
import zonas as _zonas  # noqa: E402

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "tablero"
SERIES = RAIZ / "datos" / "series"
GEO = SALIDA / "geo" / "paises-alc.geojson"
PADRON = json.loads((RAIZ / "padron.json").read_text(encoding="utf-8"))["estados"]
# El nombre de cada Estado por su ISO3. Lo usan el reparto de las alertas de
# zona y el horizonte; faltaba, y el reparto habría reventado al dibujar la
# primera alerta de zona.
NOMBRE = {p["iso3"]: p["nombre"] for p in PADRON}
CONF = json.loads((RAIZ / "umbrales.json").read_text(encoding="utf-8"))
# La pastilla de cada eje en el mosaico de los 33. Eran las iniciales sueltas
# —G, S, I— y la dirección las señaló el 2/10/2026: nadie decodifica una letra,
# y la del eje informativo era «I» de *informativo* cuando la palabra que el
# lector ve en todos lados es «entorno». Tres o cuatro letras entran igual en la
# celda y se adivinan; el nombre entero sigue en el `title`.
EJES = [("gobernabilidad", "Gob"), ("seguridad", "Seg"), ("entorno informativo", "Info")]
SITIO_PUBLICO = "https://femonoe.fundacionkent.org"
# EL CAMINO DE VUELTA AL SITIO DE LA FUNDACIÓN.
#
# Medido el 19/11/2026 sobre el HTML publicado: FEMÓNOE tenía **un** enlace a
# `fundacionkent.org` —el logotipo de la cabecera— y **ninguno** a los análisis
# ni a las membresías. SIWA tiene siete y dos, pero SIWA vive dentro de
# `fundacionkent.org` y hereda su menú; FEMÓNOE está en un subdominio con
# cabecera propia, así que **quien llega no tiene por dónde volver**.
#
# Van en el pie, en prosa y sin precios ni botones de compra: quien entra a
# consultar alertas no vino a comprar, y una plataforma de datos abiertos que
# pide plata se lee distinto. Llevan UTM para que la medición pueda separar lo
# que llega desde acá de lo que llega de otro lado.
_UTM = "utm_source=femonoe&amp;utm_medium=referral&amp;utm_campaign=pie"
ARTICULOS = f"https://fundacionkent.org/articulos/?{_UTM}"
MEMBRESIAS = f"https://fundacionkent.org/membresias/?{_UTM}"
#
# EL PARRAFO VA UNA SOLA VEZ EN EL CODIGO. Lo usan las tres plantillas -la
# portada, la pagina de metodo y cada pagina de alerta- por `@@pie_fundacion@@`.
# Tres copias pegadas a mano se separan sin que nadie lo note: la primera vez
# que alguien corrija el rotulo de un enlace lo va a corregir en una.
# LA NAVEGACION DE LA FRANJA, EN UN SOLO LUGAR.
#
# Hasta el 20/11/2026 la franja de FEMONOE no llevaba NINGUN enlace: ni a sus
# propias paginas ni al sitio de la Fundacion. Quien entraba por una alerta no
# tenia como llegar al metodo, al horizonte ni al resto del trabajo de la casa
# -salvo bajando hasta el pie-. Ysyry, que es de la misma familia, lleva cuatro
# enlaces ahi arriba desde siempre. Lo noto la direccion comparando las dos.
#
# Las CUATRO plantillas -portada, alerta, metodo y horizonte- la piden a esta
# funcion. `base` es el prefijo relativo: las paginas de alerta viven un nivel
# adentro y necesitan "../". `aqui` marca la pagina en la que uno esta, para no
# ofrecerle al lector un enlace a donde ya esta parado.
def nav_franja(base="", aqui=""):
    paginas = [("index.html", "Los 33 Estados"), ("horizonte.html", "El horizonte"),
               ("metodo.html", "Método")]
    partes = []
    for archivo, texto in paginas:
        if archivo == aqui:
            partes.append(f'<span class="nav-aqui" aria-current="page">{texto}</span>')
        else:
            partes.append(f'<a href="{base}{archivo}">{texto}</a>')
    # La campana propia: `pie` y `franja` tienen que poder separarse en la
    # medicion, porque responden a momentos distintos del lector.
    enlace = ARTICULOS.replace("utm_campaign=pie", "utm_campaign=franja")
    partes.append(f'<a href="{enlace}" target="_blank" rel="noopener">'
                  f'Análisis de la región ↗</a>')
    return '<nav class="franja-nav">' + "\n    ".join(partes) + '</nav>'


PIE_FUNDACION = f'''<p><b>El resto del trabajo de la Fundación.</b> FEMÓNOE anuncia
  hechos con probabilidad y plazo; el análisis que los explica se publica aparte:
  <a href="{ARTICULOS}" target="_blank" rel="noopener">los informes sobre América
  Latina y el Caribe</a>. Quien quiera sostener este trabajo puede hacerse
  <a href="{MEMBRESIAS}" target="_blank" rel="noopener">socio de la Fundación</a>
  — <b>las alertas y los datos de esta plataforma son libres y gratuitos, hoy y
  siempre</b>, y eso no depende de ninguna membresía.</p>'''
FUNDACION = ("https://fundacionkent.org/?utm_source=femonoe&amp;utm_medium=referral"
             "&amp;utm_campaign=tablero")
SIWA = "https://siwa.fundacionkent.org/sitio/pais/{slug}.html"
BANDAS = ["casi con certeza", "muy probable", "probable", "posibilidades parejas",
          "improbable", "muy improbable", "casi con certeza no"]
FALTA = "COMPLETAR"


def _o_falta(valor, en_lugar=""):
    """El valor, o `en_lugar` cuando todavía es un marcador de pendiente.

    **Por qué existe.** `COMPLETAR` es la marca con que `alerta.py` deja ver
    qué le falta a un expediente: es una herramienta interna y **no se publica
    nunca**. El tablero ya cuidaba cuatro campos, pero no todos. Medido el
    13/10/2026 sobre el sitio que el robot publica, un visitante leía la
    palabra cinco veces: «confianza COMPLETAR» en la portada, «vence
    COMPLETAR» en la ficha de Haití, y en la página de la alerta descartada el
    3/10 la confianza, el cuerpo entero y el criterio de resolución.

    Una alerta descartada **se publica a propósito** —el disenso que la frenó
    es parte del método—, así que la página existe y tiene que decir con
    palabras lo que le falta y por qué, en lugar de mostrar el andamio.
    """
    s = str(valor if valor is not None else "")
    return en_lugar if (not s.strip() or s.startswith(FALTA)) else valor

# Paleta del manual. Ningún valor de fuera.
COLORES = {
    "azul": "#00121E",           # azul profundo · texto y titulares
    "fondo": "#F9F9F7",          # el fondo claro del sistema
    "superficie": "#FFFFFF",     # tarjetas y franja, como la web institucional
    "linea": "#DDE2E5",          # neutro de líneas
    "violeta": "#8C00E0",        # acento sobre claro (6,6:1)
    "violeta-claro": "#BA66EC",  # relleno y filetes, nunca texto chico
    "violeta-profundo": "#460070",
    "acero": "#667B89",          # filetes y texto grande
    "texto2": "#5A6E7B",         # texto chico sobre claro (5,3:1)
    "naranja": "#FB6500",        # RESERVADO: vencida sin evidencia suficiente
}


# --------------------------------------------------------------------------
# Lo que hay en el depósito
# --------------------------------------------------------------------------
ES_ALERTA = re.compile(r"^\d{4}-\d{2}-\d{2}-[A-Z]{3}-[GSI]$")


# **El tablero publicado no muestra borradores.**
#
# APARECIÓ MIDIENDO, el 13/10/2026. Quince minutos después de abrir el borrador
# de la señal de México, el tablero que el robot publica mostraba en la portada
# «México · seguridad · Borrador: el juicio todavía no está escrito», con enlace
# a su página. Abrir un expediente para que lo lea el panel **publicaba que la
# casa está escribiendo una alerta sobre ese Estado y ese eje**, antes del panel
# ciego, antes del décimo hombre y antes de la curaduría de la dirección.
#
# POR QUÉ SE SACA, Y NO SE PREGUNTA PRIMERO. El método de la casa es que una
# alerta llega al público **después** de las tres cosas. Y entre publicar
# trabajo en curso sin que nadie lo pidiera y retenerlo hasta que alguien lo
# pida, lo segundo es lo conservador y lo reversible.
#
# Y DESDE EL 4/12/2026 TAMPOCO SALEN LAS **DESCARTADAS**, por decisión expresa
# de la dirección: «no los muestres... a los usuarios les interesa la
# información final».
#
# REVIERTE UNA DECISIÓN ANTERIOR DEL ACTA, y queda dicho para que el registro
# no quede incoherente: hasta hoy las descartadas se publicaban a propósito,
# «porque el disenso que la frenó es parte del método». Lo que lo dio vuelta fue
# mirar lo que de verdad se estaba publicando. La página de una descartada son
# unos 2.500 caracteres que no informan de nada: dicen que la alerta no se
# publicó, quién la descartó y por qué —con el motivo interno completo, escrito
# para la casa y no para un lector—. Es el taller, no el producto.
#
# LO QUE NO SE PIERDE: el descarte sigue entero en el expediente y en el
# registro de curaduría, que es de donde aprende el aprendiz. Deja de ser una
# página pública; no deja de existir.
#
# SI LA DIRECCIÓN QUIERE LO CONTRARIO —mostrar el taller mientras trabaja— se
# saca `"borrador"` de esta lista y vuelve a verse. Queda en una sola línea
# justamente para que la decisión sea fácil de revertir.
#
# Y EL 1/1/2027 LA DIRECCIÓN QUISO LO CONTRARIO PARA LAS **DESCARTADAS**: «mostrá
# las dieciséis». Vuelven al sitio. Queda escrito que esto revierte la decisión
# expresa del 4/12/2026, y por qué no es volver atrás sin más.
#
# LO QUE CAMBIÓ NO ES LA DECISIÓN DE ESCONDER: ES LA COSA QUE SE MOSTRABA. La
# objeción del 4/12 era exacta y sigue en pie —la página de una descartada eran
# unos 2.500 caracteres de motivo interno, escrito para la casa y no para un
# lector: el taller, no el producto—. Así que no se reabre la puerta a lo mismo.
# Cada descarte lleva ahora `descarte.para_el_lector`: dos o tres oraciones en
# el idioma del lector que dicen qué se detectó y por qué no se anunció. Las
# dieciséis medidas el 1/1/2027 van de 212 a 380 caracteres.
#
# Y EL MOTIVO INTERNO NO SE PUBLICA, ni siquiera como respaldo. `_aviso_descarte`
# muestra `para_el_lector` y nada más; una descartada SIN ese texto no llega al
# sitio, que es la guarda de fondo: el día que alguien descarte una alerta sin
# escribirle la línea pública, la alerta se queda adentro en lugar de salir
# volcando el expediente. La regla de la casa es que el juicio no se automatiza;
# ésta es su hermana: la prosa para el público tampoco se improvisa sola.
# Lo que NO sale al público. «borrador» desde el 13/10/2026; «en curaduria»,
# «curada» y «detenida» desde el 4/12/2026: no son información para un lector,
# son estados del taller. «descartada» estuvo en esta lista del 4/12/2026 al
# 1/1/2027 y salió por orden de la dirección: ahora sale al sitio, pero sólo
# cuando tiene texto escrito para el lector.
EN_BORRADOR = ("borrador", "en curaduria", "curada", "detenida")


def _publicable(a):
    """Si esta alerta puede llegar al sitio.

    Una descartada es pública **sólo si alguien le escribió la línea para el
    lector**. No es un detalle de forma: sin ese texto la única prosa disponible
    es el motivo interno, y publicarlo fue exactamente lo que la dirección
    rechazó el 4/12/2026. Ante la duda la alerta se queda adentro, que es el
    lado conservador y el reversible.
    """
    estado = a.get("estado")
    if estado in EN_BORRADOR:
        return False
    if estado == "descartada":
        return bool(str((a.get("descarte") or {}).get("para_el_lector", "")).strip())
    return True


def _alertas(incluir_borradores=False):
    carpeta = RAIZ / "alertas"
    if not carpeta.exists():
        return []
    todas = (json.loads(f.read_text(encoding="utf-8"))
             for f in carpeta.glob("*.json") if ES_ALERTA.match(f.stem))
    if not incluir_borradores:
        todas = (a for a in todas if _publicable(a))
    return sorted(todas, key=lambda a: a["nace"], reverse=True)


def _calendario(tope=12):
    f = RAIZ / "calendario.json"
    if not f.exists():
        return []
    hoy = date.today()
    limite = hoy.replace(year=hoy.year + 1).isoformat()
    return [e for e in json.loads(f.read_text(encoding="utf-8"))
            if hoy.isoformat() <= e["fecha"] <= limite][:tope]


def _texto_de_focos(con_alerta, con_senal):
    """La frase de la leyenda del mapa, contada y no escrita a mano.

    Decía «Hoy son cuatro Estados en total» en el código, a mano. Era cierto el
    día que se escribió y falso el 17/11/2026, cuando no había ninguna alerta
    vigente. La dirección fijó que nada quede esperando que alguien se acuerde:
    un número escrito a mano en una leyenda envejece y miente sin avisar.
    """
    if not con_alerta and not con_senal:
        return ("Hoy no hay ninguno de los dos: ni un Estado con alerta vigente "
                "ni uno con señal sin juzgar.")
    partes = []
    if con_alerta:
        partes.append(f"{con_alerta} con alerta vigente")
    if con_senal:
        partes.append(f"{con_senal} con señal sin juzgar")
    return ("Hoy son " + " y ".join(partes)
            + ", y es el dato: el detector es estricto y la plataforma es joven.")


def _senales_recientes(dias=14):
    """Lo que el robot marcó en los últimos días, por país. Una señal no es una
    alerta: en la ficha se muestra como lo que es, materia prima."""
    salida = {}
    for archivo in sorted((RAIZ / "senales").glob("2*.json"))[-dias:]:
        registro = json.loads(archivo.read_text(encoding="utf-8"))
        for s in registro["senales"]:
            detalle = "; ".join(
                x.get("detalle") or f"valor {x.get('valor')} contra mediana {x.get('mediana')}"
                for x in s["senales"])
            salida.setdefault(s["iso3"], []).append(
                {"fecha": registro["fecha"], "eje": s["eje"], "detalle": detalle,
                 "familias": s["familias"]})
    for lista in salida.values():
        lista.sort(key=lambda x: x["fecha"], reverse=True)
    return salida


def _estado_fuentes():
    """Cuántas fuentes del padrón respondieron en la última verificación. Es la
    barra honesta: el lector tiene que poder ver si el tablero está mirando con
    todos los ojos o con la mitad."""
    f = RAIZ / "datos" / "verificacion.json"
    padron = json.loads((RAIZ / "redes.json").read_text(encoding="utf-8"))
    total = sum(len(padron.get(k, [])) for k in ("rss", "youtube", "telegram", "mastodon"))
    if not f.exists():
        return {"cifra": "—", "total": str(total), "fecha": "sin verificar todavía",
                "alerta": True}
    d = json.loads(f.read_text(encoding="utf-8"))
    return {"cifra": str(d["vivas"]), "total": str(d["revisadas"]),
            "fecha": d["fecha"],
            "alerta": d.get("con_problema", 0) > d.get("revisadas", 1) * 0.15}


def _ultima_corrida():
    senales = sorted((RAIZ / "senales").glob("2*.json"))
    return senales[-1].stem if senales else "sin corridas"


def _serie(senal, iso3, hasta, dias=30):
    """Los últimos 30 días de una serie, con los huecos en cero: la serie es
    diaria y un día sin dato es un día sin novedad."""
    archivo = SERIES / f"{senal}.csv"
    if not archivo.exists():
        return []
    desde = hasta - timedelta(days=dias)
    valores = {}
    with archivo.open(encoding="utf-8") as fh:
        for fila in csv.DictReader(fh):
            if fila.get("iso3") != iso3:
                continue
            try:
                d = date.fromisoformat(fila["fecha"])
            except (ValueError, KeyError):
                continue
            if desde <= d <= hasta:
                valores[d] = float(fila["valor"] or 0)
    return [valores.get(desde + timedelta(days=k), 0.0) for k in range(dias + 1)]


def _escapar(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _slug(nombre):
    base = unicodedata.normalize("NFD", nombre).encode("ascii", "ignore").decode()
    return base.lower().replace(" ", "-")


# --------------------------------------------------------------------------
# 1 · La chispa: la serie que disparó la alerta, con su umbral
# --------------------------------------------------------------------------

def _banda_real(valor):
    """¿Lo que escribió este analista es una banda de Kent, o es una negativa?

    Un analista ciego puede **no proponer** un hecho, y lo dice dejando la banda
    vacía o escribiendo una frase. Distinguir las dos cosas es lo que permite que
    el titular diga si el panel propuso algo o se negó.
    """
    s = " ".join(str(valor or "").split()).strip().lower().rstrip(".")
    if "(" in s:
        s = s.split("(")[0].strip()
    return s if s in BANDAS else None


def _propuestas_del_panel(a):
    """Lo que cada analista ciego propuso anunciar, cuando propuso algo.

    Devuelve [(quién, banda, hecho)], en el orden en que leyeron.
    """
    salida = []
    panel = a.get("panel") or {}
    for quien in ("indicadores", "contexto"):
        lec = panel.get(quien) or {}
        banda = _banda_real(lec.get("probabilidad"))
        hecho = str(lec.get("hecho_anunciado") or "").strip()
        if banda and hecho and not hecho.startswith(FALTA):
            salida.append((quien, banda, hecho))
    return salida


def _titular_sin_juicio(a):
    """El titular de una descartada a la que nunca se le escribió un juicio.

    **Por qué existe.** Hasta el 13/10/2026 el tablero publicaba «Borrador: el
    juicio todavía no está escrito» en esos casos. Cierto, y nada más: el lector
    no podía saber qué se había descartado. Lo que falta no es el juicio —no
    haberlo adoptado fue la decisión— sino **decir por qué no lo hay**, y son dos
    motivos distintos y los dos legítimos:
    el panel propuso hechos y la Oficina no tomó ninguno, o un analista ciego no
    encontró hecho publicable y la regla de la casa frena la alerta ahí.
    """
    propuestas = _propuestas_del_panel(a)
    if a.get("panel_sin_hecho"):
        return ("Sin juicio: un analista ciego no encontró hecho publicable, y la casa "
                "frena la alerta cuando eso pasa.")
    if len(propuestas) >= 2 and propuestas[0][2] != propuestas[1][2]:
        return ("Sin juicio: el panel propuso dos hechos distintos y la Oficina no adoptó "
                "ninguno.")
    if propuestas:
        return "Sin juicio: el panel propuso un hecho y la Oficina no lo adoptó."
    return "Sin juicio: el panel no propuso ningún hecho."


def _bloque_propuestas(a):
    """Lo que el panel había puesto sobre la mesa, para que el titular no quede solo.

    Sólo se dibuja en una descartada sin juicio: en una alerta viva el juicio ya
    dice lo que hay que decir, y en una descartada con juicio también.
    """
    if a.get("estado") != "descartada" or not str(
            (a.get("juicio") or {}).get("hecho_anunciado", "")).startswith(FALTA):
        return ""
    propuestas = _propuestas_del_panel(a)
    if not propuestas:
        return ""
    filas = "".join(
        f'<li><b>{_escapar(quien)}</b> — {_escapar(banda)}: {_negritas(hecho)}</li>'
        for quien, banda, hecho in propuestas)
    return (f'<div class="propuestas" role="note"><p><b>Lo que el panel había propuesto '
            f'anunciar, y no se publicó.</b> Se muestra porque la pregunta que se estaba '
            f'haciendo es parte del registro, igual que el motivo por el que no salió.</p>'
            f'<ul>{filas}</ul></div>')


def _aviso_descarte(a):
    """Lo que se le dice al lector cuando una alerta fue descartada.

    **Por qué hizo falta.** El motivo del descarte se registraba entero en el
    expediente y **no se mostraba en ninguna parte**: la página de una alerta
    descartada se leía igual que la de una viva, con un «descartada» chico al
    lado del país. La dirección lo leyó así el 2/10/2026 y preguntó por qué
    Haití no figuraba activa en el tablero —y tenía razón en preguntar, porque
    la página no decía lo que había pasado—.

    Una alerta descartada **no es un error que se esconde**: es el método
    funcionando. Se muestra con su motivo, firmada y fechada.
    """
    d = a.get("descarte") or {}
    if a.get("estado") != "descartada":
        return ""
    # «La descartó dirección el 2027-01-01» es lo que salía, y son dos cosas
    # mal dichas en una línea de once palabras. El expediente guarda `por` como
    # «dirección» porque ahí es una etiqueta, y la fecha en AAAA-MM-DD porque
    # ahí ordena; ninguna de las dos formas es castellano para un lector. La
    # casa ya tiene la regla escrita quince pantallas más abajo: una fecha que
    # lee una persona va en palabras. Acá además lleva el año, porque los
    # descartes publicados el 1/1/2027 van de septiembre de 2026 en adelante y
    # «20 de septiembre» a secas no dice de cuál.
    quien = _escapar(d.get("por", "la dirección"))
    if quien in ("dirección", "direccion"):
        quien = "la dirección"
    cuando = d.get("fecha", "")
    en_palabras = _en_palabras(cuando)
    if en_palabras != str(cuando):          # se entendió la fecha: lleva el año
        en_palabras = f"{en_palabras} de {str(cuando)[:4]}"
    cuando = _escapar(en_palabras)
    # **ACÁ VA `para_el_lector`, Y NUNCA `motivo`.** Hasta el 4/12/2026 esta
    # línea mostraba `motivo`: el texto interno entero, unos 2.500 caracteres
    # escritos para la casa. La dirección lo leyó publicado y sacó las
    # descartadas del sitio. El 1/1/2027 ordenó mostrarlas de nuevo, y lo que
    # vuelve no es aquello: vuelven dos o tres oraciones escritas para quien
    # lee. El motivo interno se queda en el expediente, donde aprende el
    # aprendiz, y no sale a la página ni como respaldo: si `para_el_lector`
    # está vacío la alerta ni siquiera llega hasta acá, porque `_publicable`
    # la dejó adentro.
    #
    # Se marca como cita porque es prosa que narra un hecho, y a veces el hecho
    # ES que otro archivo quedó con la palabra de andamio: así el lector la lee
    # como lo que es y el control no la confunde con un marcador olvidado.
    motivo = _citas_literales(_negritas(d.get("para_el_lector", "")))
    return ('<div class="descarte" role="note">'
            '<b>Esta alerta no se publicó: fue descartada antes de salir.</b> '
            f'La descartó <b>{quien}</b>{f" el {cuando}" if cuando else ""}. '
            'Queda en el registro porque el disenso que la frenó es parte del '
            'método, no un borrador que convenga borrar.'
            + (f'<p>{motivo}</p>' if motivo else "") + '</div>')


def _dia_mes(iso):
    """«2026-10-02» a «2 oct». Si no se entiende, se devuelve tal cual."""
    try:
        f = date.fromisoformat(str(iso)[:10])
    except (TypeError, ValueError):
        return str(iso or "")
    return f"{f.day} {MESES_CORTOS[f.month - 1]}"


MESES_CORTOS = ("ene", "feb", "mar", "abr", "may", "jun",
                "jul", "ago", "sep", "oct", "nov", "dic")


def _figura(valores, mediana=None, desde=None, hasta=None, vivo=False,
            alto=48, unidad=""):
    """La serie con su escala, que es lo que la vuelve legible.

    **Por qué hizo falta.** Hasta el 2/10/2026 la figura era una línea sin un
    solo número: decía «la línea punteada marca la mediana de Haití» y no decía
    cuánto vale esa mediana, ni cuál es el máximo, ni qué días cubre. La
    dirección preguntó dónde estaban los ejes, y tenía razón: **una figura que
    no se puede leer es un adorno**, por más que los datos de atrás sean ciertos.

    **La escala va en HTML y no adentro del SVG.** El dibujo se estira con
    `preserveAspectRatio="none"` para ocupar su caja, y un `<text>` adentro se
    estiraría con él y saldría deformado. Afuera queda nítido y se adapta.
    """
    svg = _chispa(valores, mediana, alto=alto, vivo=vivo)
    if not svg:
        return ""
    tope = max(valores)
    med = ""
    if mediana is not None:
        # La mediana se rotula a la altura de su propia línea, para que el
        # número y la línea punteada se lean como una sola cosa.
        alto_rel = 1 - (min(float(mediana), tope) / tope if tope else 0)
        med = (f'<span class="rot-mediana" style="--y:{alto_rel * 100:.1f}%">'
               f'mediana {float(mediana):.0f}</span>')
    fechas = ""
    if desde or hasta:
        fechas = (f'<div class="eje-x"><span>{_escapar(_dia_mes(desde))}</span>'
                  f'<span>{_escapar(_dia_mes(hasta))}</span></div>')
    return (f'<div class="serie">'
            f'<div class="eje-y"><span>{tope:.0f}</span>'
            f'<span class="unidad">{_escapar(unidad)}</span><span>0</span></div>'
            f'<div class="trama">{svg}{med}</div>'
            f'{fechas}</div>')


def _respuesta_en_prosa(r):
    """La respuesta de la Oficina al disenso, en prosa, sea cual sea su forma.

    **Por qué existe.** La regla 14 manda que la Oficina conteste **objeción por
    objeción**, y eso no es un párrafo: desde el 22/10/2026 el campo
    `respuesta_de_la_oficina` es un objeto con la lista de pares. Dos lugares de
    este archivo y uno de `alerta.py` lo pegaban como si fuera texto, y el
    tablero se cayó al construirse con `expected string or bytes-like object`.

    **La lección, que costó dos caídas el mismo día:** al cambiarle la forma a un
    campo del expediente hay que buscar **todos** sus consumidores. Se arregló
    `alerta.py` sin buscar los demás, y el defecto reapareció una hora después en
    otro archivo.

    De la forma estructurada se toma el resultado y la banda que quedó, que es lo
    que el lector necesita de un resumen: qué contestó la casa y en qué terminó.
    El detalle objeción por objeción vive en la tarjeta del expediente, que es
    donde se puede cotejar.
    """
    if not r:
        return ""
    if isinstance(r, str):
        return r
    if isinstance(r, dict):
        partes = [r.get("resultado") or "", r.get("banda_resultante") or ""]
        if not any(partes):
            pares = r.get("objecion_por_objecion") or []
            partes = [p.get("respuesta", "") for p in pares[:1]
                      if isinstance(p, dict)]
        return " ".join(p for p in partes if p)
    return str(r)


def _negritas(texto):
    """Escapa y convierte las **negritas** de Markdown en <b>.

    La Oficina escribe los fundamentos y los dictámenes con `**` porque así se
    redactan en el expediente. Si sólo se escapa, los asteriscos salen crudos a
    la página: medido el 2/10/2026 había diez en la alerta de Haití, incluido un
    «**más de 628.755 electores inscriptos**» a la vista del lector. Y si se
    convierte sin escapar primero, cualquier `<` del texto entraría como
    etiqueta. Se hace en ese orden, y por eso está en una sola función.
    """
    import re as _re
    t = _escapar(texto)
    # Las comillas invertidas también. El 22/10/2026 el control de marcas frenó
    # la publicación del sitio por veintiséis comillas crudas a la vista del
    # lector —`cut.org.co`, `redes_gobernabilidad`, `acled`—: la Oficina nombra
    # así las series y los dominios en todo el expediente, y la página las
    # escupía tal cual. El control tenía razón; lo que faltaba era convertirlas.
    # Se toman sólo las que vienen de a pares y en un renglón: una comilla
    # suelta queda cruda a propósito, para que el control la siga acusando.
    t = _re.sub(r"`([^`\n]+)`", r"<code>\1</code>", t)

    def _cursivas(x):
        # Un asterisco solo, que es como se escribe una palabra extranjera:
        # *inelegibilidade*. Va DESPUÉS de partir por `**`, porque si no las
        # negritas se comen sus propios asteriscos.
        return _re.sub(r"(?<![\w*])\*(?!\*)([^*\n]+?)\*(?!\*)", r"<i>\1</i>", x)

    partes = [_cursivas(p) for p in t.split("**")]
    return "".join(x if i % 2 == 0 else f"<b>{x}</b>" for i, x in enumerate(partes))


def _prosa(texto):
    """Las marcas de Markdown de BLOQUE, que `_negritas` no toca ni puede tocar.

    `_negritas` trabaja DENTRO de un renglón: negritas, cursivas, comillas
    invertidas. Un título de Markdown y una regla horizontal son marcas del
    renglón entero, y le pasan por al lado.

    **Apareció el 1/1/2027, publicando las descartadas.** Los fundamentos de
    Haití del 10/11 y de Belice del 11/11 traen cada uno un `---` y un
    `## La elección de la Oficina`, porque la Oficina redacta el expediente en
    Markdown. Mientras esas dos alertas estuvieron fuera del sitio nadie los
    vio; el día que entraron, el control de marcas frenó la publicación con
    cincuenta y dos marcas crudas en la portada. El control tenía razón: lo que
    faltaba era convertirlas.

    **Devuelve texto, no HTML**, a propósito: un título vuelve como `**título**`
    y lo convierte `_negritas` después. Así la conversión sigue pasando por un
    solo lugar y `_prosa` no tiene que saber escapar nada.

    Una regla horizontal se descarta entera. No es texto: es un separador que en
    una página ya lo dan el espacio y los párrafos.
    """
    salida = []
    for x in str(texto or "").split(chr(10)):
        y = x.strip()
        if len(y) >= 3 and set(y) <= set("-*_"):
            continue                      # regla horizontal: separador, no texto
        titulo = re.match(r"^#{1,6}\s+(.+?)\s*#*$", y)
        if titulo:
            y = "**" + titulo.group(1) + "**"
        salida.append(y)
    return chr(10).join(salida)


def _chispa(valores, mediana=None, ancho=250, alto=48, vivo=False):
    """La serie dibujada. Si `vivo`, se traza sola al abrir la página.

    **Por qué se mueve, y qué puede moverse.** La dirección pidió el 2/10/2026
    que el tablero se vea «vivo, latiendo, que evoluciona». La regla que se
    impone la Oficina para cumplirlo sin faltar a la casa es una sola:

        **No se mueve nada que no sea un dato.**

    La línea se traza de izquierda a derecha porque eso **es** la serie: el
    tiempo pasando. El último punto late sólo mientras la alerta está vigente, y
    deja de latir cuando vence. La barra de plazo avanza hasta donde de verdad
    llegó. Nada de esto es adorno: cada movimiento representa algo medido, y si
    el dato no está, el movimiento no ocurre.

    Y se apaga entero con `prefers-reduced-motion`, donde la figura aparece ya
    dibujada. Una animación que no se puede desactivar es una animación que
    excluye gente.
    """
    if not valores or max(valores) <= 0:
        return ""
    margen, tope = 5, max(valores)
    paso = (ancho - 2 * margen) / max(len(valores) - 1, 1)
    alto_util = alto - 2 * margen

    def y(v):
        return margen + alto_util - (v / tope) * alto_util

    puntos = " ".join(f"{margen + i * paso:.1f},{y(v):.1f}" for i, v in enumerate(valores))
    # `preserveAspectRatio="none"` para que la figura ESTIRE hasta el ancho de su
    # caja en vez de quedar centrada y chiquita. En la ficha de un Estado la caja
    # es tres veces más ancha que el dibujo, y sin esto la línea aparecía flotando
    # en el medio. Estirar una serie no la deforma: el eje horizontal es tiempo,
    # y el tiempo no tiene escala propia que respetar.
    partes = [f'<svg class="chispa" viewBox="0 0 {ancho} {alto}" role="img" '
              f'preserveAspectRatio="none" '
              f'aria-label="Los últimos {len(valores)} días de la serie">']
    if mediana is not None and tope > 0:
        yu = y(min(float(mediana), tope))
        partes.append(f'<line x1="{margen}" y1="{yu:.1f}" x2="{ancho - margen}" y2="{yu:.1f}" '
                      f'stroke="var(--acero)" stroke-width="1" stroke-dasharray="3 3"/>')
    # El largo del trazo se calcula acá y se escribe en el atributo: así la
    # línea se dibuja sola sin una línea de JavaScript, y la página sigue siendo
    # un archivo estático que funciona sin red y se imprime bien.
    xs = [margen + i * paso for i in range(len(valores))]
    ys = [y(v) for v in valores]
    largo = sum(((xs[i + 1] - xs[i]) ** 2 + (ys[i + 1] - ys[i]) ** 2) ** 0.5
                for i in range(len(valores) - 1)) or 1
    partes.append(f'<polyline class="trazo" points="{puntos}" fill="none" '
                  f'stroke="var(--violeta)" stroke-width="1.8" stroke-linejoin="round" '
                  f'stroke-linecap="round" stroke-dasharray="{largo:.0f}" '
                  f'style="--largo:{largo:.0f}"/>')
    partes.append(f'<circle class="punta{" late" if vivo else ""}" '
                  f'cx="{margen + (len(valores) - 1) * paso:.1f}" '
                  f'cy="{y(valores[-1]):.1f}" r="3.2" fill="var(--violeta)"/>')
    partes.append("</svg>")
    return "".join(partes)


# --------------------------------------------------------------------------
# 2 · La barra de plazo: cuánto le queda a la alerta
# --------------------------------------------------------------------------
def _plazo(a):
    j = a["juicio"]
    if a["estado"] == "vencida":
        valor = a["resultado"]["valor"]
        clase = {"ocurrio": "ocurrio", "no_ocurrio": "no-ocurrio",
                 "sin_evidencia": "sin-evidencia"}[valor]
        return (f'<div class="plazo"><div class="riel"><span class="lleno {clase}" '
                f'style="width:100%"></span></div>'
                f'<small>{_escapar(a["resultado"]["leyenda"])} · '
                f'cerrada el {a["resultado"]["cerrada"]}</small></div>')
    if a["estado"] != "publicada" or str(j.get("vence", "")).startswith(FALTA):
        return ""
    nace = date.fromisoformat(a.get("publicada", a["nace"]))
    vence = date.fromisoformat(j["vence"])
    total = max((vence - nace).days, 1)
    corridos = min(max((date.today() - nace).days, 0), total)
    quedan = (vence - date.today()).days
    # «Cerca» no es una impresión: es el último quinto del plazo o tres días,
    # lo que llegue antes. Sólo entonces la barra late, y late por eso.
    cerca = quedan <= max(total // 5, 3)
    # **Una alerta que pasó su fecha y nadie resolvió no dice «quedan -3 días».**
    # Eso es lo que imprimía hasta el 22/10/2026, y es lo peor de los dos
    # mundos: el número es absurdo y el lector igual la ve viva. Una plataforma
    # de alerta temprana que muestra como vigente algo que vencio hace tres días
    # no está mostrando una alerta: está mostrando información vieja. Se dice lo
    # que pasa, que es que la casa todavía no la resolvió.
    if quedan < 0:
        return ('<div class="plazo vencida"><div class="riel">'
                '<span class="lleno" style="--hasta:100%"></span></div>'
                f'<small><b>Venció hace {-quedan} '
                f'{"día" if -quedan == 1 else "días"}</b> · pendiente de '
                'resolución contra su criterio</small></div>')
    return (f'<div class="plazo{" cerca" if cerca else ""}"><div class="riel">'
            f'<span class="lleno avanza" style="--hasta:{corridos / total * 100:.0f}%">'
            f'</span></div>'
            f'<small>{corridos} de {total} días · '
            f'{"vence hoy" if quedan == 0 else f"quedan {quedan} días"}</small></div>')


# --------------------------------------------------------------------------
# 3 · El marcador por banda del léxico de Kent
# --------------------------------------------------------------------------
def _marcador(alertas):
    """El marcador, con la aritmética que exige un pronóstico y no una opinión.

    **Qué se mide.** Cada banda de Kent es un rango, y su punto medio es la
    probabilidad que la Oficina se compromete a sostener. Con eso se calcula el
    **Brier**: el promedio del cuadrado del error entre lo anunciado y lo que
    pasó. Cero es perfecto; **0,25 es el puntaje de quien dice siempre «mitad y
    mitad»**, y por eso es la vara con que se lo compara. Un marcador que sólo
    cuenta aciertos premia al que nunca se arriesga: anunciar «casi con certeza
    no» quince veces y acertar las quince no es mérito, es no haber dicho nada.

    **Qué NO se mide.** Las alertas que cerraron sin evidencia suficiente quedan
    **fuera del puntaje** y se cuentan aparte. Puntuarlas sería inventar un
    resultado que no hubo. Se muestran igual: un marcador que esconde sus
    indecidibles miente por omisión."""
    vencidas = [a for a in alertas if a["estado"] == "vencida"]
    puntuables = [a for a in vencidas
                  if a["resultado"]["valor"] in ("ocurrio", "no_ocurrio")
                  and a["juicio"]["probabilidad"] in PUNTO_MEDIO]
    sin_calificar = [a for a in vencidas if a["resultado"]["valor"] == "sin_evidencia"]
    if not puntuables:
        return {"de": 0, "ocurrieron": 0, "sin_calificar": len(sin_calificar),
                "brier": None, "leyenda": "", "bandas": []}
    pares = [(PUNTO_MEDIO[a["juicio"]["probabilidad"]],
              1.0 if a["resultado"]["valor"] == "ocurrio" else 0.0)
             for a in puntuables]
    brier = sum((p - o) ** 2 for p, o in pares) / len(pares)
    base = sum(o for _, o in pares) / len(pares)
    brier_base = sum((base - o) ** 2 for _, o in pares) / len(pares)
    bandas = []
    for banda in BANDAS:
        de_la_banda = [a for a in puntuables if a["juicio"]["probabilidad"] == banda]
        if not de_la_banda:
            continue
        ok = sum(1 for a in de_la_banda if a["resultado"]["valor"] == "ocurrio")
        bandas.append({"banda": banda, "de": len(de_la_banda), "ocurrieron": ok,
                       "anunciado": PUNTO_MEDIO[banda] * 100,
                       "observado": ok / len(de_la_banda) * 100})
    # **¿La comparación contra la frecuencia base significa algo todavía?**
    #
    # La frecuencia base se calcula **sobre la misma muestra que se puntúa**, y
    # con pocas alertas eso es degenerado. Apareció al resolver la primera, el
    # 9/10/2026: el hecho no había ocurrido, así que la frecuencia base era 0 y
    # acertaba perfecto —0,000—, y FEMÓNOE no podía empatarle **ni diciendo
    # «casi con certeza no»**. La página imprimía «peor que anunciar siempre la
    # frecuencia base»: aritméticamente cierto y **falso como afirmación**.
    #
    # La comparación recién dice algo cuando la muestra tiene de las dos cosas:
    # al menos un hecho que ocurrió y uno que no. Hasta entonces el número NO
    # se esconde —esconderlo sería mentir por omisión, que es justo lo que este
    # marcador no hace—: se publica el Brier y se declara que la comparación
    # todavía no es posible, y por qué.
    ocurrieron = sum(1 for _, o in pares if o)
    comparable = 0 < ocurrieron < len(pares)
    m = CONF.get("marcador", {})
    return {"de": len(puntuables),
            "ocurrieron": ocurrieron,
            "sin_calificar": len(sin_calificar),
            "comparable": comparable,
            "brier": brier, "brier_base": brier_base,
            "leyenda": m.get("leyenda", "en calibración") if len(puntuables) < 20 else "",
            "bandas": bandas}


def _hechos_acreditados():
    """Lo que ocurrio y consta, publicado sin juicio de esta casa.

    VA DESPUES DE LAS ALERTAS Y SE VE DISTINTO, a proposito. Una alerta es lo
    que la casa ANUNCIA y donde se juega su marcador; un hecho acreditado es lo
    que OCURRIO. Mezclarlos seria vender como pronostico algo que no lo es, y al
    reves, esconder un corte de internet real entre pronosticos.

    Sale en tiempo real y sin que nadie lo lea porque NO HAY JUICIO QUE LEER:
    son recuentos de instrumentos independientes. La familia `oficial` —que
    depende de interpretar un titular— no entra aca y espera lectura.
    """
    import json as _json
    from datetime import date as _date
    carpeta = RAIZ / "hechos"
    if not carpeta.exists():
        return ""
    hoy = _date.today()
    vivos = []
    for f in sorted(carpeta.glob("*.json"), reverse=True):
        try:
            h = _json.loads(f.read_text(encoding="utf-8"))
            if (hoy - _date.fromisoformat(h["fecha"])).days <= 7:
                vivos.append(h)
        except (OSError, ValueError, KeyError):
            continue
    if not vivos:
        return ""
    filas = []
    for h in vivos:
        filas.append(
            f'<li class="hecho"><span class="hecho-fecha">{h["fecha"]}</span> '
            f'<b>{h.get("pais") or h["iso3"]}</b> · {h.get("clase","")}'
            f'<span class="hecho-det">{_negritas(h.get("detalle",""))}</span></li>')
    return ('<h2 id="hechos" class="revela">Hechos acreditados</h2>'
            '<p class="hechos-nota"><b>Esto no son alertas y no anuncian nada.</b> '
            'Son hechos ocurridos en los ultimos siete dias, medidos por instrumentos '
            'independientes y publicados sin juicio de esta casa. No llevan probabilidad '
            'ni plazo porque no hay nada que predecir, y por eso salen en el momento en '
            'que se miden.</p>'
            '<ul class="hechos">' + "".join(filas) + '</ul>')


def _bandas(alertas):
    """El marcador dibujado. Vacío también se muestra: arranca en cero y se
    llena en público, y eso es parte de lo que se promete."""
    m = _marcador(alertas)
    vence = _proxima_en_vencer(alertas)
    if not m["de"]:
        aviso = (f"La primera vence el <b>{vence}</b>." if vence
                 else "Todavía no hay ninguna alerta publicada.")
        return ('<div class="marcador vacio-honesto">'
                '<p class="arranca"><b>El marcador arranca en cero y se llena en '
                f'público.</b> {aviso} Cada alerta que vence se resuelve contra el '
                'criterio que se fijó al nacer, antes de saber el resultado, y el '
                'número que salga queda acá: acierte o no.</p>'
                '<p class="como">Se puntúa con el <b>Brier</b>, el promedio del '
                'cuadrado del error entre lo anunciado y lo ocurrido. Cero es '
                'perfecto y <b>0,25 es el puntaje de quien dice siempre «mitad y '
                'mitad»</b>. Contar aciertos sin más premiaría a quien nunca se '
                'arriesga.</p>'
                + _rieles_vacios() + '</div>')
    if m["comparable"]:
        comparacion = ("mejor que" if m["brier"] < m["brier_base"] else
                       "igual que" if abs(m["brier"] - m["brier_base"]) < 1e-9
                       else "peor que")
        contra = (f'{comparacion} anunciar siempre la frecuencia base '
                  f'({m["brier_base"]:.3f})')
    else:
        # Todas las alertas puntuadas cayeron del mismo lado. Ver el comentario
        # en `_marcador`: acá la frecuencia base no es un rival, es el mismo
        # dato mirándose al espejo.
        falta = "uno cuyo hecho ocurra" if not m["ocurrieron"] else "uno cuyo hecho no ocurra"
        contra = ('todavía sin comparar contra la frecuencia base: las alertas '
                  f'puntuadas cayeron todas del mismo lado y falta {falta}')
    filas = "".join(
        f'<li><span class="banda">{b["banda"]}</span>'
        f'<span class="riel">'
        f'<span class="lleno ocurrio" style="width:{b["observado"]:.0f}%"></span>'
        f'<span class="anuncio" style="left:{b["anunciado"]:.0f}%" '
        f'title="anunciado: {b["anunciado"]:.0f} %"></span></span>'
        f'<span class="cuenta">{b["ocurrieron"]} de {b["de"]} · '
        f'anunciado {b["anunciado"]:.0f} %, ocurrió {b["observado"]:.0f} %</span></li>'
        for b in m["bandas"])
    extra = (f'<p class="aparte">{m["sin_calificar"]} alerta'
             f'{"s" if m["sin_calificar"] != 1 else ""} cerró sin evidencia '
             'suficiente y queda <b>fuera del puntaje</b>: puntuarla sería '
             'inventar un resultado que no hubo.</p>') if m["sin_calificar"] else ""
    return ('<div class="marcador">'
            f'<div class="brier"><span class="rotulo">Brier</span>'
            f'<span class="cifra">{m["brier"]:.3f}</span>'
            f'<span class="nota">{contra} · {m["de"]} alerta'
            f'{"s" if m["de"] != 1 else ""} puntuada'
            f'{"s" if m["de"] != 1 else ""}'
            + (f' · <i>{m["leyenda"]}</i>' if m["leyenda"] else "") + '</span></div>'
            f'<ul class="bandas">{filas}</ul>'
            '<p class="como">La barra marca lo que ocurrió; el filete, lo que se '
            'había anunciado. Cuanto más cerca, mejor calibrado el juicio.</p>'
            + extra + '</div>')


def _rieles_vacios():
    """Las siete bandas dibujadas vacías. El lector ve la vara antes de que
    haya nada que medir, que es la única forma de que la vara no se acomode
    después a los resultados."""
    return '<ul class="bandas vacias">' + "".join(
        f'<li><span class="banda">{b}</span>'
        f'<span class="riel"><span class="anuncio" '
        f'style="left:{PUNTO_MEDIO[b] * 100:.0f}%"></span></span>'
        f'<span class="cuenta">anunciado {PUNTO_MEDIO[b] * 100:.0f} % · sin casos</span>'
        f'</li>' for b in BANDAS if b in PUNTO_MEDIO) + "</ul>"


# La casa escribe en castellano rioplatense: una fecha que lee una persona va
# en palabras. El formato AAAA-MM-DD queda para los registros, donde ordena.
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _en_palabras(iso):
    """«2026-10-09» a «9 de octubre». Si no se entiende, se devuelve tal cual:
    inventar una fecha legible a partir de una ilegible sería peor."""
    try:
        f = date.fromisoformat(str(iso)[:10])
    except (TypeError, ValueError):
        return str(iso)
    return f"{f.day} de {MESES[f.month - 1]}"


def _proxima_en_vencer(alertas):
    fechas = sorted(a["juicio"].get("vence") for a in alertas
                    if a["estado"] == "publicada" and a["juicio"].get("vence"))
    return fechas[0] if fechas else ""


# --------------------------------------------------------------------------
# 4 · El mapa de la región
# --------------------------------------------------------------------------
def _proyectar(lon, lat, caja, ancho, alto):
    x0, y0, x1, y1 = caja
    return ((lon - x0) / (x1 - x0) * ancho, (y1 - lat) / (y1 - y0) * alto)


def _anillos(geometria):
    if geometria["type"] == "Polygon":
        return [geometria["coordinates"][0]]
    return [poligono[0] for poligono in geometria["coordinates"]]


def _mapa(con_alerta, zonas_vivas=None, con_senal=None):
    """Contornos de Natural Earth 1:50 m (dominio público), la misma copia que
    usa SIWA, traída al depósito de FEMÓNOE. Se dibuja acá, al generar la
    página: el navegador no descarga ni calcula nada.

    **Las Islas Malvinas van en la Argentina.** La Fundación tiene sede en la
    Argentina y sigue la posición argentina; el contorno no se dibuja a mano, sale
    de la misma fuente que los otros 33. Ningún mapa es neutral en un territorio
    en disputa —dibujarlo de un lado, del otro, u omitirlo son tres posiciones—,
    así que la que toma este queda escrita al pie de la página.

    A esta escala, un Estado del Caribe oriental mide dos píxeles. Cuando el
    contorno no llega a verse se le agrega una marca redonda en su centro: es un
    señalador, no una geometría inventada."""
    if not GEO.exists():
        return '<p class="vacio">Faltan los contornos del mapa.</p>'
    datos = json.loads(GEO.read_text(encoding="utf-8"))
    caja, ancho, alto = (-118.0, -56.0, -34.0, 33.0), 420, 560
    piezas, centros = [], {}
    for f in datos["features"]:
        iso = f["properties"].get("iso")
        nombre = f["properties"].get("pais", iso)
        trazos, xs, ys = [], [], []
        for anillo in _anillos(f["geometry"]):
            # Se redondea a dos decimales —un kilómetro— y se quitan los puntos
            # repetidos: el mapa es de lectura, no de medición.
            puntos, previo = [], None
            for lon, lat in anillo:
                punto = _proyectar(round(lon, 2), round(lat, 2), caja, ancho, alto)
                punto = (round(punto[0], 1), round(punto[1], 1))
                if punto != previo:
                    puntos.append(punto)
                    previo = punto
            if len(puntos) < 4:
                continue
            trazos.append("M" + "L".join(f"{x},{y}" for x, y in puntos) + "Z")
            xs += [x for x, _ in puntos]
            ys += [y for _, y in puntos]
        if not trazos:
            continue
        centros[iso] = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        clase = "pais viva" if iso in con_alerta else "pais"
        marca = ""
        if max(max(xs) - min(xs), max(ys) - min(ys)) < 7:
            marca = (f'<circle class="marca" cx="{(min(xs) + max(xs)) / 2:.1f}" '
                     f'cy="{(min(ys) + max(ys)) / 2:.1f}" r="3.4"/>')
        piezas.append(f'<a href="#pais-{iso}" class="{clase}" data-iso="{iso}">'
                      f'<title>{_escapar(nombre)}</title>'
                      f'<path d="{"".join(trazos)}"/>{marca}</a>')
    piezas.append(_zonas_en_mapa(centros, zonas_vivas or set()))

    # EL PULSO SOBRE EL MAPA. Una onda que se abre desde el centro de cada
    # Estado con alerta vigente, y sólo de ésos: es el mismo latido del mosaico
    # y del punto de la figura, dicho sobre la geografía. Las ondas salen
    # escalonadas —cada Estado entra un poco después que el anterior— porque
    # todas a la vez no se leen como varios focos sino como un parpadeo.
    #
    # Va al final, encima de los contornos, para que no lo tape ningún país.
    #
    # DOS NIVELES, porque «novedad» no es una sola cosa. El foco lleno marca al
    # Estado con **alerta vigente**: la casa anunció algo y se juega el
    # resultado. El foco tenue marca al Estado donde **una señal pasó el umbral
    # en los últimos catorce días y todavía no hay alerta**: la máquina vio algo
    # y nadie lo juzgó aún. Son estados distintos del mismo proceso y el mapa no
    # los puede decir con el mismo gesto, porque significan cosas distintas.
    ondas = []
    for n, iso in enumerate(sorted((con_senal or set()) - set(con_alerta))):
        if iso not in centros:
            continue
        cx, cy = centros[iso]
        ondas.append(
            f'<g class="foco tenue" style="--retraso:{n * 0.55:.2f}s" aria-hidden="true">'
            f'<circle class="onda" cx="{cx:.1f}" cy="{cy:.1f}" r="4"/>'
            f'<circle class="nucleo" cx="{cx:.1f}" cy="{cy:.1f}" r="1.8"/>'
            f'</g>')
    for n, iso in enumerate(sorted(con_alerta)):
        if iso not in centros:
            continue
        cx, cy = centros[iso]
        ondas.append(
            f'<g class="foco" style="--retraso:{n * 0.85:.2f}s" aria-hidden="true">'
            f'<circle class="onda" cx="{cx:.1f}" cy="{cy:.1f}" r="4"/>'
            f'<circle class="onda tarde" cx="{cx:.1f}" cy="{cy:.1f}" r="4"/>'
            f'<circle class="nucleo" cx="{cx:.1f}" cy="{cy:.1f}" r="2.6"/>'
            f'</g>')
    if ondas:
        piezas.append('<g class="focos">' + "".join(ondas) + "</g>")
    return (f'<svg id="mapa-alc" class="mapa" viewBox="0 0 {ancho} {alto}" role="img" '
            f'aria-label="Mapa de los 33 Estados y sus zonas transfronterizas">'
            f'{"".join(piezas)}</svg>')


def _zonas_en_mapa(centros, vivas):
    """Las zonas, dibujadas como lo que son: una relación entre Estados.

    **Por qué no se dibujan como polígonos.** No tenemos la geometría de una
    zona transfronteriza, y trazarla a mano sería inventar un límite donde la
    casa no tiene fuente. Lo que sí es verdadero es que la zona **une** a dos o
    tres Estados, así que se dibuja eso: un nodo en el punto medio de sus
    Estados y una línea a cada uno.

    El nodo no es «el lugar exacto de la zona»: es el centro de los Estados que
    la componen, calculado del mismo mapa. Queda declarado al pie."""
    piezas = []
    for z in _zonas.zonas():
        puntos = [centros[i] for i in z["estados"] if i in centros]
        if len(puntos) < 2:
            continue
        cx = sum(p[0] for p in puntos) / len(puntos)
        cy = sum(p[1] for p in puntos) / len(puntos)
        viva = z["codigo"] in vivas
        radios = "".join(f'<line x1="{cx:.1f}" y1="{cy:.1f}" '
                         f'x2="{px:.1f}" y2="{py:.1f}"/>' for px, py in puntos)
        piezas.append(
            f'<g class="zona{" viva" if viva else ""}" data-zona="{z["codigo"]}">'
            f'<title>{_escapar(z["nombre"])} · {" + ".join(z["estados"])}</title>'
            f'{radios}<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{4.6 if viva else 3.4}"/>'
            f'</g>')
    return f'<g class="zonas-capa">{"".join(piezas)}</g>' if piezas else ""


# --------------------------------------------------------------------------
# El mosaico y las alertas
# --------------------------------------------------------------------------
# El nombre humano de cada señal. Al pie de cada figura se mostraba el nombre
# del archivo —`eventos_violencia`, con guion bajo y todo—, que es el nombre de
# una variable y no significa nada fuera del código. La procedencia no se
# esconde: el nombre técnico queda en el `title`, que es donde sirve.
NOMBRE_SENAL = {
    "eventos_protesta": "hechos de protesta registrados",
    "eventos_violencia": "hechos de violencia registrados",
    "ooni_confirmados": "bloqueos de sitios confirmados",
    "ooni_tasa": "tasa de bloqueos confirmados",
    "ooni_panel": "bloqueos sobre el panel fijo de sitios",
    "ioda_alertas": "alertas de conectividad",
    "ioda_corte": "cortes de conectividad",
    "ooni_bloqueo": "bloqueos de sitios",
    "cloudflare_cortes": "cortes de tráfico",
    "cloudflare_deliberados": "cortes de tráfico deliberados",
    "redes_gobernabilidad": "menciones en redes sobre gobernabilidad",
    "redes_seguridad": "menciones en redes sobre seguridad",
    "redes_informativo": "menciones en redes sobre el entorno informativo",
    "redes_coordinado": "grupos de fuentes repitiendo el mismo texto",
    "acled_protesta": "protestas registradas por ACLED",
    "acled_violencia": "hechos de violencia registrados por ACLED",
    "acled_muertes": "muertes registradas por ACLED",
    "acled_hecho_grave": "hechos graves registrados por ACLED",
    "vigia_organismo": "publicaciones de la autoridad electoral",
}


def _nombre_senal(clave):
    """El nombre legible de una señal. Si no está en la tabla, se devuelve la
    clave con los guiones bajos cambiados por espacios: queda feo, pero nunca
    queda vacío ni inventado."""
    return NOMBRE_SENAL.get(clave, str(clave).replace("_", " "))


def _celda(p, suyas, orden=0):
    ejes = {a["eje"] for a in suyas if a["estado"] in ("publicada", "curada")}
    naranja = any(a["estado"] == "vencida" and a["resultado"]["valor"] == "sin_evidencia"
                  for a in suyas)
    luces = "".join(
        f'<span class="eje{" viva late" if nombre in ejes else ""}" title="{nombre}">{sigla}</span>'
        for nombre, sigla in EJES)
    aviso = ('<span class="naranja" title="alerta vencida sin evidencia suficiente '
             'para calificar"></span>') if naranja else ""
    return (f'<article class="celda entra{" viva" if ejes else ""}" '
            f'id="pais-{p["iso3"]}" style="--orden:{orden}" '
            f'data-iso="{p["iso3"]}" tabindex="0" role="button" '
            f'aria-label="Abrir la ficha de {_escapar(p["nombre"])}">'
            f'<img src="banderas/{p["iso3"]}.png" alt="" width="30" height="22" loading="lazy">'
            f'<div class="quien"><b>{_escapar(p["nombre"])}</b>'
            f'<small>{p["iso3"]} · {_escapar(p["bloque"])}</small></div>'
            f'<div class="luces">{luces}{aviso}</div></article>')


# El punto medio de cada rango de `doctrina/lexico.md` §1. Es la probabilidad
# que la Oficina se compromete a sostener cuando usa esa banda, y la que se
# puntúa. La doctrina prohíbe escribir 0 % y 100 %, así que ninguna llega ahí.
PUNTO_MEDIO = {
    "casi con certeza no": 0.03, "muy improbable": 0.125, "improbable": 0.30,
    "posibilidades parejas": 0.50, "probable": 0.70, "muy probable": 0.875,
    "casi con certeza": 0.97,
}

ESCALA = ["casi con certeza no", "muy improbable", "improbable", "posibilidades parejas",
          "probable", "muy probable", "casi con certeza"]
CORTOS = ["casi seguro que no", "muy improbable", "improbable", "parejas",
          "probable", "muy probable", "casi seguro"]


def _banda(elegida):
    """La escala de Kent entera, con el juicio marcado. Se ve la vara, no sólo el
    resultado: es lo contrario de un número que finge precisión."""
    if elegida not in ESCALA:
        return ""
    i = ESCALA.index(elegida)
    celdas = "".join(
        f'<span class="paso{" aqui" if n == i else ""}" title="{ESCALA[n]}">'
        f'{CORTOS[n] if n == i else ""}</span>' for n in range(len(ESCALA)))
    return (f'<div class="kent" role="img" aria-label="Probabilidad: {elegida}">'
            f'<small>menos probable</small>{celdas}<small>más probable</small></div>')



def _zona_celda(z, suyas, orden=0):
    """Una zona en la grilla. Lleva las banderas de sus Estados, porque lo
    primero que hay que entender de una zona es a quiénes cruza."""
    ejes = {a["eje"] for a in suyas if a["estado"] in ("publicada", "curada")}
    luces = "".join(
        f'<span class="eje{" viva late" if nombre in ejes else ""}" title="{nombre}">{sigla}</span>'
        for nombre, sigla in EJES)
    banderas = "".join(
        f'<img src="banderas/{iso}.png" alt="{iso}" width="22" height="16" loading="lazy">'
        for iso in z["estados"])
    # Era un <article> con tabindex y un `data-zona` que **ningún programa leía**:
    # se podía enfocar y tocar, y no pasaba nada. El mismo defecto del sello que
    # parecía botón, y que la dirección ya había señalado el 2/10/2026. Ahora es
    # un botón y abre su ficha, igual que un Estado.
    return (f'<button type="button" class="celda zona entra{" viva" if ejes else ""}" '
            f'data-zona="{z["codigo"]}" style="--orden:{orden}" '
            f'aria-label="Abrir la ficha de {_escapar(z["nombre"])}">'
            f'<div class="banderas">{banderas}</div>'
            f'<div class="quien"><b>{_escapar(z["nombre"])}</b>'
            f'<small>{" · ".join(z["estados"])}</small></div>'
            f'<div class="luces">{luces}</div></button>')


def _zonas_seccion(por_pais):
    celdas = "".join(
        _zona_celda(z, por_pais.get(z["codigo"], []), n)
        for n, z in enumerate(_zonas.zonas()))
    # La cuenta sale de `zonas.json`, no de esta línea: escrita a mano, el día
    # que entre una zona la página seguiría diciendo diez. Es el defecto que la
    # dirección encontró el 29/12/2026 en el texto del método, al lado.
    return (f'<p class="referencia">{len(_zonas.zonas())} zonas que cruzan la '
            'frontera de dos o más '
            'Estados. Se miden <b>agregadas</b>: un hecho repartido entre tres países '
            'no pasa ningún umbral por separado y sí lo pasa junto, porque es un solo '
            'hecho. Para que cuente como zona, <b>ningún Estado puede aportar más de '
            'tres cuartos</b> del total: un hecho de frontera se ve de los dos lados. '
            'La frontera norte de México queda afuera porque su otro lado no está '
            'entre los 33: es un hueco declarado, no un olvido.</p>'
            f'<div class="mosaico zonas">{celdas}</div>')


# --- El dictamen: dos líneas en la página y el anexo completo aparte ---------
#
# **Qué cambió el 19/12/2026 y por qué.** La dirección preguntó si hacía falta
# poner el dictamen del décimo hombre en el tablero, y al mirarlo aparecieron
# dos cosas peores que una decisión de diseño.
#
# La primera: estas dos funciones leían `d["tesis"]`, un nombre que el encargo
# del décimo hombre **no pide desde que existe** —pide `tesis_contraria`—. De
# los doce expedientes con dictamen, cuatro traen sólo el nombre nuevo, así que
# el sitio publicaba «Sostiene que» y nada detrás. `alerta.py` se había
# arreglado el 9/12/2026; estos dos lugares no. Es, otra vez, la lección de
# `_respuesta_en_prosa`: **al cambiarle la forma a un campo hay que buscar todos
# sus consumidores**, y van cinco veces.
#
# La segunda: el enlace «Leer el dictamen» no llevaba al dictamen. Llevaba al
# mismo resumen recortado, un poco más largo. La evidencia, la tasa base, los
# defectos del criterio, lo que se perdería si la alerta no sale y la respuesta
# objeción por objeción —que la regla 14 manda contestar— **no se publicaban en
# ninguna parte**: vivían en el expediente y en el JSON.
#
# **Por qué el anexo se arma solo y no con campos escritos a mano.** Los doce
# dictámenes traen entre todos más de cuarenta claves distintas, porque cada
# puesto escribe su documento. Una lista escrita a mano publicaría unas pocas y
# callaría el resto, que es el mismo defecto que se está arreglando. El anexo
# recorre lo que el dictamen trae, **en el orden en que su autor lo escribió**,
# y sólo saltea lo administrativo. Un dictamen con una clave nueva se publica
# entero sin tocar este archivo.

_ADMIN = ("alerta", "id", "pieza", "puesto", "fecha_de_corte", "firma",
          "cuerpo_recuento_de_palabras")

_ROTULOS = {
    "tesis_contraria": "Tesis contraria",
    "tesis": "Tesis contraria",
    "veredicto": "Veredicto",
    "veredicto_desarrollado": "El veredicto, desarrollado",
    "evidencia": "Evidencia",
    "razones": "Razones",
    "defectos_del_criterio": "Defectos del criterio de resolución",
    "el_defecto_de_criterio": "Defecto del criterio de resolución",
    "el_defecto_que_queda_abierto": "El defecto que queda abierto",
    "tasa_base": "Tasa base",
    "probabilidad_alternativa": "La banda que propone en su lugar",
    "que_me_haria_cambiar": "Qué lo daría por refutado",
    "que_haria_falta_para_refutarte": "Qué haría falta para refutarlo",
    "que_haria_falta_para_convencerme": "Qué haría falta para convencerlo",
    "que_se_pierde_si_no_sale": "Qué se pierde si la alerta no sale",
    "si_se_publica_igual": "Si se publica igual",
    "vacios_declarados": "Vacíos que declara",
    "lo_que_no_se_hallo": "Lo que no se halló",
    "lo_que_se_concede_a_la_oficina": "Lo que le concede a la Oficina",
    "lo_que_se_concede_al_panel": "Lo que le concede al panel",
    "objeciones": "Objeciones",
    "objeciones_al_proceso": "Objeciones al proceso",
    "impugnacion_de_la_eleccion_del_hecho": "Impugna la elección del hecho anunciado",
    "donde_esta_el_primer_disenso": "Dónde está el primer disenso",
    "cambios_exigidos": "Cambios que exige",
    "recomendacion": "Recomendación",
    "motivo_de_la_recomendacion": "Motivo de la recomendación",
    "decision_en_una_linea": "La decisión, en una línea",
    "posicion_final": "Posición final",
    "confianza_de_esta_posicion": "Confianza de esta posición",
    "cuanto_pesa_el_cierre_del_periodo": "Cuánto pesa el cierre del período",
    "nota_de_rotulo": "Nota de rótulo",
    "nota_sobre_el_veredicto": "Nota sobre el veredicto",
    "nota_sobre_el_signo_del_disenso": "Nota sobre el signo del disenso",
    "resultado": "Resultado",
    "banda_resultante": "La banda que quedó",
    "lo_que_la_oficina_destaca": "Lo que la Oficina destaca",
    "objecion": "Objeción",
    "respuesta": "Respuesta de la Oficina",
    "a_favor_de_la_tesis_contraria": "A favor de la tesis contraria",
    "evidencia_que_corre_contra_esta_posicion_y_se_declara_igual":
        "Evidencia que corre en contra de esta posición, y se declara igual",
}


def _rotulo(clave):
    """El nombre de un campo, legible. El que no tiene rótulo propio igual sale."""
    if clave in _ROTULOS:
        return _ROTULOS[clave]
    return clave.replace("_", " ").capitalize()


def _valor_en_html(v, nivel=0):
    """Un valor del dictamen en HTML, sea texto, lista o estructura.

    No supone la forma: `evidencia` llega como texto en unos dictámenes, como
    lista en otros y como objeto en otros. Suponer una sola es lo que volteó el
    guardado dos veces en octubre.
    """
    if v is None or v == "" or v == [] or v == {}:
        return ""
    if isinstance(v, dict):
        partes = []
        for k, x in v.items():
            cuerpo = _valor_en_html(x, nivel + 1)
            if cuerpo:
                partes.append(f"<dt>{_escapar(_rotulo(k))}</dt><dd>{cuerpo}</dd>")
        return f"<dl>{''.join(partes)}</dl>" if partes else ""
    if isinstance(v, (list, tuple)):
        partes = [_valor_en_html(x, nivel + 1) for x in v]
        partes = [x for x in partes if x]
        return f"<ul>{''.join(f'<li>{x}</li>' for x in partes)}</ul>" if partes else ""
    if isinstance(v, bool):
        return "<p>sí</p>" if v else "<p>no</p>"
    return f"<p>{_negritas(str(v))}</p>"


# La tesis suele venir con su propio encabezado adentro —«El décimo hombre
# sostiene que…»—, y el rótulo de la línea ya lo dice. Se saca. **Sin tilde
# también**: dos de los doce dictámenes escriben «El decimo hombre sostiene
# que», y el 19/12/2026 el patrón con tilde los dejó pasar, así que la página
# publicó «sostiene que El decimo hombre sostiene que…». Y uno intercala su
# condición antes del «que» —«sostiene, como posicion de minoria, que»—.
_ENCABEZADO = re.compile(
    r"^El d[eé]cimo hombre sostiene\s*(?:,\s*como [^,]{1,40},)?\s*que\s+",
    re.IGNORECASE)


def _sin_gritar(t):
    """Una frase escrita entera en mayúsculas, puesta en caja normal.

    **Por qué.** Cuatro de las doce respuestas de la Oficina estan escritas
    enteras en mayusculas —«LA OFICINA CONCEDE LAS SEIS OBJECIONES Y NO MUEVE LA
    BANDA»—. En el expediente eso es enfasis y se entiende; en la pagina publica
    es lo unico en mayusculas de toda la tarjeta y queda como un grito. Ordenado
    por la direccion el 19/12/2026.

    **Sobre que se aplica y sobre que no.** Solo sobre el texto de la OFICINA,
    que es de la casa y la casa fija su tipografia. **No sobre el dictamen**: la
    posicion del decimo hombre se consigna, no se edita. Y el expediente conserva
    el original: esto es como se muestra, no como se guarda.

    **El limite, dicho antes de que muerda.** Bajar a minuscula pierde los
    nombres propios, porque no hay forma de saber cuales eran. Las cuatro frases
    de hoy no tienen ninguno —todas empiezan «La Oficina concede…»—, pero una
    futura que nombre un pais saldra con el pais en minuscula. El arreglo de
    fondo es no escribir en mayusculas en el expediente.
    """
    if not isinstance(t, str):
        return t
    letras = [c for c in t if c.isalpha()]
    if len(letras) <= 8 or any(c.islower() for c in letras):
        return t
    bajo = re.sub(r"(^|(?<=[.;:!?])\s+)([a-záéíóúñü])",
                  lambda m: m.group(1) + m.group(2).upper(), t.lower())
    return _nombres_propios(bajo)


# Los nombres propios que bajar a minúscula estropea. La lista corta se escribe
# acá; los 33 Estados salen del padrón, que es la fuente única. Medido el
# 19/12/2026: sin esto, las cuatro respuestas quedaban «La oficina concede…».
# **«estado» no está en la lista, y es deliberado.** En esta casa «los 33
# Estados» va con mayúscula y «estado de sitio» no, y desde el 18/12/2026 esa
# segunda forma es vocabulario del vigía. Entre equivocarse en una o en la otra,
# no se pone ninguna.
_PROPIOS = {"oficina": "Oficina", "fundacion": "Fundación",
            "fundación": "Fundación", "femonoe": "FEMÓNOE",
            "femónoe": "FEMÓNOE"}
_PAISES_CARGADOS = False


def _nombres_propios(t):
    """Devuelve a su mayúscula los nombres propios que bajar la caja estropea.

    **Sin red.** La primera versión leía la clave `pais` del padrón, que no
    existe —es `nombre`—, y un `try/except` se tragaba el error: no se cargaba
    un solo país y la página decía «en guatemala» sin que nada avisara. Es el
    mismo molde que costó 72 días de la familia oficial. Si el padrón no se
    puede leer, esto revienta, que es lo que corresponde: el padrón es la fuente
    única y un tablero sin padrón no se publica igual.
    """
    global _PAISES_CARGADOS
    if not _PAISES_CARGADOS:
        import json as _json
        pad = _json.loads((RAIZ / "padron.json").read_text(encoding="utf-8"))
        for e in pad["estados"]:
            for clave in ("nombre", "nombre_en"):
                for palabra in str(e.get(clave) or "").split():
                    if len(palabra) > 3:
                        _PROPIOS.setdefault(palabra.lower(), palabra)
        assert len(_PROPIOS) > 20, f"el padrón no dio nombres: {len(_PROPIOS)}"
        _PAISES_CARGADOS = True
    return re.sub(r"\b[\wáéíóúñü]+\b",
                  lambda m: _PROPIOS.get(m.group(0), m.group(0)), t)


def _veredicto_legible(v):
    """El veredicto, sin guiones bajos y sin gritos.

    Es una etiqueta del sistema, no prosa del décimo hombre: ya se le sacaban
    los guiones bajos, y la misma razón vale para las mayúsculas. El 19/12/2026
    una tarjeta mostraba «probabilidad menor · PUBLICAR CON CAMBIOS».
    """
    v = str(v or "").replace("_", " ")
    return re.sub(r"\b[A-ZÁÉÍÓÚÑÜ]{3,}\b", lambda m: m.group(0).lower(), v)


def _valor_sin_gritar(v):
    """Lo mismo, dentro de una estructura: listas, objetos y pares."""
    if isinstance(v, str):
        return _sin_gritar(v)
    if isinstance(v, dict):
        return {k: _valor_sin_gritar(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_valor_sin_gritar(x) for x in v]
    return v


def _tesis_del_dictamen(d):
    """Lo que el décimo hombre sostiene, se llame como se llame en su dictamen."""
    for clave in ("tesis_contraria", "tesis", "posicion_final",
                  "decision_en_una_linea"):
        t = (d.get(clave) or "").strip() if isinstance(d.get(clave), str) else ""
        if t:
            return _ENCABEZADO.sub("", t)
    return ""


def _primera_oracion(t, tope):
    """La primera oración, y si aún no entra, cortada por palabra.

    En la tarjeta «dos líneas» tiene que ser dos líneas: hay dictámenes cuya
    tesis es un párrafo de dos mil caracteres. Cortar es honesto acá porque el
    texto entero está en el anexo, a un clic.
    """
    t = re.sub(r"\s+", " ", (t or "").strip())
    if not t:
        return ""
    primera = re.split(r"(?<=[.;])\s", t)[0]
    if len(primera) <= tope:
        return primera
    corte = primera[:tope].rsplit(" ", 1)[0]
    return corte.rstrip(" ,;:") + "…"


# 110 caracteres y no 230: medido el 19/12/2026 sobre la pagina real, 230
# daban siete renglones en monitor y ocho en telefono, o sea media tarjeta.
# Entra la afirmacion central y nada mas; el resto esta en el anexo.
def _dos_lineas(a, d, tope=110):
    """Las dos líneas del disenso: qué sostiene él, qué contesta la casa."""
    tesis = _primera_oracion(_tesis_del_dictamen(d), tope)
    ver = _escapar(_veredicto_legible(d.get("veredicto")))
    prosa = re.sub(r"(?m)^\s*#{1,6}\s*", "",
                   _respuesta_en_prosa(a.get("respuesta_de_la_oficina")))
    prosa = re.sub(r"\s+", " ", prosa).strip()
    primera = _sin_gritar(_primera_oracion(prosa, tope))
    l1 = (f"<p class=\"voz\"><b>El décimo hombre</b> sostiene que "
          f"{_negritas(tesis)}" if tesis else
          "<p class=\"voz\"><b>El décimo hombre</b> dictaminó")
    l1 += (f" · <b>{ver}</b></p>" if ver else "</p>")
    l2 = (f"<p class=\"voz\"><b>La Oficina responde</b> {_negritas(primera)}</p>"
          if primera else
          "<p class=\"voz falta\"><b>La Oficina</b> todavía no contestó el dictamen.</p>")
    return f'<div class="disenso dos-lineas">{l1}{l2}</div>'


# El anexo arranca por la tesis y despues el veredicto; lo demas sigue en el
# orden en que su autor lo escribio. Ordenado por la direccion el 19/12/2026:
# la primera version respetaba el orden del autor tambien para estos dos, y el
# dictamen de Guatemala abria con «Veredicto: nace como esta» antes de decir
# que sostiene, que se lee al reves. Dos campos encabezan y el resto no se
# toca: imponerle un orden entero al documento de otro seria reescribirlo.
_PRIMEROS = ("tesis_contraria", "tesis", "posicion_final",
             "decision_en_una_linea", "veredicto", "veredicto_desarrollado")


def _ordenadas(d):
    """Los campos del dictamen: la tesis y el veredicto al frente, lo demás igual."""
    vistas = set()
    for clave in _PRIMEROS:
        if clave in d:
            vistas.add(clave)
            yield clave, d[clave]
    for clave, valor in d.items():
        if clave not in vistas:
            yield clave, valor


def _anexo_del_dictamen(a):
    """El dictamen completo y la respuesta objeción por objeción, en anexo propio.

    La regla 14 de la casa manda que el disenso vaya en **anexo propio y en
    tercera persona**: el décimo hombre no habla por la Fundación, es otro
    analista cuya posición se consigna y a quien la Oficina le contesta objeción
    por objeción. En los informes se cumplía; acá el dictamen estaba en el cuerpo
    y recortado. Va después del disenso y antes de los vacíos declarados.
    """
    d = a.get("dictamen")
    if not d:
        return ""
    L = ['<section class="anexo" id="anexo-disenso">',
         "<h3>Anexo · El dictamen del décimo hombre</h3>",
         '<p class="nota">Lo que sigue es la posición de otro analista, no la de '
         "la Fundación. Se publica entera, y la Oficina le contesta objeción por "
         "objeción.</p>"]
    puesto = _escapar(str(d.get("puesto") or ""))
    corte = _escapar(str(d.get("fecha_de_corte") or ""))
    if puesto or corte:
        L.append('<p class="procedencia">'
                 + (f"Puesto: {puesto}. " if puesto else "")
                 + (f"Información cerrada al {corte}." if corte else "")
                 + "</p>")
    for clave, valor in _ordenadas(d):
        if clave in _ADMIN:
            continue
        # Los veredictos se guardan con guiones bajos —`nace_como_esta`— porque
        # son una enumeración del expediente. A la vista del lector van en
        # palabras, como ya iban en el resumen de dos líneas.
        if clave.startswith("veredicto") and isinstance(valor, str):
            valor = _veredicto_legible(valor)
        cuerpo = _valor_en_html(valor)
        if cuerpo:
            L.append(f"<h4>{_escapar(_rotulo(clave))}</h4>{cuerpo}")
    r = a.get("respuesta_de_la_oficina")
    if r:
        L.append("<h4>La respuesta de la Oficina</h4>")
        if isinstance(r, str):
            L.append(f"<p>{_negritas(_sin_gritar(r))}</p>")
        else:
            for k in ("resultado", "banda_resultante", "lo_que_la_oficina_destaca"):
                cuerpo = _valor_en_html(_valor_sin_gritar(r.get(k)))
                if cuerpo:
                    L.append(f"<h5>{_escapar(_rotulo(k))}</h5>{cuerpo}")
            pares = r.get("objecion_por_objecion") or []
            if pares:
                L.append("<h5>Objeción por objeción</h5><dl class=\"objeciones\">")
                for par in pares:
                    if not isinstance(par, dict):
                        L.append(f"<dd>{_valor_en_html(par)}</dd>")
                        continue
                    # La objeción es del décimo hombre y va como la escribió;
                    # la respuesta es de la Oficina y deja de gritar.
                    L.append(f"<dt>{_negritas(str(par.get('objecion') or ''))}</dt>"
                             f"<dd>{_valor_en_html(_valor_sin_gritar(par.get('respuesta')))}</dd>")
                L.append("</dl>")
    firma = _escapar(str(d.get("firma") or ""))
    if firma:
        L.append(f'<p class="firma-anexo">{firma}</p>')
    L.append("</section>")
    return "".join(L)


def _vencio_el_plazo(a, hoy=None):
    """¿Esta alerta ya pasó su fecha de vencimiento sin resultado?

    Vigente es una fecha y no un estado: el 20/12/2026 la portada anunciaba
    cuatro alertas en curso y dos habían vencido hacía uno y dos días. El
    control que lo avisa es `control_vencimientos.py`; esto es para que la
    página no lo diga mal mientras tanto.
    """
    if a.get("resultado"):
        return False
    vence = (a.get("juicio") or {}).get("vence")
    if not vence or str(vence).startswith(FALTA) or str(vence).startswith("COMPLETAR"):
        return False
    try:
        return date.fromisoformat(str(vence)) < (hoy or date.today())
    except ValueError:
        return False


def _tarjeta(a):
    j, d = a["juicio"], a.get("dictamen")
    hecho = (_escapar(j["hecho_anunciado"]) if not str(j["hecho_anunciado"]).startswith(FALTA)
             else f'<i class="pendiente">{_escapar(_titular_sin_juicio(a))}</i>'
             if a.get("estado") == "descartada"
             else '<i class="pendiente">Borrador: el juicio todavía no está escrito.</i>')
    if d:
        # Dos líneas y nada más: el dictamen entero está en el anexo de su página.
        disenso = _dos_lineas(a, d)
    else:
        disenso = ('<p class="disenso falta">Sin dictamen del décimo hombre: '
                   'esta alerta no puede publicarse.</p>')
    prob = j["probabilidad"] if not str(j["probabilidad"]).startswith(FALTA) else "—"
    plazo = j["plazo_dias"] if not str(j["plazo_dias"]).startswith(FALTA) else "—"
    # Si los dos analistas del panel difirieron, se dice: la casa muestra su
    # discusión interna en vez de esconderla.
    divergencia = (a.get("panel") or {}).get("divergencia")
    panel = (f'<p class="panel">{_negritas(divergencia)}</p>'
             if divergencia and "difirieron" in divergencia else "")
    reserva = a.get("reserva") or {}
    aviso_reserva = (f'<p class="reserva"><b>Fuente reservada.</b> '
                     f'{_negritas(reserva.get("motivo", ""))} La Oficina conserva el registro '
                     f'completo.</p>') if reserva.get("aplicada") else ""
    primera = a["senal"]["detalle"][0] if a["senal"]["detalle"] else {}
    valores = _serie(primera.get("senal", ""), a["iso3"], date.fromisoformat(a["senal"]["fecha"]))
    _hasta = a["senal"]["fecha"]
    try:
        _desde = (date.fromisoformat(str(_hasta)[:10]) - timedelta(days=29)).isoformat()
    except (TypeError, ValueError):
        _desde = ""
    chispa = _figura(valores, primera.get("mediana"), _desde, _hasta,
                     vivo=a["estado"] == "publicada",
                     unidad=_nombre_senal(primera.get("senal", "")).split(" ")[0])
    pie = (f'<figcaption title="serie: {_escapar(primera.get("senal", ""))}">'
           f'{_escapar(_nombre_senal(primera.get("senal", "")))}, 30 días. '
           f'La línea punteada es la mediana de {_escapar(a["pais"])} en ese '
           f'tramo.</figcaption>') if chispa else ""
    return (f'<article class="alerta revela"><header><b>{_escapar(a["pais"])}</b>'
            f'<span>{_escapar(a["eje"])}</span></header>'
            f'<p class="hecho">{hecho}</p>'
            + _banda(prob)
            # **El respaldo va en la tarjeta y no sólo en la página de la
            # alerta.** La doctrina pide que el lector lo sepa al leerlo, y la
            # tarjeta de la portada es donde la mayoría se queda: hasta el
            # 26/10/2026 decía plazo, confianza y estado, y no decía si la
            # alerta se apoyaba en una familia o en dos — con las tres alertas
            # vivas siendo de fuente única.
            + (f'<p class="meta">plazo {_escapar(plazo)} días · confianza '
               f'{_escapar(_o_falta(j.get("confianza"), "sin fijar"))} · '
               f'{_escapar(a["estado"])}'
               + ('<b> · fuente única</b>' if a["senal"].get("fuente_unica")
                  else _como_corroboran(a["senal"])) + '</p>')
            + (f'<figure class="grafico">{chispa}{pie}</figure>' if chispa else "")
            + _aviso_descarte(a) + _bloque_propuestas(a) + _plazo(a) + aviso_reserva
            + panel + disenso
            + f'<a class="leer" href="alerta/{a["id"]}.html#anexo-disenso">Leer el dictamen completo &rarr;</a>'
            + '</article>')


# --------------------------------------------------------------------------
# 5 · La ficha de cada Estado
# --------------------------------------------------------------------------
def _mediana_simple(xs):
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def _pulso_de_pais(iso3, vivos):
    """Las tres series del Estado, dibujadas para la ficha.

    **Por qué está acá.** La dirección pidió el 2/10/2026 que, al tocar un
    Estado, la figura siga viva como en la portada. Hasta ese día la ficha era
    sólo texto: se abría y lo que estaba latiendo se apagaba. Ahora lleva las
    mismas tres series del pulso de la apertura, con el mismo trazo que se
    dibuja solo y el mismo punto que late **si ese eje tiene alerta vigente en
    ese Estado**, y no si no la tiene.

    El SVG se arma en Python y viaja armado: la ficha la dibuja JavaScript, pero
    no calcula nada. Una figura calculada en dos lugares distintos son dos
    figuras que algún día se van a contradecir.
    """
    hoy = date.today()
    piezas = []
    for eje, serie, _sigla in PULSO:
        valores = _serie(serie, iso3, hoy, dias=90)
        if not valores or max(valores) <= 0:
            continue
        piezas.append({
            "eje": eje, "serie": serie, "vivo": eje in vivos,
            "nombre": _nombre_senal(serie),
            "svg": _figura(valores, _mediana_simple(valores),
                           (hoy - timedelta(days=90)).isoformat(), hoy.isoformat(),
                           vivo=eje in vivos, alto=40),
            "maximo": f"{max(valores):.0f}",
        })
    return piezas


def _corredores():
    """Los corredores comerciales por zona, si el colector ya corrió.

    Si el archivo no está, se devuelve vacío: la ficha muestra lo que hay y no
    inventa un corredor que nadie midió.
    """
    f = RAIZ / "datos" / "corredores.json"
    if not f.exists():
        return {}, None
    d = json.loads(f.read_text(encoding="utf-8"))
    return d.get("zonas", {}), d.get("fuente", {})


def _fichas_zona(por_zona):
    """La ficha de cada zona transfronteriza, con el mismo lenguaje que la de un
    Estado: el pulso primero, las alertas después.

    **El pulso de una zona es la suma de sus Estados**, que es exactamente como
    la mide el detector: un hecho repartido entre tres países no pasa ningún
    umbral por separado y sí lo pasa junto. Dibujar cada país por su lado acá
    sería mostrar una cosa distinta de la que se mide.
    """
    hoy = date.today()
    corredores, fuente_cor = _corredores()
    fichas = {}
    for z in _zonas.zonas():
        suyas = por_zona.get(z["codigo"], [])
        vivos = {a["eje"] for a in suyas if a["estado"] in ("publicada", "curada")}
        pulso = []
        for eje, serie, _sigla in PULSO:
            sumada = []
            for iso in z["estados"]:
                v = _serie(serie, iso, hoy, dias=90)
                if not v:
                    continue
                if not sumada:
                    sumada = list(v)
                else:
                    sumada = [a + b for a, b in zip(sumada, v)]
            if not sumada or max(sumada) <= 0:
                continue
            pulso.append({
                "eje": eje, "vivo": eje in vivos, "nombre": _nombre_senal(serie),
                "svg": _figura(sumada, _mediana_simple(sumada),
                               (hoy - timedelta(days=90)).isoformat(), hoy.isoformat(),
                               vivo=eje in vivos, alto=40),
                "maximo": f"{max(sumada):.0f}"})
        cor = (corredores.get(z["codigo"]) or {}).get("corredores", [])
        fichas[z["codigo"]] = {
            "nombre": z["nombre"], "bloque": " · ".join(z["estados"]),
            # Los corredores son contexto permanente, no una alerta: Comtrade se
            # actualiza por año. Van después del pulso y antes de las alertas,
            # porque explican el cruce y no anuncian nada.
            "corredores": [{
                "par": f'{c["origen"]}→{c["destino"]}',
                "de": c.get("pais_origen", ""), "a": c.get("pais_destino", ""),
                "brecha_pct": c.get("brecha_pct"),
                "sentido": c.get("sentido", ""),
                "marcado": bool(c.get("llama_la_atencion")),
            } for c in cor],
            "corredores_fuente": fuente_cor,
            "que_es": z.get("que_es", ""), "estados": z["estados"], "pulso": pulso,
            "alertas": [{"eje": a["eje"], "estado": a["estado"],
                         "hecho": (a["juicio"]["hecho_anunciado"]
                                   if not str(a["juicio"]["hecho_anunciado"]).startswith(FALTA)
                                   else _titular_sin_juicio(a)
                                   if a.get("estado") == "descartada"
                                   else "Borrador: el juicio todavía no está escrito."),
                         "probabilidad": a["juicio"].get("probabilidad", ""),
                         "vence": _o_falta(a["juicio"].get("vence"), ""),
                         "resultado": (a["resultado"] or {}).get("leyenda", "")}
                        for a in suyas],
            "senales": [], "fechas": []}
    return fichas


def _fichas(por_pais, calendario, senales):
    fichas = {}
    for p in PADRON:
        suyas = por_pais.get(p["iso3"], [])
        vivos = {a["eje"] for a in suyas if a["estado"] in ("publicada", "curada")}
        fichas[p["iso3"]] = {
            "nombre": p["nombre"], "bloque": p["bloque"],
            "pulso": _pulso_de_pais(p["iso3"], vivos),
            "siwa": SIWA.format(slug=_slug(p["nombre"])),
            "alertas": [{
                "eje": a["eje"], "estado": a["estado"],
                "hecho": (a["juicio"]["hecho_anunciado"]
                          if not str(a["juicio"]["hecho_anunciado"]).startswith(FALTA)
                          else _titular_sin_juicio(a) if a.get("estado") == "descartada"
                          else "Borrador: el juicio todavía no está escrito."),
                "probabilidad": (a["juicio"]["probabilidad"]
                                 if not str(a["juicio"]["probabilidad"]).startswith(FALTA) else ""),
                "vence": _o_falta(a["juicio"].get("vence"), ""),
                "resultado": (a["resultado"] or {}).get("leyenda", ""),
            } for a in suyas],
            "senales": senales.get(p["iso3"], [])[:6],
            "fechas": [e for e in calendario if e["iso3"] == p["iso3"]][:3],
        }
    return fichas


# --------------------------------------------------------------------------
# El catálogo de la guía
# --------------------------------------------------------------------------
PREGUNTAS = [
    {"q": "que es femonoe que es esto para que sirve plataforma",
     "r": "FEMÓNOE es la plataforma de alerta temprana de la Fundación Sherman Kent para los "
          "33 Estados de América Latina y el Caribe, en tres ejes: gobernabilidad, seguridad y "
          "entorno informativo. Cada alerta dice qué podría pasar, con qué probabilidad y en "
          "qué plazo —y al vencer se publica si acertó."},
    {"q": "como nace se hace proceso capas quien escribe el juicio",
     "r": "En cuatro pasos. 1) El robot compara cada país con su propia línea de base y deja "
          "las señales que se salen de lo habitual. 2) Se exige corroboración: dos familias de "
          "fuentes independientes, o la credibilidad desciende y queda rotulado. 3) El equipo "
          "de análisis escribe el juicio, y el décimo hombre lo impugna. 4) Al vencer el plazo "
          "se marca el resultado. La máquina nunca alerta sola, y la Oficina nunca publica "
          "sola: la dirección cura cada alerta antes de que salga."},
    {"q": "decimo hombre disenso quien discute impugna",
     "r": "El décimo hombre es el disenso obligatorio de la casa: si la Oficina anuncia que "
          "algo va a pasar, él construye el mejor caso posible para que no pase, con su propia "
          "evidencia. No tiene que estar convencido: ese es el punto. Su dictamen se publica al "
          "lado de la alerta, con la respuesta de la Oficina. Sin dictamen, la alerta no sale."},
    {"q": "naranja color punto que significa",
     "r": "El naranja señala una sola cosa en toda la página: una alerta que venció sin "
          "evidencia suficiente para calificarla. Ni acertó ni falló: no se pudo saber, y se "
          "dice."},
    {"q": "aciertan marcador acierto calibracion tasa miden resultado",
     "r": "El criterio con que se va a dar por cumplida o fallada se fija cuando nace la "
          "alerta, antes de saber el resultado. Por eso el marcador no se puede acomodar "
          "después. El tablero lo muestra banda por banda del léxico de Kent, y hasta reunir "
          "20 alertas vencidas lleva la leyenda «en calibración»."},
    {"q": "de donde salen los datos fuentes fuente",
     "r": "De fuentes públicas y abiertas: mediciones de bloqueo y de cortes de conectividad, "
          "registros de hechos de protesta y violencia, prensa y canales públicos leídos por "
          "vías abiertas. Cada señal declara de qué familia de fuentes viene. Con una sola "
          "familia, el dato entra rotulado y no sostiene un juicio de confianza alta."},
    {"q": "umbral tope semanal cuantas emiten por que no aparece ninguna",
     "r": "El umbral es relativo a cada país: se compara contra lo que ese país tiene por "
          "costumbre, no contra un promedio de la región. Un Estado sin alertas es un Estado "
          "cuyas mediciones no se apartaron de su propia línea de base. Rige además un tope de "
          "5 alertas nuevas por semana."},
    {"q": "chispa grafico linea punteada que es ese dibujo",
     "r": "Es la serie de los últimos 30 días que originó la alerta. La línea punteada marca la "
          "mediana de ese Estado: el lector ve el dato y su línea de base juntos, y no depende "
          "de la palabra de la casa."},
    {"q": "cada cuanto se actualiza frecuencia robot",
     "r": "El robot corre todos los días y deja sus señales fechadas. El calendario "
          "institucional se actualiza una vez por semana."},
    {"q": "diferencia con siwa observatorio",
     "r": "SIWA dice cómo está cada país, con cifras calificadas. FEMÓNOE dice qué está por "
          "pasar, con probabilidad y plazo. Son dos registros distintos de la misma casa, y "
          "la ficha de cada Estado enlaza a su página en SIWA."},
    {"q": "quien firma responsable autor",
     "r": "Las firma el Equipo de Análisis de la Fundación Sherman Kent, sin nombres propios: "
          "las alertas hablan de indicadores y de hechos, nunca de personas."},
]

SECCIONES = [
    {"archivo": "mosaico", "rotulo": "El mosaico de los 33 y el mapa",
     "s": "mapa paises estados mosaico banderas ejes letras region"},
    {"archivo": "alertas", "rotulo": "Las alertas, con el disenso al lado",
     "s": "alerta vigente probabilidad plazo decimo hombre chispa"},
    {"archivo": "marcador", "rotulo": "El marcador de aciertos",
     "s": "marcador acierto calibracion kent banda"},
    {"archivo": "calendario", "rotulo": "El calendario institucional",
     "s": "elecciones calendario fechas comicios referendum"},
]


def _catalogo():
    # Los genéricos van primero: si la consulta no nombra un eje, la guía lleva a
    # la sección entera en vez de elegir un eje al azar.
    temas = [{"slug": "alertas", "eje": "General", "rotulo": "Las alertas vigentes"},
             {"slug": "mosaico", "eje": "General", "rotulo": "Los 33 Estados y el mapa"},
             {"slug": "marcador", "eje": "General", "rotulo": "El marcador de aciertos"},
             {"slug": "calendario", "eje": "General", "rotulo": "El calendario institucional"}]
    for nombre, _ in EJES:
        temas.append({"slug": "mosaico", "eje": nombre.capitalize(),
                      "rotulo": f"Los 33 Estados en {nombre}"})
        temas.append({"slug": "alertas", "eje": nombre.capitalize(),
                      "rotulo": f"Alertas de {nombre}"})
    return {
        "generado_nota": "Catálogo de la guía de FEMÓNOE. Lo escribe tablero.py con cada "
                         "corrida: los 33 Estados salen del padrón.",
        "ejes_orden": [n.capitalize() for n, _ in EJES],
        "temas": temas,
        "paises": [{"slug": p["iso3"], "rotulo": p["nombre"]} for p in PADRON],
        "herramientas": SECCIONES,
        "faq": PREGUNTAS,
    }


# --------------------------------------------------------------------------
def _tira(iso3, estados=None):
    """Los 33, con el de la alerta encendido. En una alerta de zona se encienden
    **todos los Estados que la zona cruza**: ese es justamente el punto."""
    vivos = set(estados or []) or {iso3}
    return "".join(
        f'<img src="../banderas/{x["iso3"]}.png" alt="{_escapar(x["nombre"])}"'
        + (' class="viva"' if x["iso3"] in vivos else "") + ">"
        for x in PADRON)


def _salvedades(a):
    """Las salvedades del décimo hombre, arriba y no en el anexo.

    Cuando la dirección publica una alerta que el disenso objetó, lo que la
    objeción dijo viaja **con** la alerta y a la vista. Una salvedad al pie es
    una salvedad que nadie lee, y acá son la mitad del producto: dicen qué es
    lo que el juicio no afirma."""
    ss = a.get("salvedades") or []
    if not ss:
        return ""
    filas = "".join(
        f'<li><b>{_escapar(s.get("titulo", ""))}.</b> '
        f'{_negritas(s.get("texto", ""))}</li>'
        for s in sorted(ss, key=lambda x: x.get("orden", 0)))
    ver = _escapar(str((a.get("dictamen") or {}).get("veredicto", "")).replace("_", " "))
    # Una corrección posterior a la publicación se muestra, con su fecha. Corregir
    # en silencio una alerta ya publicada es reescribir lo que se dijo.
    return (f'<section class="salvedades"><h3>Lo que este juicio no afirma</h3>'
            f'<p class="porque">El décimo hombre dictaminó <b>{ver}</b>. La dirección '
            f'resolvió publicar igual, y estas son las salvedades con que se '
            f'publica.</p><ul>{filas}</ul></section>')



def _correcciones(a):
    """Lo que se corrigio DESPUES de publicar, con su fecha y su motivo.

    **Esto vivia adentro de `_salvedades`, y `_salvedades` devuelve vacio cuando
    la alerta no tiene salvedades.** O sea: una alerta corregida que no hubiera
    sido objetada por el decimo hombre se corregia EN SILENCIO, que es
    exactamente lo que el comentario de aquel bloque decia que no debia pasar.
    Se descubrio el 9/12/2026 al corregir la banda de `2026-11-27-VEN-G`, que no
    tiene salvedades: el aviso se cargo bien en el expediente y no se dibujaba
    en ningun lado. Ahora es un bloque propio y no depende de otra cosa.

    Un juicio publicado que cambia lo dice. No se reescribe lo que se dijo."""
    cs = a.get("correcciones_despues_de_publicar") or []
    if not cs:
        return ""
    filas = "".join(
        f'<p class="corregida"><b>Corregida el {_escapar(c.get("fecha", ""))}.</b> '
        f'{_escapar(c.get("que_cambio", ""))} {_escapar(c.get("por_que", ""))}</p>'
        for c in cs)
    return (f'<section class="salvedades"><h3>Esta alerta se corrigió después '
            f'de publicada</h3>{filas}</section>')


def _disarm(a):
    """La lectura DISARM de la señal, si la señal la habilita.

    Va con la advertencia pegada: la técnica se declara **compatible**, nunca
    afirmada, y debajo se dice qué haría falta para afirmarla. Sin eso, nombrar
    la técnica le presta al hallazgo una certeza que la medición no tiene."""
    try:
        lecturas = lectura_disarm(a["senal"].get("detalle", []))
    except SystemExit:
        return ""          # sin copia local del marco, la página sale igual
    if not lecturas:
        return ""
    bloques = []
    for lec in lecturas:
        chips = "".join(
            f'<span class="tecnica" title="{_escapar(t["tactica"])}">'
            f'{_escapar(t["id"])} · {_escapar(t["nombre"])}</span>'
            for t in lec["tecnicas"])
        bloques.append(
            f'<p class="observable">{_escapar(lec["observable"])} — '
            f'{_escapar(lec["se_mide_asi"])}.</p><div class="tecnicas">{chips}</div>'
            f'<p class="salvedad"><b>No lo afirma:</b> {_escapar(lec["no_prueba"])}. '
            f'<b>Haría falta</b> {_escapar(lec["haria_falta"])}.</p>')
    return ('<section class="disarm"><h3>Lectura con el marco DISARM</h3>'
            + "".join(bloques)
            + '<p class="credito">Taxonomía DISARM · DISARM Foundation · CC BY 4.0. '
              'FEMÓNOE la cita, no la modifica.</p></section>')



def _reparto(a):
    """De qué lado de la frontera pesa el hecho. Una alerta de zona que no
    muestra su reparto esconde justo lo que la hace distinta de una de país."""
    r = a.get("reparto")
    if not a.get("zona") or not r:
        return ""
    total = sum(r.values()) or 1
    filas = "".join(
        f'<li><span class="banda">{_escapar(NOMBRE.get(iso, iso))}</span>'
        f'<span class="riel"><span class="lleno ocurrio" '
        f'style="width:{100 * v / total:.0f}%"></span></span>'
        f'<span class="cuenta">{v:g} · {100 * v / total:.0f} %</span></li>'
        for iso, v in sorted(r.items(), key=lambda kv: -kv[1]))
    return ('<section class="disarm"><h4>De qué lado pesa</h4>'
            f'<ul class="bandas">{filas}</ul>'
            '<p class="credito">Para que una señal cuente como de zona, ningún '
            'Estado puede aportar más de tres cuartos del total. Un hecho de '
            'frontera se ve de los dos lados.</p></section>')


def _pagina_alerta(a):
    """La alerta con su propia página: ruta A, el dictamen. Se lee como un
    documento publicado y firmado, no como una tarjeta de panel."""
    j = a["juicio"]
    hecho = (_escapar(j["hecho_anunciado"])
             if not str(j["hecho_anunciado"]).startswith(FALTA)
             else _escapar(_titular_sin_juicio(a)) if a.get("estado") == "descartada"
             else "Borrador: el juicio todavía no está escrito.")
    prob = j["probabilidad"] if not str(j["probabilidad"]).startswith(FALTA) else ""
    plazo = j["plazo_dias"] if not str(j["plazo_dias"]).startswith(FALTA) else "—"
    vence = j.get("vence") or ""
    resumen = (f"Confianza {_escapar(_o_falta(j.get('confianza'), 'sin fijar'))} · "
               f"plazo {_escapar(plazo)} días"
               + (f" · vence el {vence}" if vence and not str(vence).startswith(FALTA) else "")
               + (" · <b>fuente única</b>" if a["senal"].get("fuente_unica")
                  else _como_corroboran(a["senal"])))
    primera = a["senal"]["detalle"][0] if a["senal"]["detalle"] else {}
    valores = _serie(primera.get("senal", ""), a["iso3"], date.fromisoformat(a["senal"]["fecha"]))
    _hasta = a["senal"]["fecha"]
    try:
        _desde = (date.fromisoformat(str(_hasta)[:10]) - timedelta(days=29)).isoformat()
    except (TypeError, ValueError):
        _desde = ""
    chispa = _figura(valores, primera.get("mediana"), _desde, _hasta,
                     vivo=a["estado"] == "publicada",
                     unidad=_nombre_senal(primera.get("senal", "")).split(" ")[0])
    pie = (f'<figcaption title="serie: {_escapar(primera.get("senal", ""))}">'
           f'{_escapar(_nombre_senal(primera.get("senal", "")))}, 30 días. '
           f'La línea punteada es la mediana de {_escapar(a["pais"])} en ese '
           f'tramo.</figcaption>') if chispa else ""
    fundamento = "".join(
        f"<p>{_negritas(x.strip())}</p>"
        for x in _prosa(_o_falta(j.get("fundamento"), "")).split(chr(10)) if x.strip())
    if not fundamento:
        fundamento = ('<p class="pendiente">Esta alerta no tiene fundamento publicado '
                      'porque el juicio no se escribió. El motivo está arriba.</p>')
    d = a.get("dictamen")
    if d:
        # Dos líneas arriba; el dictamen entero, en el anexo de más abajo.
        disenso = _dos_lineas(a, d, tope=150) + _anexo_del_dictamen(a)
    else:
        disenso = ('<p class="disenso falta">Sin dictamen del décimo hombre: '
                   'esta alerta no puede publicarse.</p>')
    reserva = a.get("reserva") or {}
    if reserva.get("aplicada"):
        disenso = (f'<p class="reserva"><b>Fuente reservada.</b> '
                   f'{_negritas(reserva.get("motivo", ""))}</p>') + disenso
    html = PLANTILLA_ALERTA
    for clave, valor in {
        "pais": _escapar(a["pais"]), "eje": _escapar(a["eje"]), "id": a["id"],
        "estado": _escapar(a["estado"]), "nace": a["nace"], "hecho": hecho,
        "descarte": _aviso_descarte(a),
        "banda": _banda(prob), "resumen": resumen, "fundamento": fundamento,
        "chispa": chispa, "pie": pie, "plazo": _plazo(a),
        "criterio": (_negritas(_prosa(a["criterio_de_resolucion"]))
                     if _o_falta(a.get("criterio_de_resolucion"), "")
                     else '<i class="pendiente">No se fijó: el juicio no se escribió, '
                          'así que no hay criterio que publicar.</i>'),
        "disarm": _disarm(a) + _reparto(a),
        "salvedades": _correcciones(a) + _salvedades(a),
        "disenso": disenso, "tira": _tira(a["iso3"], a.get("estados")),
        "vacios": _bloque_de_vacios(a),
        "estilos": hoja_de_estilo("../"), "base": "../", "fundacion": FUNDACION,
        "pie_fundacion": PIE_FUNDACION, "nav": nav_franja(base="../"),
        "hoy": date.today().isoformat(),
        "tarjeta": direccion_de_la_tarjeta(),
    }.items():
        html = html.replace("@@" + clave + "@@", valor)
    return html



def direccion_de_la_tarjeta():
    """La dirección de la tarjeta de redes, con la huella de su contenido.

    WhatsApp, Facebook y LinkedIn guardan la tarjeta la primera vez que alguien
    comparte el enlace y después no la vuelven a pedir. Con la huella adentro,
    cada versión de la imagen es una dirección distinta y las redes la bajan de
    nuevo solas; si la imagen no cambia, la dirección tampoco.
    """
    import hashlib
    f = RAIZ / "tablero" / "marca" / "femonoe-compartir.png"
    base = "https://femonoe.fundacionkent.org/marca/femonoe-compartir.png"
    if not f.exists():
        return base
    return base + "?v=" + hashlib.sha256(f.read_bytes()).hexdigest()[:8]


def hoja_de_estilo(base=""):
    """La direccion de la hoja, con la huella de SU CONTENIDO pegada.

    POR QUE EXISTE. Hasta el 20/11/2026 las paginas pedian `estilos.css` a
    secas. GitHub Pages la sirve con cache, asi que **todo cambio de diseno era
    invisible para quien ya habia visitado el sitio**: se le quedaba la hoja
    vieja hasta que se le venciera sola. Se descubrio al publicar la navegacion
    de la franja: el HTML nuevo llegaba y el CSS no, y los enlaces salian con
    el azul por defecto del navegador sobre fondo oscuro.

    No alcanza con poner un numero a mano: hay que olvidarse de subirlo una
    vez para volver al mismo problema sin darse cuenta. La huella sale del CSS
    mismo, asi que cambia **si y solo si** el CSS cambio.
    """
    import hashlib
    huella = hashlib.sha256(_estilos().encode("utf-8")).hexdigest()[:8]
    return f"{base}estilos.css?v={huella}"


def _estilos():
    """El sistema visual vive en `diseno.css`, no acá.

    Estaba incrustado en este archivo, que es como se degrada un diseño: cada
    función nueva agrega su CSS al lado y a los tres meses no hay sistema, hay
    sedimento. Ahora hay un solo archivo y lo lee todo lo que dibuja."""
    sistema = RAIZ / "diseno.css"
    hoja = sistema.read_text(encoding="utf-8") if sistema.exists() else ESTILOS
    for clave, valor in COLORES.items():
        hoja = hoja.replace("@@color-" + clave + "@@", valor)
    return hoja



def _robots_y_mapa(alertas):
    """Escribe `robots.txt` y `sitemap.xml`, que es lo que Google va a buscar.

    **Se generan y no se escriben a mano**, por lo mismo que todo lo demás: un
    mapa del sitio hecho a mano queda viejo en cuanto se publica una alerta, y
    un mapa viejo le dice al buscador que no hay nada nuevo.

    La fecha de cada página sale de su archivo, así que una alerta recién
    publicada aparece con la fecha de hoy y las viejas no se tocan: el buscador
    vuelve a mirar lo que cambió y deja en paz lo que no.
    """
    from datetime import datetime, timezone
    # **La fecha de cada página dice cuándo cambió DE VERDAD, no cuándo se
    # regeneró el archivo.** Todos los archivos se reescriben en cada corrida,
    # así que su fecha de modificación es siempre «hoy»: tomarla de ahí le
    # diría al buscador que las siete páginas de alerta cambian cada hora, y es
    # falso. Una alerta vencida no cambia más.
    fecha_de_alerta = {}
    for a in alertas:
        r = a.get("resultado") or {}
        d = a.get("descarte") or {}
        fecha_de_alerta[a["id"]] = (r.get("cerrada") or d.get("fecha")
                                    or a.get("publicada") or a["nace"])
    paginas = []
    for f in sorted(SALIDA.rglob("*.html")):
        rel = f.relative_to(SALIDA).as_posix()
        if rel.startswith("propuestas/"):
            continue                      # el prototipo de diseño no se publica
        ident = f.stem if rel.startswith("alerta/") else None
        cuando = (fecha_de_alerta.get(ident)
                  or datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).date().isoformat())
        # La portada se nombra por su carpeta y no por el archivo: es la misma
        # página y nombrarla dos veces la pone a competir consigo misma.
        ruta = "" if rel == "index.html" else rel
        # La portada y el método cambian todos los días; una alerta vencida ya
        # no cambia nunca. Decírselo al buscador le ahorra vueltas.
        peso = "1.0" if ruta == "" else "0.8" if ruta.endswith(("metodo.html", "horizonte.html")) else "0.6"
        paginas.append((f"{SITIO_PUBLICO}/{ruta}", cuando, peso))

    mapa = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, cuando, peso in paginas:
        mapa.append(f"  <url><loc>{url}</loc><lastmod>{cuando}</lastmod>"
                    f"<priority>{peso}</priority></url>")
    mapa.append("</urlset>")
    (SALIDA / "sitemap.xml").write_text("\n".join(mapa) + "\n", encoding="utf-8")

    # `robots.txt`: se permite todo salvo los controles internos de la Oficina.
    # No hay nada reservado en este sitio —el que no se publica no llega acá—,
    # así que la lista corta es honesta y no esconde nada.
    (SALIDA / "robots.txt").write_text(
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /propuestas/\n"
        "\n"
        f"Sitemap: {SITIO_PUBLICO}/sitemap.xml\n", encoding="utf-8")
    print(f"robots.txt y sitemap.xml: {len(paginas)} páginas listadas")


# Los nombres internos de las familias, como los lee una persona.
NOMBRE_DE_FAMILIA = {
    "hechos_gdelt": "GDELT", "ooni": "OONI", "ioda": "IODA",
    "cloudflare": "Cloudflare Radar", "acled": "ACLED",
    "redes": "redes y mensajería", "oficial": "organismos del Estado",
}


def _como_corroboran(senal):
    """Cuando hay dos familias, con qué fuerza corroboró cada una.

    **Por qué existe.** La dirección resolvió el 26/10/2026 que **la
    corroboración por presencia cuenta como segunda fuente**: una familia se
    suma cuando la suma de su ventana llega al piso, sin que su serie tenga que
    haberse desviado de lo normal. La decisión está dentro de la regla escrita,
    que exige que las fuentes sean **independientes** y no legisla sobre la
    fuerza del indicio.

    Pero el lector veía «dos familias» y no podía saber si la segunda se había
    desviado o sólo había tenido volumen, **y esas dos cosas no valen igual**.
    La doctrina pide que el lector lo sepa al leerlo, y el dato ya estaba en el
    expediente sin que nadie lo mostrara. Desde el 16/12/2026, cuando `redes`
    madure, esto va a pasar en una de cada cuatro señales — medido.

    **Cómo se distingue, y no es una etiqueta puesta a mano.** Una familia que
    se desvió deja su pata en el detalle de la señal; la que entró por presencia
    no deja ninguna. Se lee de ahí.
    """
    corroboran = senal.get("familias_que_corroboran") or []
    if len(corroboran) < 2:
        return ""
    con_desvio = {d.get("familia") for d in senal.get("detalle") or []}

    def enumerar(xs):
        xs = [NOMBRE_DE_FAMILIA.get(x, x) for x in xs]
        return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]

    desviadas = [f for f in corroboran if f in con_desvio]
    presentes = [f for f in corroboran if f not in con_desvio]
    if not presentes:
        frase = f"{enumerar(desviadas)} se desviaron"
    elif not desviadas:
        frase = f"{enumerar(presentes)} sólo registraron volumen"
    else:
        frase = (f"{enumerar(desviadas)} se desvi"
                 f"{'ó' if len(desviadas) == 1 else 'aron'}; "
                 f"{enumerar(presentes)} sólo registr"
                 f"{'ó' if len(presentes) == 1 else 'aron'} volumen")
    return " · " + _escapar(frase)


def _lado(ident, quien):
    """El archivo de un puesto del panel, si existe."""
    f = RAIZ / "alertas" / f"{ident}-{quien}.json"
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        return {}


# Cómo se llama cada puesto para el lector, y en qué orden se muestra.
PUESTOS = (("indicadores", "el analista de indicadores"),
           ("contexto", "el analista de contexto"),
           ("dictamen", "el décimo hombre"))


def _vacios_declarados(a):
    """Lo que la casa NO pudo cerrar, dicho por quien lo declaró.

    **Por qué existe.** La regla 4 de la casa es que *«los vacíos se declaran; un
    informe sin brechas declaradas se rechaza»*. Los puestos las declaran —en la
    alerta de Brasil, ocho entre los tres— y hasta el 26/10/2026 **ninguna
    llegaba a la página**: se quedaban en el expediente. El lector veía un juicio
    sin saber qué no se pudo mirar.

    Y hay una ironía que conviene no repetir: el décimo hombre pudo impugnar a la
    Oficina **porque leyó esos vacíos**. El lector no tenía esa posibilidad.

    **Cada puesto los guarda a su manera** —lista, texto corrido, y el disenso
    bajo otro nombre, `lo_que_no_se_hallo`—, así que se normaliza sin deformar y
    se atribuye a quien lo dijo, que es parte del dato: no es lo mismo que el
    vacío lo declare quien sostiene el juicio o quien lo impugna.
    """
    salida = []
    for quien, nombre in PUESTOS:
        d = _lado(a["id"], quien)
        # TRES NOMBRES, Y EL TERCERO COSTO CUATRO EDICIONES. Los puestos
        # escribieron «vacios» del 20/9 al 11/11/2026 y «vacios_declarados»
        # desde el 3/10, que es el que pide el encargo hoy. Esta linea leia
        # solo los dos primeros, asi que desde el 25/11/2026 **ninguna alerta
        # publicada mostro un solo vacio**: 55 brechas declaradas por los
        # analistas en COL-S, VEN-G, PAN-S y GTM-S no llegaron al lector, y
        # las ediciones anteriores seguian mostrandolos, asi que nada se veia
        # roto. Es la regla 4 incumplida en la pagina -«un informe sin
        # brechas declaradas se rechaza»- por un cambio de nombre de clave.
        # Y es exactamente la regresion que el parrafo de arriba festeja haber
        # arreglado el 26/10/2026.
        crudo = (d.get("vacios") or d.get("vacios_declarados")
                 or d.get("lo_que_no_se_hallo"))
        if not crudo:
            continue
        if isinstance(crudo, str):
            # Un puesto puede entregar sus vacíos numerados dentro de UNA sola
            # cadena —«V-1 · … V-2 · …»—. Publicarla entera da un muro de texto
            # de media página que nadie lee, que es casi lo mismo que no
            # publicarla. Se parte por su propia numeración, que es del autor y
            # no inventada; si no la tiene, queda como vino.
            partes = re.split(r"(?=\bV-\d+\s*[·.:-])", crudo)
            partes = [p for p in partes if p.strip()] or [crudo]
        elif isinstance(crudo, dict):
            partes = [f"{k}: {v}" for k, v in crudo.items()]
        else:
            partes = [x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
                      for x in crudo]
        for p in partes:
            p = re.sub(r"\s+", " ", str(p)).strip()
            if p:
                salida.append((nombre, p))
    return salida


def _fecha_de_corte(a):
    """Hasta cuándo se miró, que es la fecha que manda.

    **Por qué la más vieja y no la más nueva.** Un juicio descansa en los tres
    puestos a la vez, así que la información está completa sólo hasta el corte
    **más temprano** de ellos. Publicar el más reciente diría que se miró hasta
    un día en que uno de los tres ya no estaba mirando.
    """
    fechas = []
    for quien, _ in PUESTOS:
        d = _lado(a["id"], quien)
        f = d.get("fecha_de_corte") or (d.get("juicio") or {}).get("fecha_de_corte")
        if isinstance(f, str) and re.match(r"\d{4}-\d{2}-\d{2}", f):
            fechas.append(f[:10])
    return min(fechas) if fechas else ""


def _citas_literales(html):
    """Marca como cita las palabras de andamio que un vacío denuncia.

    Un analista declara, por ejemplo, que otro archivo quedó «en plantilla con
    el texto COMPLETAR». Esa palabra es el hecho denunciado, no un marcador
    olvidado — pero el lector no puede distinguirlo y el control tampoco. Se la
    marca como cita: el lector la ve entrecomillada y el control la descuenta.
    """
    # El patrón lleva límites de palabra ESCRITOS, no los bytes de control.
    # Un generador anterior metió el carácter de retroceso real (0x08) en
    # lugar de las dos letras de escape, y el patrón dejó de encontrar nada
    # —en silencio, y **invisible en la terminal**, porque el retroceso
    # borra el carácter anterior al imprimirse—. Se descubrió el 26/10/2026
    # mirando las constantes del código compilado, no el archivo.
    return re.sub(r"\bCOMPLETAR\b", '<q class="literal">COMPLETAR</q>', html)


def _bloque_de_vacios(a):
    """El apartado de vacíos de la página de alerta.

    Va **después del disenso y antes del pie**, que es donde corresponde: el
    lector llega habiendo leído el juicio y la impugnación, y recién ahí se le
    dice qué no se pudo mirar. Si no hay vacíos declarados **también se dice**,
    porque la regla 7 de la casa es que sin novedades se dice, no se omite.
    """
    v = _vacios_declarados(a)
    corte = _fecha_de_corte(a)
    pie = (f'<p class="corte">La información se cerró el <b>{_escapar(corte)}</b>. '
           'Es el corte más temprano de los tres puestos: el juicio descansa en los '
           'tres a la vez.</p>') if corte else ""
    if not v:
        return ('<section class="vacios"><h2>Lo que no se pudo cerrar</h2>'
                '<p>Ningún puesto declaró vacíos en esta alerta.</p>'
                + pie + '</section>')
    filas = "".join(
        f'<li>{_citas_literales(_negritas(texto))}'
        f'<span class="quien">lo declaró {_escapar(quien)}</span></li>'
        for quien, texto in v)
    return ('<section class="vacios"><h2>Lo que no se pudo cerrar</h2>'
            '<p class="referencia">Un juicio sin sus brechas declaradas no se publica. '
            'Éstas son las de esta alerta, con el puesto que las declaró — no es lo '
            'mismo que el vacío lo diga quien sostiene el juicio o quien lo '
            f'impugna.</p><ul>{filas}</ul>' + pie + '</section>')


def _cifras_publicas(alertas, metodo):
    """Las tres cifras de la tarjeta del ecosistema, en un archivo diminuto.

    **Por qué un archivo y no la portada.** La tarjeta de la Fundación lee las
    cifras de SIWA pidiéndole su portada en cada visita, porque pesa 5,8 KB. La
    de FEMÓNOE pesa 419 KB: pedirla para leer tres números le cargaría ese peso
    a cada visitante de `fundacionkent.org`. Acá van los tres números solos.

    **Por qué «publicadas» y no «emitidas».** De las diez alertas abiertas hasta
    hoy, **cinco se descartaron y nunca salieron**. Contarlas sería cierto en el
    papeleo y falso para el lector, que entendería que la casa emitió diez
    juicios. Se cuentan las que de verdad salieron: las vigentes y las ya
    resueltas.

    **Y por qué no están acá las otras dos cifras que se barajaron.** Las 454
    fuentes del padrón de redes son caños de noticias sin calificar —sólo 43 lo
    están— de una familia que todavía no corrobora; puestas al lado de las «92
    fuentes» de SIWA, que son fuentes calificadas de indicadores, el lector
    compara y entiende que FEMÓNOE tiene cinco veces más. Sería una cifra cierta
    que comunica una falsedad. Y el **marcador de aciertos** no va por el acta
    del 23/9/2026: durante la calibración se vende anticipación y alcance, nunca
    puntería — y con dos alertas resueltas cualquier porcentaje es ruido
    disfrazado de medida.
    """
    salieron = [a for a in alertas if a.get("estado") in ("publicada", "vencida")]
    cifras = {
        "estados": len(PADRON),
        "alertas": len(salieron),
        "fuentes": len(metodo.FUENTES_DE_LA_CASA),
        "actualizado": date.today().isoformat(),
        "que_cuenta": {
            "estados": "Estados del padrón que la plataforma vigila.",
            "alertas": ("Alertas que salieron: las vigentes y las ya resueltas. "
                        "No cuenta las descartadas, que nunca se publicaron."),
            "fuentes": "Familias de fuentes acreditadas en la página de método.",
        },
    }
    (SALIDA / "cifras.json").write_text(
        json.dumps(cifras, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    datos_alertas = _alertas_json(alertas)
    (SALIDA / "alertas.json").write_text(
        json.dumps(datos_alertas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"alertas.json: {len(datos_alertas['alertas'])} alertas "
          f"({datos_alertas['vigentes_total']} vigentes)")
    print(f"cifras.json: {cifras['estados']} Estados · {cifras['alertas']} alertas "
          f"· {cifras['fuentes']} fuentes")


def _alertas_json(alertas):
    """El mismo contenido de las páginas, en un archivo que una máquina pueda leer.

    **POR QUE EXISTE.** Ysyry muestra las alertas de FEMÓNOE que tocan al
    corredor de la Hidrovía, y hasta el 4/12/2026 las sacaba RASPANDO EL HTML.
    Eso se rompió dos veces: una alerta descartada no lleva probabilidad y lo
    leyó como un cambio de formato —se quedó sin mostrar ninguna—, y esperaba el
    rótulo «vigente» donde el sello dice «publicada». Cualquier retoque de la
    página puede volver a romperlo, y el que se rompe no es este sitio: es otro.

    **SALE DE LA MISMA LISTA QUE LAS PAGINAS**, a propósito. Si se armara con su
    propia consulta, el día que una cambie la otra queda mintiendo y nadie se
    entera. Acá no puede haber una alerta en el archivo que no tenga página.

    **SOLO LO QUE YA ES PUBLICO.** No entran los borradores —que no tienen
    página— ni los motivos internos de descarte ni las lecturas del panel.
    """
    from datetime import datetime, timezone
    SIGLA = {"gobernabilidad": "G", "seguridad": "S", "entorno informativo": "I"}
    hoy = date.today()
    salida = []
    for a in sorted(alertas, key=lambda x: x["id"], reverse=True):
        j = a.get("juicio") or {}
        r = a.get("resultado") or {}
        d = a.get("descarte") or {}
        cierre = r.get("cerrada") or d.get("fecha")
        if cierre:                       # las cerradas se ofrecen noventa días
            try:
                if (hoy - date.fromisoformat(cierre)).days > 90:
                    continue
            except ValueError:
                pass

        def _o_nulo(v):
            return None if v in (None, "", "COMPLETAR") else v

        salida.append({
            "id": a["id"],
            "url": f"{SITIO_PUBLICO}/alerta/{a['id']}.html",
            "paises": (a.get("estados") or [a["iso3"]]) if a.get("zona") else [a["iso3"]],
            "zona": a.get("pais") if a.get("zona") else None,
            "eje": SIGLA.get(a.get("eje"), ""),
            "estado": a.get("estado"),
            "nacida": a.get("nace"),
            "vence": _o_nulo(j.get("vence")),
            "enunciado": _o_nulo(j.get("hecho_anunciado")),
            "probabilidad": _o_nulo(j.get("probabilidad")),
            "confianza": _o_nulo(j.get("confianza")),
            "fuente_unica": bool((a.get("senal") or {}).get("fuente_unica")),
            "resultado": _o_nulo(r.get("leyenda") or r.get("valor")),
            # Vigente es una fecha, no un estado. Quien consuma este archivo
            # tiene que poder distinguir una alerta en curso de una que ya
            # vencio y espera veredicto, porque publicar la segunda como
            # abierta es afirmar algo falso. Lo pidio la conversacion de redes
            # el 20/12/2026, y ese mismo dia era el caso de dos de las cuatro.
            "plazo_vencido": _vencio_el_plazo(a, hoy),
        })
    return {
        # 2 desde el 21/12/2026: entraron `plazo_vencido` por alerta y
        # `esperan_veredicto` en la raiz. Se sube la version porque Ysyry solo
        # vuelve a su respaldo si la version le resulta desconocida: con la
        # misma version sigue leyendo, y lo que le llega esta mal.
        "version": 2,
        "generado_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "vigentes_total": sum(1 for x in salida if x["estado"] == "publicada"
                              and not x.get("plazo_vencido")),
        "esperan_veredicto": sum(1 for x in salida if x.get("plazo_vencido")),
        "alertas": salida,
        "que_es": ("Las alertas de FEMONOE, con lo mismo que dice cada pagina. Las en "
                   "curso siempre; las cerradas, noventa dias."),
        "estados_posibles": {
            "publicada": "en curso: la casa anuncia el hecho y se juega su marcador",
            "vencida": "cumplio su plazo; `resultado` dice como se resolvio",
            "descartada": "no llego a publicarse; puede no llevar juicio ni probabilidad",
        },
        "notas": {
            "eje": "G gobernabilidad · S seguridad · I entorno informativo",
            "paises": "codigos de tres letras; en alertas de zona, los Estados alcanzados",
            "nulos": ("Una alerta descartada antes del juicio no tiene enunciado ni "
                      "probabilidad: esos campos vienen en null, no vacios."),
            "version": "sube si cambia la forma de este archivo",
        },
    }


def construir():
    alertas = _alertas()
    # **Vigente es una fecha, no un estado.** Hasta el 20/12/2026 esto contaba
    # por `estado`, y el 20 la portada anunciaba «4 alertas vigentes» cuando dos
    # habian vencido —Colombia el 18, Venezuela el 19— sin que nadie las juzgara.
    # Una alerta cuyo plazo paso no esta en curso: esta esperando veredicto, y
    # decir lo contrario es afirmar algo falso en la cara del lector.
    vigentes = [a for a in alertas
                if a["estado"] in ("publicada", "curada") and not _vencio_el_plazo(a)]
    esperan = [a for a in alertas
               if a["estado"] in ("publicada", "curada") and _vencio_el_plazo(a)]
    por_pais = {}
    for a in alertas:
        por_pais.setdefault(a["iso3"], []).append(a)
    calendario, senales = _calendario(), _senales_recientes()
    marcador = _marcador(alertas)
    estado_fuentes = _estado_fuentes()
    con_alerta = {a["iso3"] for a in vigentes if not a.get("zona")}
    zonas_vivas = {a["iso3"] for a in vigentes if a.get("zona")}

    celdas = "".join(_celda(p, por_pais.get(p["iso3"], []), n)
                      for n, p in enumerate(PADRON))
    # CUANDO NO HAY NINGUNA VIGENTE, LA PORTADA MUESTRA EL REGISTRO Y NO UN VACÍO.
    #
    # **Por qué.** El 17/11/2026 la dirección entró al sitio y lo dijo con tres
    # palabras: «no hay ninguna alerta». Era cierto —las cinco que existían
    # vencieron y se resolvieron el mismo día, y las dos que se abrieron no
    # sobrevivieron al disenso— pero la página **no lo explicaba**: el encabezado
    # decía «0 alertas vigentes» y debajo aparecían seis tarjetas, varias de
    # alertas descartadas. Un lector no puede distinguir eso de una plataforma
    # abandonada.
    #
    # **Lo que se muestra no es un consuelo: es el activo.** Una alerta resuelta
    # con su criterio fijado al nacer vale más que una vigente sin resolver, y
    # las descartadas con su dictamen al lado son la prueba de que el disenso
    # funciona. Eso es lo que la plataforma tiene para mostrar un día sin
    # alertas, y no decirlo sería esconder el registro detrás de un cero.
    resueltas = [a for a in alertas if a["estado"] == "vencida"]
    descartadas = [a for a in alertas if a["estado"] == "descartada"]
    ocurrieron = sum(1 for a in resueltas
                     if (a.get("resultado") or {}).get("valor") == "ocurrio")
    # UNA LÍNEA, NO DOS PÁRRAFOS, Y FUERA DE LA GRILLA.
    #
    # La primera versión de este aviso, del 17/11/2026, eran **dos párrafos
    # metidos dentro de la grilla de tarjetas**: ocupaban dos lugares de alerta y
    # empujaban las tarjetas reales a un costado. La dirección lo vio publicado y
    # lo llamó por su nombre: «dos explicaciones inútiles».
    #
    # Tenía razón por partida doble. **De forma**, porque una nota no es una
    # alerta y no va en la grilla de alertas. **Y de fondo**, porque el lector no
    # necesita que le expliquen por qué no hay: necesita saber qué está viendo.
    # Las tarjetas de abajo ya dicen lo suyo —cada una lleva su estado, resuelta
    # o descartada—, así que el aviso sólo tiene que decir dos cosas y callarse.
    aviso_vacio = ""
    if not vigentes:
        aviso_vacio = (
            '<p class="sin-vigentes"><b>Hoy no hay ninguna alerta vigente.</b> '
            f'Abajo, las {len(resueltas) + len(descartadas)} que ya pasaron por '
            'el método: resueltas contra el criterio que se les fijó al nacer, o '
            'descartadas con el dictamen que las frenó.</p>')
    tarjetas = ("".join(_tarjeta(a) for a in alertas[:6]) or
        '<p class="vacio">Todavía no se abrió ninguna alerta.</p>')
    # **78 caracteres cortaban cinco de los doce titulos, y sin avisar.** El
    # corte no ponia puntos suspensivos, asi que un titulo cortado se leia como
    # un titulo completo: "estado de sitio circunscri" parecia el final de la
    # frase. Medido el 9/12/2026: de los doce nodos que muestra la portada,
    # cinco pasaban de 78 caracteres y uno llegaba a 158. Ahora entran enteros
    # -el mas largo del calendario mide 190- y lo que se corta lo dice.
    def _titulo_de_nodo(t, tope=170):
        t = _escapar(t)
        return t if len(t) <= tope else t[:tope].rstrip() + "…"

    fechas = "".join(
        f'<li><b>{e["fecha"]}</b><span class="pais">{e["iso3"]}</span>'
        f'<span class="que">{_titulo_de_nodo(e["titulo"])}</span>'
        f'<span class="sello {"ok" if e.get("confirmado") else "porconf"}">'
        f'{"fecha cotejada" if e.get("confirmado") else "fecha sin cotejar"}</span></li>'
        for e in calendario) or '<li class="vacio">Calendario sin fechas cargadas.</li>'
    # La tarjeta de estado muestra el Brier, que es el número que importa. Sin
    # alertas puntuadas no se inventa un cero: se dice que arranca en cero.
    # «Arranca en cero» se leía como «acertamos cero de las alertas», que es lo
    # contrario de lo que dice: todavía NINGUNA alerta llegó a su fecha de
    # resolución, así que no hay nada puntuado. Lo dijo la dirección el
    # 2/10/2026 —«no comprendo lo de marcador de aciertos»— y si no se entiende
    # desde adentro, menos desde afuera.
    _vence = _proxima_en_vencer(alertas)
    marca_cifra = (f'{marcador["brier"]:.3f} <small>Brier · {marcador["de"]} '
                   f'puntuada{"s" if marcador["de"] != 1 else ""}</small>'
                   if marcador["de"] else
                   ('sin puntuar <small>ninguna alerta llegó a su fecha de '
                    + (f'resolución · la primera, el {_en_palabras(_vence)}</small>' if _vence
                       else 'resolución</small>')))
    marca = ((f'{marcador["ocurrieron"]} de {marcador["de"]} alertas puntuadas ocurrieron'
              + (f' · <i>{marcador["leyenda"]}</i>' if marcador["leyenda"] else ""))
             if marcador["de"] else "Todavía no venció ninguna alerta")

    html = PLANTILLA.replace("@@estilos@@", hoja_de_estilo())
    for clave, valor in {
        "fundacion": FUNDACION, "celdas": celdas,
        "pie_fundacion": PIE_FUNDACION, "nav": nav_franja(aqui="index.html"),
        "hechos": _hechos_acreditados(),
        "mapa": _mapa(con_alerta, zonas_vivas, set(senales)),
        "pulso": _pulso(), "mapa3": _REUSO,
        "tarjetas": tarjetas, "bandas": _bandas(alertas), "fechas": fechas,
        "zonas": _zonas_seccion(por_pais),
        "marca": marca, "vigentes": str(len(vigentes)), "corrida": _ultima_corrida(),
        # Las que pasaron su fecha y esperan veredicto se dicen, no se esconden
        # ni se cuentan como vigentes. Callarlas fue lo que el 20/12/2026 hizo
        # que la portada anunciara cuatro en curso cuando habia dos.
        "esperan": (f'<span class="esperan" title="El plazo se cumplio y la Oficina '
                    f'todavia no dictamino si el hecho ocurrio.">'
                    f'<b>{len(esperan)}</b> '
                    f'{"espera" if len(esperan) == 1 else "esperan"} veredicto</span>'
                    if esperan else ""),
        "aviso_alertas": aviso_vacio,
        "focos": _texto_de_focos(len(con_alerta | zonas_vivas),
                                 len(set(senales) - (con_alerta | zonas_vivas))),
        "version": CONF["version"], "hoy": date.today().isoformat(),
        "tarjeta": direccion_de_la_tarjeta(),
        "fuentes_cifra": estado_fuentes["cifra"],
        "fuentes_total": estado_fuentes["total"],
        "fuentes_fecha": estado_fuentes["fecha"],
        "alerta_fuentes": "alerta" if estado_fuentes["alerta"] else "",
        "marca_cifra": marca_cifra,
        "tope": str(CONF.get("tope_semanal", 5)),
        # Un solo diccionario para Estados y zonas: el que abre la ficha no
        # tiene por qué saber cuál de las dos cosas le tocó. Las alertas de
        # zona viven en el mismo mapa, con el código de zona por clave.
        "fichas": json.dumps({**_fichas(por_pais, calendario, senales),
                              **_fichas_zona(por_pais)}, ensure_ascii=False),
    }.items():
        html = html.replace("@@" + clave + "@@", valor)

    global SALIDA
    if "--propuesta" in sys.argv:
        # Prototipo aparte. Regla de la casa: no se toca lo publicado para
        # mostrar una propuesta, y menos ahora que el sitio ya está en línea.
        SALIDA = RAIZ / "tablero" / "propuestas" / "v2"
        SALIDA.mkdir(parents=True, exist_ok=True)
        for sub in ("marca", "banderas", "geo"):
            origen, destino = RAIZ / "tablero" / sub, SALIDA / sub
            if origen.exists() and not destino.exists():
                shutil.copytree(origen, destino)
    SALIDA.mkdir(exist_ok=True)
    (SALIDA / "estilos.css").write_text(_estilos(), encoding="utf-8")
    (SALIDA / "index.html").write_text(html, encoding="utf-8")
    carpeta = SALIDA / "alerta"
    carpeta.mkdir(exist_ok=True)
    for una in alertas:
        (carpeta / f"{una['id']}.html").write_text(_pagina_alerta(una), encoding="utf-8")
    # Y SE BORRAN LAS QUE DEJARON DE SER PUBLICAS.
    #
    # Escribir las que corresponden no alcanza: una alerta que sale de la lista
    # —porque se descartó, o porque la dirección cambió qué estados se
    # publican— deja su página vieja en el disco, el flujo la empuja igual al
    # depósito público y **sigue viva en el sitio**. Se descubrió el 4/12/2026
    # al dejar de publicar las descartadas: el archivo de datos ya las había
    # soltado y las dieciséis páginas seguían ahí.
    publicables = {f"{una['id']}.html" for una in alertas}
    for vieja in carpeta.glob("*.html"):
        if vieja.name not in publicables:
            vieja.unlink()
            print(f"  baja del sitio: alerta/{vieja.name}")
    import metodo
    import prospectiva
    metodo.construir(SALIDA, FUNDACION, PUNTO_MEDIO, BANDAS)
    _cifras_publicas(alertas, metodo)
    # El horizonte necesita saber qué par (Estado, eje) tiene alerta vigente,
    # para que su figura lata igual que en la portada. No lo averigua solo: el
    # que lee los expedientes es este archivo.
    vivas = {(x["iso3"], x["eje"]) for x in alertas
             if x["estado"] in ("publicada", "curada")}
    prospectiva.construir(SALIDA, FUNDACION, NOMBRE, vivas)
    guia = SALIDA / "guia"
    guia.mkdir(exist_ok=True)
    (guia / "guia-femonoe.json").write_text(
        json.dumps(_catalogo(), ensure_ascii=False, indent=1), encoding="utf-8")
    # **Al final y no antes**: el mapa del sitio se arma mirando los archivos
    # que hay, así que tiene que correr cuando ya están todos —el método y el
    # horizonte los escriben las dos líneas de arriba—. Si corriera antes, el
    # mapa diría que esas páginas no existen.
    #
    # En el prototipo no se escribe: tendría direcciones que no son las del
    # sitio y le mandaría al buscador páginas que no se publican.
    if "--propuesta" not in sys.argv:
        _robots_y_mapa(alertas)
    print(f"Tablero escrito: {SALIDA / 'index.html'} · {len(PADRON)} Estados · "
          f"{len(vigentes)} alertas vigentes · mapa y fichas incluidos")


ESTILOS = """
  :root {
    --azul: @@color-azul@@; --fondo: @@color-fondo@@; --superficie: @@color-superficie@@;
    --linea: @@color-linea@@; --violeta: @@color-violeta@@;
    --violeta-claro: @@color-violeta-claro@@; --violeta-profundo: @@color-violeta-profundo@@;
    --acero: @@color-acero@@; --texto2: @@color-texto2@@; --naranja: @@color-naranja@@;
  }
  /* Fondo claro por defecto. El oscuro lo elige quien mira y se recuerda en su
     propio navegador: nunca se le impone. Misma paleta del manual, con el
     violeta claro, que es el que contrasta sobre oscuro. */
  :root[data-tema="oscuro"] {
    --azul: #DFE6EB; --fondo: #00121E; --superficie: #0A1620;
    --linea: rgba(198,198,197,.16); --violeta: #BA66EC; --violeta-claro: #8C00E0;
    --texto2: #9FB0BC;
    color-scheme: dark;
  }
  :root[data-tema="oscuro"] .eje.viva { color: #00121E; }
  :root[data-tema="oscuro"] svg.mapa .pais path,
  :root[data-tema="oscuro"] svg.mapa .pais .marca { fill: #13242F; }
  :root[data-tema="oscuro"] .celda img { border-color: var(--linea); }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--fondo); color: var(--azul);
    font-family: Inter, "Segoe UI", system-ui, sans-serif; font-weight: 500; line-height: 1.5;
  }

  /* Franja institucional, como la de SIWA, cerrada por la línea violeta. */
  .franja {
    display: flex; align-items: center; justify-content: space-between;
    flex-wrap: wrap; gap: 16px; padding: 12px 20px;
    background: var(--superficie); border-bottom: 3px solid var(--violeta);
  }
  .marca { display: flex; align-items: center; gap: 18px; }
  .marca a { display: block; line-height: 0; }
  .marca .logo { height: 54px; width: auto; }
  .marca .logo.oscuro { display: none; }
  :root[data-tema="oscuro"] .marca .logo.claro { display: none; }
  :root[data-tema="oscuro"] .marca .logo.oscuro { display: block; }
  .sep { width: 1px; height: 44px; background: rgba(0,18,30,.22); }
  .nombre { display: flex; align-items: center; gap: 10px; }
  .nombre .icono { width: 34px; height: 34px; }
  .franja h1 {
    font-size: 17px; margin: 0; font-weight: 700; letter-spacing: 2px; color: var(--violeta);
  }
  .franja small {
    display: block; color: var(--texto2); font-size: 10.5px; font-weight: 500;
    letter-spacing: .6px; text-transform: uppercase;
  }
  .franja-derecha {
    display: flex; align-items: center; gap: 18px; font-size: .8rem; color: var(--texto2);
  }
  .franja-derecha b { color: var(--azul); }
  /* Las que vencieron y esperan veredicto: se dicen, y se distinguen de las
     vigentes. Puestas el 20/12/2026, cuando la portada anunciaba cuatro en
     curso y dos habian vencido hacia uno y dos dias. */
  .franja-derecha .esperan { color: var(--texto2); }
  .franja-derecha .esperan b { color: var(--ambar, #b06a00); }
  @media (max-width: 760px) { .franja-derecha .esperan { display: none; } }
  .tema {
    border: 1px solid var(--linea); background: transparent; color: var(--texto2);
    font-family: inherit; font-size: .72rem; letter-spacing: .04em; padding: 5px 10px;
    cursor: pointer;
  }
  .tema:hover { border-color: var(--violeta); color: var(--azul); }
  .interno {
    border: 1px solid var(--linea); padding: 4px 10px; letter-spacing: .06em;
    text-transform: uppercase; font-size: .66rem;
  }

  main { max-width: 1180px; margin: 0 auto; padding: 0 16px 56px; }
  .bajada {
    font-size: 1.02rem; max-width: 62ch; margin: 26px 0 0;
    border-left: 3px solid var(--violeta); padding-left: 14px;
  }
  .estado {
    display: flex; flex-wrap: wrap; gap: 6px 26px; margin: 18px 0 0;
    color: var(--texto2); font-size: .84rem;
  }
  .estado b { color: var(--azul); }
  .estado .fuentes { border-left: 3px solid var(--violeta); padding-left: 8px; }
  .estado .fuentes.floja { border-left-color: var(--naranja); }
  h2 {
    font-weight: 700; font-size: .74rem; letter-spacing: .16em; text-transform: uppercase;
    color: var(--texto2); margin: 36px 0 14px; scroll-margin-top: 80px;
  }

  /* El mosaico entra primero; el mapa acompaña al costado. */
  .region { display: grid; gap: 18px; grid-template-columns: 1fr 340px; align-items: start; }
  .referencia {
    display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
    font-size: .82rem; color: var(--texto2); margin: -6px 0 14px;
  }
  .referencia .eje { display: inline-grid; width: 18px; height: 18px; }
  .referencia .naranja { display: inline-block; }
  .mosaico { display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(222px, 1fr)); }
  .celda {
    display: flex; align-items: center; gap: 10px; min-height: 64px; cursor: pointer;
    background: var(--superficie); border: 1px solid var(--linea); padding: 10px 12px;
  }
  .celda:hover, .celda:focus-visible { border-color: var(--violeta-claro); outline: none; }
  .celda.viva { border-color: var(--violeta); }
  .celda:target { border-color: var(--violeta); box-shadow: 0 0 0 3px rgba(140,0,224,.18);
    scroll-margin-top: 90px; }
  .celda img { flex: none; border: 1px solid var(--linea); object-fit: cover; }
  .quien { min-width: 0; }
  .quien b { display: block; font-size: .9rem; line-height: 1.25; }
  .quien small {
    display: block; color: var(--texto2); font-size: .72rem;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .luces { margin-left: auto; display: flex; gap: 4px; align-items: center; }
  .eje {
    width: 20px; height: 20px; display: grid; place-items: center; font-size: .66rem;
    font-weight: 700; color: var(--texto2); border: 1px solid var(--linea);
  }
  .eje.viva { color: #fff; background: var(--violeta); border-color: var(--violeta); }
  .naranja { width: 9px; height: 9px; border-radius: 50%; background: var(--naranja); margin-left: 3px; }

  .caja-mapa {
    background: var(--superficie); border: 1px solid var(--linea); padding: 12px;
    position: sticky; top: 16px;
  }
  svg.mapa { width: 100%; height: auto; display: block; }
  svg.mapa .pais path { fill: #E6EBEE; stroke: var(--acero); stroke-width: .5;
    vector-effect: non-scaling-stroke; }
  svg.mapa .pais .marca { fill: #E6EBEE; stroke: var(--acero); stroke-width: .8; }
  svg.mapa .pais:hover path, svg.mapa .pais:hover .marca { fill: var(--violeta-claro); }
  svg.mapa .pais.viva path, svg.mapa .pais.viva .marca { fill: var(--violeta); }
  .caja-mapa figcaption { color: var(--texto2); font-size: .72rem; margin-top: 8px; }

  .alertas { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); }
  .alerta { background: var(--superficie); border: 1px solid var(--linea); padding: 14px 16px; }
  .alerta header { display: flex; justify-content: space-between; gap: 12px; font-size: .82rem; }
  .alerta header span { color: var(--texto2); }
  .hecho { margin: 10px 0 8px; font-size: 1.02rem; line-height: 1.45; }
  /* La escala de Kent, dibujada. Siete pasos; el juicio ocupa el suyo y se lee. */
  .kent {
    display: flex; align-items: center; gap: 4px; margin: 0 0 10px;
    font-size: .64rem; color: var(--texto2);
  }
  .kent small { white-space: nowrap; letter-spacing: .04em; }
  .kent .paso {
    flex: 1; height: 12px; background: var(--linea); display: grid; place-items: center;
  }
  .kent .paso.aqui {
    flex: 3.2; height: 20px; background: var(--violeta); color: #fff; font-weight: 700;
    font-size: .68rem; letter-spacing: .02em; white-space: nowrap; padding: 0 6px;
  }
  :root[data-tema="oscuro"] .kent .paso.aqui { color: #00121E; }
  .pendiente { color: var(--texto2); }
  .meta { color: var(--texto2); font-size: .82rem; margin: 0 0 10px; }
  .grafico { margin: 0 0 10px; }
  svg.chispa { width: 100%; height: auto; display: block; }
  .grafico figcaption { color: var(--texto2); font-size: .72rem; margin-top: 4px; }
  .plazo { margin: 0 0 10px; }
  .riel { display: block; height: 6px; background: var(--linea); overflow: hidden; }
  .riel .lleno { display: block; height: 100%; background: var(--violeta); }
  .lleno.ocurrio { background: var(--violeta); }
  .lleno.no-ocurrio { background: var(--acero); }
  .lleno.sin-evidencia { background: var(--naranja); }
  .plazo small { display: block; color: var(--texto2); font-size: .74rem; margin-top: 4px; }
  .dos-voces { display: grid; grid-template-columns: 1fr 1fr; gap: 0; margin-top: 12px;
    border-top: 1px solid var(--linea); }
  .dos-voces > * { padding: 10px 12px 0; font-size: .82rem; color: var(--texto2); }
  .dos-voces > *:first-child { border-right: 1px solid var(--linea); padding-left: 0; }
  .dos-voces h4 {
    margin: 0 0 4px; font-size: .62rem; letter-spacing: .14em; text-transform: uppercase;
    color: var(--azul);
  }
  @media (max-width: 620px) {
    .dos-voces { grid-template-columns: 1fr; }
    .dos-voces > *:first-child { border-right: 0; border-bottom: 1px solid var(--linea);
      padding-bottom: 10px; padding-left: 12px; }
  }

  /* ---- El disenso en dos líneas, y el dictamen entero en su anexo ----
     Puesto el 19/12/2026 por orden de la dirección. En la página van dos
     líneas —qué sostiene el décimo hombre y qué contesta la casa—; el
     dictamen completo vive en el anexo, que es donde la regla 14 lo manda. */
  .dos-lineas { margin-top: 12px; border-top: 1px solid var(--linea); padding-top: 10px; }
  .voz { margin: 0 0 6px; font-size: .84rem; line-height: 1.5; color: var(--texto2); }
  .voz:last-child { margin-bottom: 0; }
  .voz b:first-child { color: var(--azul); }
  .voz.falta { color: var(--texto3, var(--texto2)); font-style: italic; }

  .anexo {
    margin: 26px 0 0; padding: 18px 20px 20px;
    border: 1px solid var(--linea); border-left: 3px solid var(--violeta-claro);
    border-radius: 3px; background: var(--fondo2, transparent);
  }
  .anexo h3 {
    margin: 0 0 6px; font-size: .74rem; letter-spacing: .12em;
    text-transform: uppercase; color: var(--azul);
  }
  .anexo h4 {
    margin: 18px 0 4px; font-size: .78rem; letter-spacing: .04em; color: var(--texto);
  }
  .anexo h5 { margin: 12px 0 4px; font-size: .72rem; color: var(--texto2); }
  .anexo p, .anexo li, .anexo dd { font-size: .84rem; line-height: 1.6; color: var(--texto2); }
  .anexo p { margin: 0 0 8px; }
  .anexo ul { margin: 0 0 8px; padding-left: 18px; }
  .anexo dl { margin: 0 0 8px; }
  .anexo dt { font-weight: 600; color: var(--texto); margin-top: 8px; font-size: .8rem; }
  .anexo dd { margin: 2px 0 0 0; padding-left: 12px;
    border-left: 1px solid var(--linea); }
  .anexo .nota, .anexo .procedencia { font-size: .76rem; font-style: italic; }
  .anexo .objeciones dt { font-style: normal; }
  .anexo .firma-anexo { margin-top: 16px; font-size: .74rem; color: var(--texto2); }
  @media (max-width: 620px) {
    .anexo { padding: 14px 14px 16px; }
    .anexo dd { padding-left: 8px; }
  }
  @media print {
    .anexo { break-inside: auto; border-left-width: 2px; }
    .anexo h3, .anexo h4 { break-after: avoid; }
  }
  .disenso {
    border-left: 3px solid var(--violeta-claro); padding-left: 10px; margin: 0;
    font-size: .82rem; color: var(--texto2);
  }
  .disenso.falta { border-left-color: var(--linea); }
  .panel { font-size: .78rem; color: var(--texto2); margin: 0 0 8px; }
  .reserva { font-size: .78rem; color: var(--azul); margin: 0 0 8px;
    border-left: 3px solid var(--acero); padding-left: 10px; }

  ul.bandas { list-style: none; margin: 0; padding: 0; }
  ul.bandas li {
    display: grid; grid-template-columns: 160px 1fr 140px; gap: 12px; align-items: center;
    padding: 7px 0; font-size: .84rem;
  }
  ul.bandas .banda { font-weight: 700; }
  ul.bandas .cuenta { color: var(--texto2); text-align: right; font-variant-numeric: tabular-nums; }

  ul.calendario { list-style: none; margin: 0; padding: 0; font-size: .86rem; }
  ul.calendario li {
    display: flex; gap: 12px; align-items: baseline; padding: 8px 0;
    border-bottom: 1px solid var(--linea);
  }
  ul.calendario .pais { color: var(--violeta); font-weight: 700; font-size: .78rem; }
  ul.calendario .que { color: var(--texto2); }
  .sello { margin-left: auto; font-size: .7rem; text-transform: uppercase; letter-spacing: .06em; }
  .sello.ok { color: var(--violeta); }
  .sello.porconf { color: var(--texto2); }
  .vacio { color: var(--texto2); }

  /* La ficha del Estado */
  #ficha {
    position: fixed; top: 0; right: 0; bottom: 0; width: 390px; max-width: 100%;
    background: var(--superficie); border-left: 3px solid var(--violeta); z-index: 8000;
    overflow-y: auto; padding: 18px 20px 40px; box-shadow: -18px 0 40px rgba(0,18,30,.14);
  }
  #ficha[hidden] { display: none; }
  #ficha h3 { margin: 0; font-size: 1.1rem; }
  #ficha .bloque { color: var(--texto2); font-size: .78rem; text-transform: uppercase;
    letter-spacing: .06em; }
  #ficha h4 { font-size: .7rem; letter-spacing: .14em; text-transform: uppercase;
    color: var(--texto2); margin: 22px 0 8px; }
  #ficha .item { border-left: 3px solid var(--linea); padding-left: 10px; margin-bottom: 10px;
    font-size: .86rem; }
  #ficha .item.viva { border-left-color: var(--violeta); }
  #ficha .item small { display: block; color: var(--texto2); font-size: .76rem; }
  #ficha .cerrar {
    position: absolute; top: 12px; right: 14px; background: transparent; border: 0;
    font-size: 24px; line-height: 1; color: var(--texto2); cursor: pointer; font-family: inherit;
  }
  #ficha .aSiwa { display: inline-block; margin-top: 16px; color: var(--violeta);
    font-size: .84rem; }

  footer {
    max-width: 1180px; margin: 0 auto; padding: 18px 16px 48px; font-size: .78rem;
    color: var(--texto2); border-top: 1px solid var(--linea);
  }
  footer a { color: var(--violeta); }

  @media (max-width: 900px) {
    .region { grid-template-columns: 1fr; }
    .caja-mapa { position: static; }
    svg.mapa { max-height: 420px; }
  }
  @media (max-width: 560px) {
    .marca .logo { height: 40px; }
    .sep { display: none; }
    .franja { padding: 10px 14px; gap: 10px; }
    ul.bandas li { grid-template-columns: 1fr; gap: 4px; }
    ul.bandas .cuenta { text-align: left; }
  }
  @media print { #ficha, .gf-lanzador, .gf-globo, .gf-pop { display: none !important; } }

  /* ---- Página de alerta · ruta A: el dictamen ---- */
  .dictamen { max-width: 860px; margin: 0 auto; padding: 34px 16px 60px; }
  .dictamen .sello {
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-size: .68rem;
    text-transform: uppercase; letter-spacing: .14em; color: var(--texto2);
  }
  .dictamen .sello b { color: var(--violeta); }
  .dictamen h2 {
    font-size: clamp(1.5rem, 4.2vw, 2.1rem); line-height: 1.2; margin: 14px 0 18px;
    font-weight: 700; max-width: 24ch; text-wrap: balance; color: var(--azul);
    letter-spacing: 0; text-transform: none;
  }
  .dictamen .kent { max-width: 580px; }
  .dictamen .resumen { color: var(--texto2); font-size: .84rem; margin: 10px 0 24px; }
  .dictamen .cuerpo {
    display: grid; grid-template-columns: 1.15fr .85fr; gap: 32px; align-items: start;
    border-top: 1px solid var(--linea); padding-top: 22px;
  }
  .dictamen .cuerpo p { margin: 0 0 12px; font-size: .94rem; }
  .dictamen .criterio {
    border-left: 3px solid var(--violeta-claro); padding-left: 12px; margin: 22px 0 0;
    font-size: .86rem; color: var(--texto2);
  }
  .salvedades { margin: 22px 0 26px; padding: 16px 18px; border-radius: 6px;
    background: color-mix(in srgb, var(--violeta) 6%, transparent);
    border-left: 4px solid var(--violeta); }
  .salvedades h4 { margin: 0 0 6px; font-size: .74rem; letter-spacing: .09em;
    text-transform: uppercase; color: var(--violeta); }
  .salvedades .porque { margin: 0 0 10px; font-size: .8rem; color: var(--texto2); }
  .salvedades ul { margin: 0; padding-left: 18px; }
  .salvedades .corregida { margin: 12px 0 0; font-size: .78rem; color: var(--texto2);
    border-top: 1px dashed var(--linea); padding-top: 10px; }
  .salvedades li { font-size: .84rem; margin-bottom: 8px; line-height: 1.5; }
  .disarm { margin: 26px 0 0; border-top: 1px solid var(--linea); padding-top: 18px; }
  .disarm h4 { margin: 0 0 10px; font-size: .74rem; letter-spacing: .09em;
    text-transform: uppercase; color: var(--texto2); }
  .disarm .observable { margin: 0 0 8px; font-size: .88rem; }
  .disarm .tecnicas { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
  .disarm .tecnica { font-size: .72rem; padding: 3px 8px; border-radius: 3px;
    border: 1px solid var(--violeta-claro); color: var(--violeta); }
  .disarm .salvedad { margin: 0 0 18px; font-size: .79rem; color: var(--texto2);
    border-left: 3px solid var(--linea); padding-left: 12px; }
  .disarm .credito { font-size: .7rem; color: var(--texto2); margin: 0; }
  .dictamen .volver { display: inline-block; margin-bottom: 18px; color: var(--violeta);
    font-size: .82rem; text-decoration: none; }
  .tira { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 26px;
    border-top: 1px solid var(--linea); padding-top: 18px; }
  .tira img { width: 22px; border: 1px solid var(--linea); opacity: .4; }
  .tira img.viva { opacity: 1; outline: 2px solid var(--violeta); }
  .leer { display: inline-block; margin-top: 4px; color: var(--violeta); font-size: .8rem;
    font-weight: 700; text-decoration: none; }
  @media (max-width: 720px) { .dictamen .cuerpo { grid-template-columns: 1fr; gap: 18px; } }

"""


PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<!-- Medicion. Es la MISMA etiqueta de la Fundacion que ya usa SIWA: una sola
     propiedad y un solo flujo para las tres plataformas, que se separan despues
     por nombre de host. Si la propiedad cambia, se cambia SOLO esta linea.
     * anonymize_ip: la IP del visitante se recorta antes de guardarse.
     * linker.domains nombra los CUATRO dominios de la casa. Sin eso, un salto
       entre plataformas crea un usuario nuevo y una sesion nueva, y el dato de
       que las plataformas se alimentan entre si no se podria demostrar.
     * El evento de entrada NO se dispara aca. La casa lo crea del lado de
       Analytics, como `siwa_entrada`, a partir de page_view y la direccion.
     * PENDIENTE DE LA DIRECCION: esto instala cookies de medicion; corresponde
       el aviso de privacidad y el consentimiento (Ley 25.326). -->
<script>
  window.FEMONOE_GA = "G-L9ZDDH81GB";
</script>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-L9ZDDH81GB"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', window.FEMONOE_GA, {
    anonymize_ip: true,
    linker: { domains: ['fundacionkent.org', 'siwa.fundacionkent.org',
                        'femonoe.fundacionkent.org', 'ysyry.fundacionkent.org'] }
  });
  // LIMPIA LA DIRECCION DESPUES DE QUE ANALYTICS LA LEYO.
  //
  // El enlace de la casa es `https://femonoe.fundacionkent.org/` y nada mas.
  // Lo largo lo agrega Google: cuando alguien llega desde otro dominio de la
  // Fundacion, el *linker* de Analytics pega un parametro `_gl` de unos cien
  // caracteres. Quien copia la direccion de la barra comparte ESO, y un enlace
  // asi parece roto o rastreador y se comparte menos.
  //
  // `gtag('config')` ya consumio el parametro arriba, de forma sincronica, asi
  // que sacarlo de la barra no rompe la medicion entre dominios: la sesion ya
  // quedo unida. Se saca SOLO `_gl`; los `utm_` se dejan, porque son la unica
  // manera de saber que campana trajo a alguien.
  try {
    var u = new URL(window.location.href);
    if (u.searchParams.has('_gl')) {
      u.searchParams.delete('_gl');
      history.replaceState(null, '', u.pathname + (u.search || '') + u.hash);
    }
  } catch (e) { /* una barra rara no justifica romper la pagina */ }
</script>
<title>FEMÓNOE · alerta temprana</title>
<meta name="description" content="Alerta temprana sobre los 33 Estados de América Latina y el Caribe. Cada alerta dice qué anuncia, con qué probabilidad y hasta cuándo, y el criterio con que se resuelve se fija al nacer.">
<!-- Cómo se ve el enlace al compartirse. La tarjeta la genera
     `herramientas/tarjeta_redes.py` con la paleta del manual: no es un PNG
     suelto que alguien dibujó una vez. -->
<meta property="og:type" content="website">
<meta property="og:site_name" content="FEMÓNOE · Fundación Sherman Kent">
<meta property="og:locale" content="es_AR">
<meta property="og:title" content="FEMÓNOE · alerta temprana para América Latina y el Caribe">
<meta property="og:description" content="Alerta temprana sobre los 33 Estados de América Latina y el Caribe. Cada alerta dice qué anuncia, con qué probabilidad y hasta cuándo, y el criterio con que se resuelve se fija al nacer.">
<link rel="canonical" href="https://femonoe.fundacionkent.org/">
<meta property="og:url" content="https://femonoe.fundacionkent.org/">
<meta property="og:image" content="@@tarjeta@@">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="FEMÓNOE · alerta temprana para América Latina y el Caribe">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="FEMÓNOE · alerta temprana para América Latina y el Caribe">
<meta name="twitter:description" content="Alerta temprana sobre los 33 Estados de América Latina y el Caribe. Cada alerta dice qué anuncia, con qué probabilidad y hasta cuándo, y el criterio con que se resuelve se fija al nacer.">
<meta name="twitter:image" content="@@tarjeta@@">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;700&display=swap">
<link rel="stylesheet" href="@@estilos@@">
</head>
<body>

<div class="franja">
  <div class="marca">
    <a href="@@fundacion@@" target="_blank" rel="noopener"
       title="Ir a la web de la Fundación Sherman Kent">
      <img class="logo claro" src="marca/fusk-lockup-color.svg" alt="Fundación Sherman Kent">
      <img class="logo oscuro" src="marca/fusk-lockup-blanco.svg" alt="Fundación Sherman Kent"></a>
    <div class="sep"></div>
    <a class="nombre" href="index.html" title="Volver a la portada de FEMÓNOE">
      <img class="icono" src="marca/femonoe-marca.svg" alt="">
      <div>
        <h1>FEMÓNOE</h1>
        <small>Alerta temprana · América Latina y el Caribe</small>
      </div>
    </a>
  </div>
  @@nav@@
  <div class="franja-derecha">
    <span><b>@@vigentes@@</b> alertas vigentes</span>@@esperan@@
    <span title="El detector evalúa el día de AYER, porque el de hoy todavía está incompleto y daría desvíos falsos. El robot corre cada dos horas.">Último día evaluado <b>@@corrida@@</b></span>
    <button type="button" id="tema" class="tema" aria-pressed="false">Fondo oscuro</button>
  </div>
</div>

<main>
  <section class="apertura">
    <div class="apertura-fondo" aria-hidden="true">@@mapa3@@</div>
    <div class="apertura-texto">
      <p class="sobre">Alerta temprana · América Latina y el Caribe</p>
      <h2>Los <em>33 Estados</em>, vigilados todos los días en
        <em>tres ejes</em>.</h2>
      <p class="bajada">Gobernabilidad, seguridad y entorno informativo. Cada
        alerta dice qué anuncia, con qué probabilidad y hasta cuándo. <b>El
        criterio con que se va a resolver se fija al nacer, antes de saber el
        resultado.</b></p>
      <div class="apertura-acciones">
        <a class="boton" href="metodo.html">Cómo se produce una alerta</a>
        <a class="boton hueco" href="horizonte.html">El horizonte</a>
      </div>
      <div class="pulso-caja">@@pulso@@</div>
    </div>
    <figure class="apertura-mapa">@@mapa@@
      <figcaption>En violeta, los Estados con alerta vigente, con un foco que late sobre cada uno. El foco gris y más lento marca al Estado donde <b>una señal pasó el umbral y todavía no hay alerta</b>: la máquina vio algo y nadie lo juzgó aún. @@focos@@ Los nodos unidos
        por líneas son las <a href="#zonas">zonas transfronterizas</a>: el nodo
        está en el centro de los Estados que la zona cruza, calculado de este
        mismo mapa, y <b>no pretende ser el lugar exacto de la zona</b>.
        El círculo señala a los Estados que no alcanzan tamaño de dibujo a esta
        escala. Contornos de Natural Earth 1:50 m, de dominio público.
        <b>Las Islas Malvinas integran la Argentina</b>, conforme la posición
        argentina que sigue la Fundación; el detalle, al pie.</figcaption>
    </figure>
  </section>

  <h2 id="mosaico" class="revela">Los 33 Estados</h2>
  <p class="referencia">
    <span class="eje viva">Gob</span> gobernabilidad ·
    <span class="eje viva">Seg</span> seguridad ·
    <span class="eje viva">Info</span> entorno informativo.
    La sigla se enciende cuando el Estado tiene alerta vigente en ese eje;
    <span class="naranja"></span> señala una alerta vencida sin evidencia suficiente
    para calificar. Cada Estado abre su ficha.</p>
  <div class="mosaico">@@celdas@@</div>

  <h2 id="zonas">Zonas transfronterizas</h2>
  @@zonas@@

  <h2 id="alertas" class="revela">Alertas</h2>
  @@aviso_alertas@@
  <div class="alertas">@@tarjetas@@</div>

  @@hechos@@

  <h2 id="marcador" class="revela">Marcador de aciertos</h2>
  @@bandas@@

  <h2 id="calendario">Calendario institucional</h2>
  <ul class="calendario">@@fechas@@</ul>

  <!-- **El recorrido y las tres cifras van al pie desde el 22/10/2026**, por
       resolución de la dirección. Estaban arriba, entre el mapa y el mosaico, y
       ahí se interponían entre lo que el lector vino a ver —los Estados, las
       alertas— y el camino para llegar. Al pie contestan a quien ya miró y se
       pregunta cómo se hizo y con qué respaldo, que es cuando la pregunta
       aparece de verdad. -->
  <ol class="recorrido">
    <li><b>La máquina señala</b> cuando una serie se sale de lo normal. No emite
      alertas: la alerta la escribe una persona.</li>
    <li><b>Dos analistas la leen sin verse.</b> Manda la banda más baja y el plazo
      más corto.</li>
    <li><b>El décimo hombre la impugna</b> con evidencia propia, y su dictamen se
      publica al lado del juicio.</li>
    <li><b>Al vencer se resuelve sola</b> contra el criterio fijado al nacer, y
      entra al marcador.</li>
  </ol>

  <!-- Tres tarjetas, y cada una contesta una pregunta de quien lee: con cuántos
       ojos está mirando, qué hay vigente ahora, y si le acierta. Había una
       cuarta —«Reglas de alerta · v1.0»— que contestaba una pregunta de la
       Oficina, y encima **duplicada**: la franja de arriba ya dice el último día
       evaluado y la página de método ya declara la versión de los umbrales. La
       dirección preguntó el 2/10/2026 para qué servía, y la respuesta honesta
       fue que para el lector no servía. -->
  <div class="estado">
    <div class="@@alerta_fuentes@@" title="El padrón de fuentes se revisa una vez por semana, los lunes. La fecha es la del último control, no la de hoy: si se atrasa, es que el control no corrió.">
      <span class="rotulo">Fuentes que respondieron</span>
      <span class="cifra">@@fuentes_cifra@@ <small>de @@fuentes_total@@ · control semanal del @@fuentes_fecha@@</small></span></div>
    <div title="El tope es de @@tope@@ alertas NUEVAS por semana (decisión de la dirección, 22/9/2026). No limita cuántas pueden estar vigentes al mismo tiempo: una alerta vigente es una que todavía no llegó a su fecha de resolución.">
      <span class="rotulo">Alertas vigentes</span>
      <span class="cifra">@@vigentes@@ <small>se abren hasta @@tope@@ nuevas por semana</small></span></div>
    <div title="Cada alerta se resuelve el día que vence, contra el criterio que se fijó al nacer. Mientras ninguna haya vencido no hay nada que puntuar.">
      <span class="rotulo">Marcador de aciertos</span>
      <span class="cifra">@@marca_cifra@@</span></div>

  </div>
</main>

<aside id="ficha" hidden aria-label="Ficha del Estado"></aside>

<script>
  /* La ficha de cada Estado. Los datos ya vienen en la página: no se pide nada
     a ningún servidor, y la ficha abre igual con el archivo en el escritorio. */
  window.FEMONOE = @@fichas@@;
  window.FEMONOE_FECHA = "@@hoy@@";
  (function () {
    var panel = document.getElementById("ficha");
    var esc = function (s) {
      return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    };
    function abrir(iso) {
      var f = window.FEMONOE[iso];
      if (!f) return;
      var h = '<button class="cerrar" aria-label="Cerrar la ficha">&times;</button>' +
        '<h3>' + esc(f.nombre) + '</h3><div class="bloque">' + esc(f.bloque) +
        ' · edición del ' + esc(window.FEMONOE_FECHA || '') + '</div>';
      // Una zona explica qué es; un Estado no hace falta que lo explique.
      if (f.que_es) { h += '<p class="que-es">' + esc(f.que_es) + '</p>'; }
      // El pulso del Estado, antes que nada: es lo que estaba latiendo en la
      // portada y tiene que seguir latiendo acá. El SVG viene armado de
      // Python; no se escapa porque lo genera la casa, no un tercero.
      if (f.pulso && f.pulso.length) {
        h += '<h4>Cómo viene</h4><div class="pulso-ficha">';
        f.pulso.forEach(function (x) {
          h += '<div class="fila' + (x.vivo ? ' viva' : '') + '">' +
            '<span class="rot">' + esc(x.eje) + (x.vivo ? ' <i>alerta vigente</i>' : '') +
            '</span>' + x.svg +
            '<small>' + esc(x.nombre) + ' · 90 días · máximo ' + esc(x.maximo) +
            ' · la línea punteada marca la mediana</small></div>';
        });
        h += '</div>';
      }
      // Los corredores comerciales de la zona. Van antes de las alertas porque
      // **no son una alerta**: Comtrade se actualiza por año, así que un cambio
      // entre corridas sería un artefacto del calendario de la fuente. Son
      // contexto permanente del cruce, y se dice.
      if (f.corredores && f.corredores.length) {
        h += '<h4>Corredores comerciales</h4>' +
          '<p class="de-donde">Diferencia entre lo que un Estado declara haber ' +
          'exportado al otro y lo que el otro declara haber importado de él, el ' +
          'mismo año. <b>No es una alerta</b>: la fuente se actualiza por año.</p>' +
          '<div class="corredores">';
        f.corredores.forEach(function (c) {
          var pct = (c.brecha_pct == null) ? '—' :
            (c.brecha_pct > 0 ? '+' : '') + Math.round(c.brecha_pct) + ' %';
          h += '<div class="corr' + (c.marcado ? ' marcado' : '') + '">' +
            '<b>' + esc(c.par) + '</b><span class="pct">' + esc(pct) + '</span>' +
            '<small>' + esc(c.de) + ' → ' + esc(c.a) +
            (c.sentido ? ' · ' + esc(c.sentido) : '') +
            (c.marcado ? ' · <i>lo señala SIWA</i>' : '') + '</small></div>';
        });
        h += '</div>';
        if (f.corredores_fuente && f.corredores_fuente.nombre) {
          h += '<p class="de-donde">Fuente: ' + esc(f.corredores_fuente.nombre) +
            ' · ' + esc(f.corredores_fuente.licencia || '') +
            (f.corredores_fuente.medido_en ?
              ' · medido el ' + esc(String(f.corredores_fuente.medido_en).slice(0, 10)) : '') +
            '</p>';
        }
      }
      h += '<h4>Alertas</h4>';
      if (!f.alertas.length) {
        h += '<p class="vacio">Sin alertas vigentes ni vencidas' +
          (f.que_es ? ' en esta zona' : '') + '.</p>';
      } else {
        f.alertas.forEach(function (a) {
          var viva = (a.estado === "publicada" || a.estado === "curada");
          h += '<div class="item' + (viva ? ' viva' : '') + '"><b>' + esc(a.eje) + '</b> — ' +
            esc(a.hecho) + '<small>' + esc(a.estado) +
            (a.probabilidad ? ' · ' + esc(a.probabilidad) : '') +
            (a.vence ? ' · vence ' + esc(a.vence) : '') +
            (a.resultado ? ' · ' + esc(a.resultado) : '') + '</small></div>';
        });
      }
      h += '<h4>Señales de los últimos días</h4>';
      if (!f.senales.length) {
        h += '<p class="vacio">Ninguna medición superó el umbral ' +
          (f.que_es ? 'de la zona' : 'del Estado') +
          ' en los últimos catorce días.</p>';
      } else {
        f.senales.forEach(function (s) {
          h += '<div class="item"><b>' + esc(s.fecha) + '</b> · ' + esc(s.eje) +
            '<small>' + esc(s.detalle) + ' — fuentes: ' + esc((s.familias || []).join(", ")) +
            '</small></div>';
        });
      }
      if (f.fechas.length) {
        h += '<h4>Calendario</h4>';
        f.fechas.forEach(function (e) {
          h += '<div class="item"><b>' + esc(e.fecha) + '</b> · ' + esc(e.titulo) +
            '<small>' + (e.confirmado ? 'confirmada' : 'sin confirmar') + '</small></div>';
        });
      }
      // Una zona no tiene página en SIWA: SIWA mide Estados. Omitir el enlace es
      // mejor que ofrecer uno que lleva a ninguna parte.
      if (f.siwa) {
        h += '<a class="aSiwa" href="' + esc(f.siwa) + '" target="_blank" rel="noopener">' +
          esc(f.nombre) + ' en SIWA: situación actual con cifras calificadas &nearr;</a>';
      }
      panel.innerHTML = h;
      panel.hidden = false;
      panel.querySelector(".cerrar").onclick = cerrar;
      panel.scrollTop = 0;
    }
    function cerrar() { panel.hidden = true; }
    document.addEventListener("click", function (ev) {
      // `data-iso` para un Estado, `data-zona` para una zona. Hasta el
      // 2/10/2026 sólo se leía la primera, así que las diez celdas de zona se
      // podían enfocar y tocar y no abrían nada.
      var celda = ev.target.closest(".celda");
      if (celda) { abrir(celda.dataset.iso || celda.dataset.zona); return; }
      var pais = ev.target.closest("svg.mapa .pais");
      if (pais) { abrir(pais.dataset.iso); return; }
      var zona = ev.target.closest("svg.mapa .zona");
      if (zona) { abrir(zona.dataset.zona); return; }
      if (!panel.hidden && !ev.target.closest("#ficha")) cerrar();
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") cerrar();
      if ((ev.key === "Enter" || ev.key === " ") && document.activeElement &&
          document.activeElement.classList.contains("celda")) {
        ev.preventDefault();
        abrir(document.activeElement.dataset.iso ||
              document.activeElement.dataset.zona);
      }
    });
    /* La guía lleva a #pais-XXX: ahí también se abre la ficha. */
    function porAncla() {
      var m = /^#pais-([A-Z]{3})$/.exec(location.hash || "");
      if (m) abrir(m[1]);
    }
    window.addEventListener("hashchange", porAncla);
    porAncla();
  })();
</script>

<script>
  (function () {
    var raiz = document.documentElement, boton = document.getElementById("tema");
    function poner(modo) {
      raiz.setAttribute("data-tema", modo);
      boton.textContent = modo === "oscuro" ? "Fondo claro" : "Fondo oscuro";
      boton.setAttribute("aria-pressed", modo === "oscuro" ? "true" : "false");
    }
    var guardado = null;
    try { guardado = localStorage.getItem("femonoe-tema"); } catch (e) { guardado = null; }
    poner(guardado === "oscuro" ? "oscuro" : "claro");
    boton.onclick = function () {
      var nuevo = raiz.getAttribute("data-tema") === "oscuro" ? "claro" : "oscuro";
      poner(nuevo);
      try { localStorage.setItem("femonoe-tema", nuevo); } catch (e) { /* sin memoria */ }
    };
  })();
</script>

<script defer src="guia/guia-femonoe.js"></script>

<footer>
  <b>Equipo de Análisis · Fundación Sherman Kent.</b>
  Página generada el @@hoy@@.
  Ninguna alerta se publica sin el dictamen del décimo hombre al lado ni sin la
  curaduría de la dirección. El naranja señala una sola cosa: alerta vencida sin
  evidencia suficiente para calificar.
  <p><b>Sobre el mapa.</b> Las Islas Malvinas se dibujan como parte de la Argentina:
  la Fundación tiene sede en la Argentina y sigue la posición argentina. Natural Earth
  —la fuente de todos estos contornos— clasifica al archipiélago como territorio en
  disputa administrado por el Reino Unido, y las Naciones Unidas lo tienen inscripto
  como territorio no autónomo con una disputa de soberanía pendiente de negociación
  entre ambos Estados. Ningún mapa es neutral en un territorio en disputa: dibujarlo de
  un lado, del otro u omitirlo son tres posiciones. Esta es la que toma este registro, y
  queda dicha.</p>
  @@pie_fundacion@@
  <a href="@@fundacion@@" target="_blank" rel="noopener">fundacionkent.org</a>
  <p>Programa libre bajo <a href="https://www.gnu.org/licenses/agpl-3.0.html"
  target="_blank" rel="noopener">AGPL-3.0</a> · código en
  <a href="https://github.com/fundacion-sherman-kent/femonoe" target="_blank"
  rel="noopener">github.com/fundacion-sherman-kent/femonoe</a>.
  Banderas de flag-icons (MIT); contornos de Natural Earth (dominio público).</p>
</footer>
<script>
  // Lo que llega a la vista, entra.
  //
  // **Por qué no usa `IntersectionObserver`.** Es la herramienta correcta para
  // esto, pero el 2/10/2026 no entregó una sola llamada en el entorno donde la
  // Oficina verifica, ni siquiera creada a mano sobre un elemento a la vista.
  // Puede ser una limitación de ese entorno y no del navegador del lector —
  // pero **una función que no se puede comprobar no se publica**. Un recorrido
  // sobre la posición de cada pieza es más tosco, se puede medir, y con unas
  // decenas de piezas no cuesta nada.
  //
  // El estado por defecto del sitio es «todo a la vista»: si este programa no
  // corre, no se pierde nada. La animación se agrega; nunca se resta.
  (function () {
    var piezas = [].slice.call(document.querySelectorAll(".revela"));
    if (!piezas.length) { return; }
    var pedido = false;
    function mirar() {
      pedido = false;
      var alto = window.innerHeight || document.documentElement.clientHeight;
      for (var i = piezas.length - 1; i >= 0; i--) {
        var r = piezas[i].getBoundingClientRect();
        // Entra cuando su borde superior cruza el 92 % de la pantalla: un poco
        // antes de llegar abajo del todo, para que no aparezca de golpe.
        //
        // **Sin exigir que siga a la vista.** La primera versión pedía además
        // `r.bottom > 0`, y entonces una pieza que se pasaba de largo sin haber
        // sido mirada —por un salto de ancla, por una vuelta atrás, por rodar
        // rápido— quedaba invisible para siempre. Una animación de entrada que
        // puede dejar una sección en blanco no es una animación: es un defecto.
        if (r.top < alto * 0.92) {
          piezas[i].classList.add("visible");
          piezas.splice(i, 1);          // entra una vez y se deja de mirar
        }
      }
      if (!piezas.length) {
        window.removeEventListener("scroll", pedir);
        window.removeEventListener("resize", pedir);
      }
    }
    // Sin `requestAnimationFrame`: el 2/10/2026 no se entregó de forma fiable
    // en el entorno donde la Oficina verifica, y una entrada que a veces no
    // ocurre deja secciones en blanco. El freno por tiempo es más tosco y se
    // puede medir. Con unas decenas de piezas, el costo es imperceptible.
    var ultimo = 0;
    function pedir() {
      var ahora = Date.now();
      if (pedido || ahora - ultimo < 80) { return; }
      ultimo = ahora;
      pedido = true;
      setTimeout(mirar, 0);
    }
    window.addEventListener("scroll", pedir, { passive: true });
    window.addEventListener("resize", pedir);
    mirar();
  })();
</script>
</body>
</html>
"""




PLANTILLA_ALERTA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<!-- Medicion. Es la MISMA etiqueta de la Fundacion que ya usa SIWA: una sola
     propiedad y un solo flujo para las tres plataformas, que se separan despues
     por nombre de host. Si la propiedad cambia, se cambia SOLO esta linea.
     * anonymize_ip: la IP del visitante se recorta antes de guardarse.
     * linker.domains nombra los CUATRO dominios de la casa. Sin eso, un salto
       entre plataformas crea un usuario nuevo y una sesion nueva, y el dato de
       que las plataformas se alimentan entre si no se podria demostrar.
     * El evento de entrada NO se dispara aca. La casa lo crea del lado de
       Analytics, como `siwa_entrada`, a partir de page_view y la direccion.
     * PENDIENTE DE LA DIRECCION: esto instala cookies de medicion; corresponde
       el aviso de privacidad y el consentimiento (Ley 25.326). -->
<script>
  window.FEMONOE_GA = "G-L9ZDDH81GB";
</script>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-L9ZDDH81GB"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', window.FEMONOE_GA, {
    anonymize_ip: true,
    linker: { domains: ['fundacionkent.org', 'siwa.fundacionkent.org',
                        'femonoe.fundacionkent.org', 'ysyry.fundacionkent.org'] }
  });
  // LIMPIA LA DIRECCION DESPUES DE QUE ANALYTICS LA LEYO.
  //
  // El enlace de la casa es `https://femonoe.fundacionkent.org/` y nada mas.
  // Lo largo lo agrega Google: cuando alguien llega desde otro dominio de la
  // Fundacion, el *linker* de Analytics pega un parametro `_gl` de unos cien
  // caracteres. Quien copia la direccion de la barra comparte ESO, y un enlace
  // asi parece roto o rastreador y se comparte menos.
  //
  // `gtag('config')` ya consumio el parametro arriba, de forma sincronica, asi
  // que sacarlo de la barra no rompe la medicion entre dominios: la sesion ya
  // quedo unida. Se saca SOLO `_gl`; los `utm_` se dejan, porque son la unica
  // manera de saber que campana trajo a alguien.
  try {
    var u = new URL(window.location.href);
    if (u.searchParams.has('_gl')) {
      u.searchParams.delete('_gl');
      history.replaceState(null, '', u.pathname + (u.search || '') + u.hash);
    }
  } catch (e) { /* una barra rara no justifica romper la pagina */ }
</script>
<title>@@pais@@ · @@eje@@ · FEMÓNOE</title>
<meta name="description" content="Una alerta de FEMÓNOE, con su probabilidad declarada, su plazo, el dictamen del décimo hombre y el criterio fijado al nacer.">
<!-- Cómo se ve el enlace al compartirse. La tarjeta la genera
     `herramientas/tarjeta_redes.py` con la paleta del manual: no es un PNG
     suelto que alguien dibujó una vez. -->
<meta property="og:type" content="website">
<meta property="og:site_name" content="FEMÓNOE · Fundación Sherman Kent">
<meta property="og:locale" content="es_AR">
<meta property="og:title" content="@@pais@@ · @@eje@@ · FEMÓNOE">
<meta property="og:description" content="Una alerta de FEMÓNOE, con su probabilidad declarada, su plazo, el dictamen del décimo hombre y el criterio fijado al nacer.">
<link rel="canonical" href="https://femonoe.fundacionkent.org/alerta/@@id@@.html">
<meta property="og:url" content="https://femonoe.fundacionkent.org/alerta/@@id@@.html">
<meta property="og:image" content="@@tarjeta@@">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="FEMÓNOE · alerta temprana para América Latina y el Caribe">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="@@pais@@ · @@eje@@ · FEMÓNOE">
<meta name="twitter:description" content="Una alerta de FEMÓNOE, con su probabilidad declarada, su plazo, el dictamen del décimo hombre y el criterio fijado al nacer.">
<meta name="twitter:image" content="@@tarjeta@@">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;700&display=swap">
<link rel="stylesheet" href="@@estilos@@">
</head>
<body>

<div class="franja">
  <div class="marca">
    <a href="@@fundacion@@" target="_blank" rel="noopener"
       title="Ir a la web de la Fundación Sherman Kent">
      <img class="logo claro" src="@@base@@marca/fusk-lockup-color.svg" alt="Fundación Sherman Kent">
      <img class="logo oscuro" src="@@base@@marca/fusk-lockup-blanco.svg" alt="Fundación Sherman Kent"></a>
    <div class="sep"></div>
    <a class="nombre" href="@@base@@index.html" title="Volver a la portada de FEMÓNOE">
      <img class="icono" src="@@base@@marca/femonoe-marca.svg" alt="">
      <div><h1>FEMÓNOE</h1><small>Alerta temprana · América Latina y el Caribe</small></div>
    </a>
  </div>
  @@nav@@
  <div class="franja-derecha">
    <button type="button" id="tema" class="tema" aria-pressed="false">Fondo oscuro</button>
  </div>
</div>

<main class="dictamen">
  <a class="volver" href="@@base@@index.html">&larr; Los 33 Estados</a>
  <div class="sello"><span>@@pais@@</span> · <span>@@eje@@</span> ·
    <b>@@estado@@</b> · <span>@@nace@@</span></div>
  @@descarte@@
  <h2>@@hecho@@</h2>
  @@banda@@
  <p class="resumen">@@resumen@@</p>

  @@salvedades@@

  <div class="cuerpo">
    <div>@@fundamento@@</div>
    <figure style="margin:0">@@chispa@@@@pie@@</figure>
  </div>

  @@plazo@@

  <p class="criterio"><b>Criterio de resolución, fijado al nacer la alerta.</b>
    @@criterio@@</p>

  @@disarm@@

  @@disenso@@

  @@vacios@@

  <div class="tira" title="Los 33 Estados; en violeta, el de esta alerta">@@tira@@</div>
</main>

<script>
  (function () {
    var raiz = document.documentElement, boton = document.getElementById("tema");
    function poner(modo) {
      raiz.setAttribute("data-tema", modo);
      boton.textContent = modo === "oscuro" ? "Fondo claro" : "Fondo oscuro";
      boton.setAttribute("aria-pressed", modo === "oscuro" ? "true" : "false");
    }
    var guardado = null;
    try { guardado = localStorage.getItem("femonoe-tema"); } catch (e) { guardado = null; }
    poner(guardado === "oscuro" ? "oscuro" : "claro");
    boton.onclick = function () {
      var nuevo = raiz.getAttribute("data-tema") === "oscuro" ? "claro" : "oscuro";
      poner(nuevo);
      try { localStorage.setItem("femonoe-tema", nuevo); } catch (e) { /* sin memoria */ }
    };
  })();</script>

<footer>
  <b>Equipo de Análisis · Fundación Sherman Kent.</b> Alerta @@id@@, página generada el @@hoy@@.

  @@pie_fundacion@@

  <p>Programa libre bajo <a href="https://www.gnu.org/licenses/agpl-3.0.html" target="_blank"
  rel="noopener">AGPL-3.0</a> · código en
  <a href="https://github.com/fundacion-sherman-kent/femonoe" target="_blank"
  rel="noopener">github.com/fundacion-sherman-kent/femonoe</a>.</p>
</footer>
<script>
  // Lo que llega a la vista, entra.
  //
  // **Por qué no usa `IntersectionObserver`.** Es la herramienta correcta para
  // esto, pero el 2/10/2026 no entregó una sola llamada en el entorno donde la
  // Oficina verifica, ni siquiera creada a mano sobre un elemento a la vista.
  // Puede ser una limitación de ese entorno y no del navegador del lector —
  // pero **una función que no se puede comprobar no se publica**. Un recorrido
  // sobre la posición de cada pieza es más tosco, se puede medir, y con unas
  // decenas de piezas no cuesta nada.
  //
  // El estado por defecto del sitio es «todo a la vista»: si este programa no
  // corre, no se pierde nada. La animación se agrega; nunca se resta.
  (function () {
    var piezas = [].slice.call(document.querySelectorAll(".revela"));
    if (!piezas.length) { return; }
    var pedido = false;
    function mirar() {
      pedido = false;
      var alto = window.innerHeight || document.documentElement.clientHeight;
      for (var i = piezas.length - 1; i >= 0; i--) {
        var r = piezas[i].getBoundingClientRect();
        // Entra cuando su borde superior cruza el 92 % de la pantalla: un poco
        // antes de llegar abajo del todo, para que no aparezca de golpe.
        //
        // **Sin exigir que siga a la vista.** La primera versión pedía además
        // `r.bottom > 0`, y entonces una pieza que se pasaba de largo sin haber
        // sido mirada —por un salto de ancla, por una vuelta atrás, por rodar
        // rápido— quedaba invisible para siempre. Una animación de entrada que
        // puede dejar una sección en blanco no es una animación: es un defecto.
        if (r.top < alto * 0.92) {
          piezas[i].classList.add("visible");
          piezas.splice(i, 1);          // entra una vez y se deja de mirar
        }
      }
      if (!piezas.length) {
        window.removeEventListener("scroll", pedir);
        window.removeEventListener("resize", pedir);
      }
    }
    // Sin `requestAnimationFrame`: el 2/10/2026 no se entregó de forma fiable
    // en el entorno donde la Oficina verifica, y una entrada que a veces no
    // ocurre deja secciones en blanco. El freno por tiempo es más tosco y se
    // puede medir. Con unas decenas de piezas, el costo es imperceptible.
    var ultimo = 0;
    function pedir() {
      var ahora = Date.now();
      if (pedido || ahora - ultimo < 80) { return; }
      ultimo = ahora;
      pedido = true;
      setTimeout(mirar, 0);
    }
    window.addEventListener("scroll", pedir, { passive: true });
    window.addEventListener("resize", pedir);
    mirar();
  })();
</script>
</body>
</html>
"""



# --------------------------------------------------------------------------
# El pulso de la región
# --------------------------------------------------------------------------
# Las mismas siglas que el mosaico. Acá la letra iba al lado del nombre entero,
# así que no era ilegible —pero dos siglas distintas para el mismo eje en la
# misma página es peor que una sola mala.
PULSO = [("gobernabilidad", "eventos_protesta", "Gob"),
         ("seguridad", "eventos_violencia", "Seg"),
         ("entorno informativo", "ooni_panel", "Info")]


# El mapa se dibuja una sola vez, en la apertura, y las otras dos apariciones
# lo reusan. La geometria de los 33 pesa unos 150 KB: repetirla tres veces
# hacia una portada de 465 KB sin agregar una sola linea de informacion.
_REUSO = ('<svg class="mapa" viewBox="0 0 420 560" role="img" '
          'aria-label="Mapa de los 33 Estados"><use href="#mapa-alc"/></svg>')


def _pulso(dias=90):
    """Cuánto registra la región, día por día, en cada eje.

    **Por qué va arriba.** Un tablero de alerta temprana que sólo muestra las
    alertas parece vacío cuando no hay ninguna, y eso es falso: la plataforma
    mide todos los días aunque no anuncie nada. El pulso muestra el trabajo que
    se hace cuando no pasa nada, que es la mayor parte del tiempo.

    Es la suma de los 33 Estados, sin normalizar: lo que se lee es el volumen
    de la región, no una tasa. Cada eje lleva su propia escala porque medir
    protestas y bloqueos con la misma vara no compara nada."""
    hoy = date.today()
    rango = [(hoy - timedelta(days=k)).isoformat() for k in range(dias - 1, -1, -1)]
    bloques = []
    for nombre, serie, sigla in PULSO:
        s = _serie_regional(serie, rango)
        if not any(s):
            continue
        tope = max(s) or 1
        ancho, alto = 100.0, 26.0
        paso = ancho / max(len(s) - 1, 1)
        puntos = " ".join(f"{i * paso:.2f},{alto - (v / tope) * alto:.2f}"
                          for i, v in enumerate(s))
        bloques.append(
            f'<li><span class="eje viva">{sigla}</span>'
            f'<span class="que">{nombre}</span>'
            f'<svg class="pulso construye" viewBox="0 0 {ancho} {alto}" '
            f'preserveAspectRatio="none" '
            f'role="img" aria-label="{nombre}, {dias} días">'
            f'<polygon points="0,{alto} {puntos} {ancho},{alto}"/>'
            f'<polyline points="{puntos}"/></svg>'
            f'<span class="cuenta">{int(s[-1]):g} hoy · máx {int(tope):g}</span></li>')
    if not bloques:
        return ""
    # **Acá iba el pie que explicaba el pulso** —la suma de los 33 Estados, la
    # escala propia de cada eje y que la plataforma mide todos los días—. La
    # dirección lo sacó el 21/10/2026. Lo que explicaba sigue siendo cierto y
    # vive en el comentario de arriba: cada eje lleva su propia escala y el
    # número es volumen regional, no tasa. Lo que cambió es que no se dice en
    # la portada.
    return f'<ul class="pulso-lista">{"".join(bloques)}</ul>'


def _serie_regional(nombre, rango):
    """La serie sumada de los 33, en el orden de fechas que se pide."""
    try:
        serie = {}
        with (SERIES / f"{nombre}.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                serie[r["fecha"]] = serie.get(r["fecha"], 0) + float(r["valor"] or 0)
    except (OSError, ValueError):
        return []
    return [serie.get(d, 0) for d in rango]

# ---------------------------------------------------------------------------
# EL ARRANQUE VA SIEMPRE AL FINAL DEL ARCHIVO. Si queda en el medio, lo que
# se define después no existe todavía cuando corre, y el error aparece como
# un NameError lejos de la causa. Pasó tres veces: 26/9, 27/9 y 1/10.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    construir()
