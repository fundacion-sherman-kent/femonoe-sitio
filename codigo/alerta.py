# -*- coding: utf-8 -*-
"""Ciclo de vida de una alerta de FEMÓNOE. Sin tokens: sólo ordena y controla.

La máquina detecta señales (detector.py). La alerta la escribe una persona, la
impugna el décimo hombre y la cura la dirección antes de publicarse.

  borrador  ->  panel ciego  ->  dictamen  ->  curada  ->  publicada  ->  vencida

Dos analistas leen la misma señal sin verse —analista-indicadores-femonoe y
analista-contexto-femonoe—, el décimo hombre impugna el resultado y la dirección
cura antes de publicar. Al consolidar el panel manda la banda más baja y el
plazo más corto.

  python alerta.py abrir 2026-09-20 1      abre el borrador de la señal n.º 1
  python alerta.py horizonte HTI seguridad abre desde el horizonte, sin señal
  python alerta.py tablero                 en qué anda cada alerta
  python alerta.py panel <id>              junta las dos lecturas en un juicio
  python alerta.py reservar <id> <motivo>  protege la identidad de la fuente
  python alerta.py revisar <id>            qué le falta para pasar de estado
  python alerta.py curar <id> [motivo]     la dirección la aprueba
  python alerta.py descartar <id> <motivo> la alerta no sale, y se anota por qué
  python alerta.py publicar <id>           sale al tablero
  python alerta.py vencer <id> ocurrio|no_ocurrio|sin_evidencia
  python alerta.py marcador                aciertos sobre alertas vencidas
"""
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colectores"))
from comun import RAIZ, padron  # noqa: E402

ALERTAS = RAIZ / "alertas"
CONF = json.loads((RAIZ / "umbrales.json").read_text(encoding="utf-8"))
NOMBRE = {p["iso3"]: p["nombre"] for p in padron()}
FIRMA = "Equipo de Análisis · Fundación Sherman Kent"
BANDAS = ["casi con certeza no", "muy improbable", "improbable", "posibilidades parejas",
          "probable", "muy probable", "casi con certeza"]

# El rango que `doctrina/lexico.md` §1 le asigna a cada banda. Está acá para
# **validar** cuando un analista escribe la banda con su rango al lado —que es
# la notación de la casa—, y no para andar tolerando cualquier cosa: si el
# rango no es el que corresponde a la banda, eso es una contradicción y se
# frena, no se adivina cuál de los dos quiso decir.
RANGOS = {"casi con certeza no": (1, 5), "muy improbable": (5, 20),
          "improbable": (20, 40), "posibilidades parejas": (40, 60),
          "probable": (60, 80), "muy probable": (80, 95),
          "casi con certeza": (95, 99)}


def leer_banda(crudo):
    """La banda de Kent que dice esta cadena, o el motivo por el que no se entiende.

    Devuelve `(banda, None)` si se entendió, o `(None, motivo)` si no.

    **Acepta la banda con su rango al lado** —«muy probable (80-95 %)»—, porque
    así la escribe la doctrina, y **comprueba que el rango sea el de esa banda**.
    Lo que no hace nunca es convertir una cadena que no entiende en un juicio:
    eso es lo que pasó el 13/10/2026 con el panel de México.
    """
    s = " ".join(str(crudo or "").split()).strip().lower().rstrip(".")
    if not s:
        return None, "vacía"
    if s in BANDAS:
        return s, None
    m = re.match(r"^(.*?)\s*\(\s*(\d{1,3})\s*[-–a]\s*(\d{1,3})\s*%?\s*\)$", s)
    if not m:
        return None, f"no es ninguna banda del léxico: «{str(crudo)[:60]}»"
    nombre, desde, hasta = m.group(1).strip(), int(m.group(2)), int(m.group(3))
    if nombre not in RANGOS:
        return None, f"no es ninguna banda del léxico: «{nombre[:60]}»"
    if (desde, hasta) != RANGOS[nombre]:
        return None, (f"la banda «{nombre}» y el rango que la acompaña se contradicen: "
                      f"el léxico le asigna {RANGOS[nombre][0]}-{RANGOS[nombre][1]} %, "
                      f"y escribió {desde}-{hasta} %")
    return nombre, None
RESULTADOS = {"ocurrio": "ocurrió", "no_ocurrio": "no ocurrió",
              "sin_evidencia": "vencida sin evidencia suficiente"}
FALTA = "COMPLETAR"


ES_ALERTA = re.compile(r"^\d{4}-\d{2}-\d{2}-[A-Z]{3}-[GSI]$")


def _sigla(eje):
    return {"gobernabilidad": "G", "seguridad": "S", "entorno informativo": "I"}[eje]


def _cargar(ident):
    f = ALERTAS / f"{ident}.json"
    if not f.exists():
        sys.exit(f"No existe la alerta {ident}")
    return json.loads(f.read_text(encoding="utf-8"))


def _guardar(a):
    ALERTAS.mkdir(exist_ok=True)
    (ALERTAS / f"{a['id']}.json").write_text(
        json.dumps(a, ensure_ascii=False, indent=1), encoding="utf-8")
    (ALERTAS / f"{a['id']}.md").write_text(tarjeta(a), encoding="utf-8")


def _todas():
    ALERTAS.mkdir(exist_ok=True)
    return sorted((json.loads(f.read_text(encoding="utf-8"))
                   for f in ALERTAS.glob("*.json") if ES_ALERTA.match(f.stem)),
                  key=lambda a: a["nace"])


def _nuevas_en_la_semana(hoy):
    """Tope de la dirección (22/9/2026): 5 alertas NUEVAS cada siete días.
    No limita cuántas pueden estar vigentes a la vez."""
    desde = hoy - timedelta(days=7)
    return [a for a in _todas() if desde < date.fromisoformat(a["nace"]) <= hoy]


def abrir(fecha, n):
    registro = json.loads((RAIZ / "senales" / f"{fecha}.json").read_text(encoding="utf-8"))
    senales = registro["senales"]
    if not 1 <= n <= len(senales):
        sys.exit(f"El {fecha} hubo {len(senales)} señales; pediste la {n}")
    s = senales[n - 1]
    hoy = date.today()
    previas = _nuevas_en_la_semana(hoy)
    tope = CONF.get("tope_semanal", 5)
    if len(previas) >= tope:
        sys.exit(f"Tope alcanzado: {len(previas)} alertas nuevas en los últimos siete días "
                 f"(el tope es {tope}). Para abrir otra, algo tiene que esperar.")
    ident = f"{fecha}-{s['iso3']}-{_sigla(s['eje'])}"
    if (ALERTAS / f"{ident}.json").exists():
        sys.exit(f"Ya existe {ident}")
    a = {
        "id": ident, "estado": "borrador", "nace": hoy.isoformat(),
        "firma": FIRMA,
        "iso3": s["iso3"], "pais": s.get("pais") or NOMBRE.get(s["iso3"], s["iso3"]),
        "eje": s["eje"],
        # Una alerta de zona nombra a la zona, y **no pierde de qué Estado salió
        # cada dato**: el reparto queda en el expediente. La zona es la unidad
        # de análisis, no una forma de borrar el origen.
        "zona": bool(s.get("zona")),
        "estados": s.get("estados"),
        "reparto": next((x.get("reparto") for x in s["senales"] if x.get("reparto")), None),
        "tambien_como_pais": s.get("tambien_como_pais"),
        "tambien_como_zona": s.get("tambien_como_zona"),
        # Capas 1 y 2: lo que trae la máquina. No se toca a mano.
        "senal": {"fecha": fecha, "orden": n, "hecho_duro": s["hecho_duro"],
                  "familias": s["familias"], "fuente_unica": s["fuente_unica"],
                  "umbrales_version": registro["umbrales_version"],
                  "umbrales_huella": registro["umbrales_huella"],
                  "detalle": [{"codigo": x.get("codigo"), "senal": x["senal"],
                               "familia": x["familia"], "valor": x.get("valor"),
                               "mediana": x.get("mediana"),
                               "detalle": x.get("detalle")} for x in s["senales"]]},
        # Capa 3: el juicio. Lo escribe el equipo de análisis.
        "juicio": {"hecho_anunciado": FALTA, "probabilidad": FALTA,
                   "confianza": FALTA, "plazo_dias": FALTA, "vence": FALTA,
                   "fundamento": FALTA},
        # Se fija al nacer, antes de saber el resultado. La capa 4 se calcula sola.
        "criterio_de_resolucion": FALTA,
        # Panel ciego: dos analistas leen la misma señal sin verse entre ellos.
        "panel": {"indicadores": None, "contexto": None, "divergencia": None},
        "dictamen": None,          # lo carga el décimo hombre
        "respuesta_de_la_oficina": FALTA,
        # Protección de fuente (dirección, 23/9/2026). La traza interna nunca se
        # borra: lo que se reserva es lo que sale publicado.
        "reserva": None,
        "curaduria": None,         # la dirección, antes de publicar
        "resultado": None,
    }
    if s["fuente_unica"]:
        a["rotulo"] = ("Fuente única: una sola familia de fuentes sostiene esta señal. "
                       "La credibilidad desciende y no sostiene confianza alta.")
    _guardar(a)
    otra = s.get("tambien_como_pais") or s.get("tambien_como_zona")
    if otra:
        print(f"  AVISO: esta señal también aparece como {', '.join(otra)} el mismo "
              "día y eje. Casi siempre es un solo hecho visto de dos maneras: "
              "**abrí una sola alerta**, la que mejor lo describa.")
    print(f"Abierta {ident} (borrador). Quedan {tope - len(previas) - 1} alertas nuevas "
          f"disponibles en la semana.")
    print(f"  {ALERTAS / (ident + '.md')}")



def abrir_horizonte(iso3, eje):
    """Abre una alerta desde el **horizonte** y no desde una señal del detector.

    **Por qué hace falta.** El detector atrapa desvíos: algo que se salió de lo
    normal. Pero un hecho anticipable no necesita salirse de nada. Haití tiene
    elección confirmada el 13 de diciembre y su eje de seguridad duplicó la
    mediana en noventa días, y **no produjo una sola señal en treinta días**,
    porque nada se disparó: el deterioro es la normalidad.

    Una plataforma de alerta temprana que sólo puede hablar cuando algo salta
    llega tarde a todo lo que estaba en el calendario. Esta vía existe para eso,
    y **se declara**: la alerta lleva `origen: horizonte` y nadie la confunde
    con una disparada por el detector.

    Lo que no cambia: el panel ciego, el disenso y la curaduría. La vía de
    entrada es distinta; el estándar del juicio es el mismo."""
    import prospectiva
    h = prospectiva.horizonte()
    estado = h["estados"].get(iso3)
    if not estado:
        sys.exit(f"{iso3} no tiene lectura en el horizonte.")
    tendencia = estado["ejes"].get(eje)
    if not tendencia:
        sys.exit(f"{iso3} no tiene lectura del eje «{eje}».")
    fechas = [e for e in h["calendario"] if e["iso3"] == iso3]
    hoy = date.today()
    previas = _nuevas_en_la_semana(hoy)
    tope = CONF.get("tope_semanal", 5)
    if len(previas) >= tope:
        sys.exit(f"Tope alcanzado: {len(previas)} alertas nuevas en siete días.")
    ident = f"{hoy.isoformat()}-{iso3}-{_sigla(eje)}"
    if (ALERTAS / f"{ident}.json").exists():
        sys.exit(f"Ya existe {ident}")
    a = {
        "id": ident, "estado": "borrador", "nace": hoy.isoformat(), "firma": FIRMA,
        "iso3": iso3, "pais": NOMBRE.get(iso3, iso3), "eje": eje,
        "origen": "horizonte",
        "senal": {
            "fecha": hoy.isoformat(), "orden": None, "hecho_duro": False,
            "familias": [tendencia.get("serie", "")], "fuente_unica": True,
            "umbrales_version": CONF["version"],
            "umbrales_huella": "no aplica · no la disparó el detector",
            "detalle": [{"codigo": "H-1", "senal": tendencia.get("serie"),
                         "familia": "hechos_gdelt",
                         "valor": tendencia.get("ahora"),
                         "mediana": tendencia.get("antes"),
                         "detalle": (f"Horizonte: {tendencia['lectura']}"
                                     + (f", {tendencia['cambio'] * 100:+.0f} %"
                                        if tendencia.get("cambio") is not None else "")
                                     + " entre los últimos 90 días y los 90 previos")}],
            "por_que_no_hubo_senal": (
                "El detector no produjo señal: no hay desvío que marcar porque "
                "el deterioro es sostenido, no repentino. Esta alerta no nace de "
                "un salto sino de una trayectoria más una fecha del calendario."),
        },
        "calendario": fechas,
        "juicio": {"hecho_anunciado": FALTA, "probabilidad": FALTA,
                   "confianza": FALTA, "plazo_dias": FALTA, "vence": FALTA,
                   "fundamento": FALTA},
        "criterio_de_resolucion": FALTA,
        "panel": {"indicadores": None, "contexto": None, "divergencia": None},
        "dictamen": None, "respuesta_de_la_oficina": FALTA,
        "reserva": None, "curaduria": None, "resultado": None,
        "rotulo": ("Nace del horizonte y no de una señal del detector: la "
                   "sostiene una trayectoria y una fecha del calendario, no un "
                   "desvío. Fuente única mientras lo sostenga una sola familia."),
    }
    _guardar(a)
    print(f"Abierta {ident} (borrador) · origen: horizonte")
    print(f"  {eje}: {tendencia['lectura']}"
          + (f" ({tendencia['cambio'] * 100:+.0f} %)"
             if tendencia.get("cambio") is not None else ""))
    for e in fechas:
        print(f"  calendario: {e['fecha']} · {e['titulo'][:56]} · "
              + ("confirmada" if e["confirmado"] else "sin confirmar"))
    print(f"  {ALERTAS / (ident + '.md')}")


def _pendientes(a):
    falta = []
    j = a["juicio"]
    for campo in ("hecho_anunciado", "probabilidad", "confianza", "plazo_dias",
                  "vence", "fundamento"):
        if str(j.get(campo)).startswith(FALTA):
            falta.append(f"juicio.{campo}"
                         + (" (lo fija el panel, no la publicación)"
                            if campo == "vence" else ""))
    if j.get("probabilidad") not in BANDAS and not str(j.get("probabilidad")).startswith(FALTA):
        falta.append("juicio.probabilidad no es una banda de Kent: " + " · ".join(BANDAS))
    if str(a["criterio_de_resolucion"]).startswith(FALTA):
        falta.append("criterio_de_resolucion (se fija al nacer, no al vencer)")
    panel = a.get("panel") or {}
    for quien in ("indicadores", "contexto"):
        if not panel.get(quien):
            falta.append(f"lectura del analista de {quien} (panel ciego)")
    if not a.get("dictamen"):
        falta.append("dictamen del décimo hombre")
    elif str(a["respuesta_de_la_oficina"]).startswith(FALTA):
        falta.append("respuesta_de_la_oficina al dictamen, objeción por objeción")
    return falta


def consolidar(ident):
    """Junta las dos lecturas del panel en un solo juicio, con una regla fija y
    escrita: **manda la banda más baja y el plazo más corto.** La más baja porque
    la casa no infla lo que anuncia; el más corto porque es el más exigente para
    ella misma. La diferencia no se esconde: queda anotada y se publica."""
    a = _cargar(ident)
    panel = a.get("panel") or {}
    # Cada analista escribe su lectura en su propio archivo, sin ver la del otro.
    # Acá se levantan las dos por primera y única vez: antes de este momento
    # nadie las tuvo juntas, que es lo que hace ciego al panel.
    for quien in ("indicadores", "contexto"):
        f = ALERTAS / f"{ident}-{quien}.json"
        if not panel.get(quien) and f.exists():
            panel[quien] = json.loads(f.read_text(encoding="utf-8"))
    a["panel"] = panel
    uno, dos = panel.get("indicadores"), panel.get("contexto")
    if not uno or not dos:
        falta = [q for q in ("indicadores", "contexto") if not panel.get(q)]
        sys.exit(f"Faltan lecturas del panel: {', '.join(falta)}. "
                 f"Se esperan en {ALERTAS}\\{ident}-<analista>.json, "
                 "escritas a ciegas.")
    # **«No hay alerta» es un resultado del panel, no un error de carga.**
    # La casa le pide a cada analista que, si la evidencia no sostiene un hecho
    # publicable, lo diga —es preferible a forzar uno—. Hasta el 5/10/2026 la
    # herramienta no sabía recibir esa respuesta: el analista de contexto de la
    # alerta de Haití escribió que no proponía anunciar nada y la consolidación
    # se cortó con «no es una banda de Kent». El panel no tenía cómo decir que
    # no, que es justamente lo que existe para poder decir.
    #
    # Un analista dice que no de dos maneras, las dos válidas: dejando la banda
    # vacía, o escribiendo `no_publicable: true`.
    # **«Dice que no» y «no se entiende» son dos cosas distintas, y antes eran
    # una sola.** El 13/10/2026 el analista de contexto escribió «muy probable
    # (80-95 %)» —la banda con el rango que le da la doctrina— y esto lo anotó
    # como que no había encontrado hecho publicable: el expediente decía que el
    # panel no emitía y daba como razón, textualmente, «muy probable
    # (80-95 %)». Una notación se volvió un veredicto de método.
    #
    # Un analista dice que no de dos maneras, las dos válidas y las dos
    # explícitas: dejando la banda **vacía**, o escribiendo `no_publicable:
    # true`. Cualquier otra cosa que no se entienda **no es un «no»: es un
    # error**, y frena acá con el texto a la vista para que una persona lo
    # arregle. El silencio es lo único que no se permite.
    def _dice_que_no(lectura):
        if lectura.get("no_publicable") is True:
            return True
        return not str(lectura.get("probabilidad") or "").strip()

    for q, lectura in (("indicadores", uno), ("contexto", dos)):
        if _dice_que_no(lectura):
            continue
        banda, motivo = leer_banda(lectura.get("probabilidad"))
        if motivo:
            sys.exit(f"{ident}: la banda del analista de {q} {motivo}.\n"
                     f"  No se consolida nada y el expediente queda como estaba.\n"
                     f"  Las bandas son las de doctrina/lexico.md §1: "
                     f"{', '.join(BANDAS)}.\n"
                     f"  Si el analista quiso decir que NO hay hecho publicable, eso se "
                     f"escribe con la banda vacía o con `no_publicable: true`.")
        lectura["probabilidad"] = banda

    negativos = [q for q, lec in (("indicadores", uno), ("contexto", dos))
                 if _dice_que_no(lec)]
    if negativos:
        # **Manda la lectura más conservadora**, que es la regla de la casa
        # llevada hasta el final: si la banda más baja gobierna, «ninguna» es
        # más baja que «casi con certeza no». Un analista ciego que no encuentra
        # hecho publicable frena la alerta; no la promedia.
        a["estado"] = "borrador"
        a["panel_sin_hecho"] = {
            "quienes": negativos,
            "por_que": [str((uno if q == "indicadores" else dos).get("probabilidad") or
                            "declaró no publicable")[:400] for q in negativos],
            "regla": ("Manda la lectura más conservadora. Si un analista ciego no "
                      "encuentra hecho publicable, el panel no emite: la alerta va a "
                      "la dirección para descartarse o para que se le encargue otra "
                      "pregunta, no al décimo hombre, que impugna alertas y no la "
                      "ausencia de una."),
            "fecha": date.today().isoformat(),
        }
        a["juicio"]["probabilidad"] = ""
        _guardar(a)
        print(f"{ident} · el panel NO emite.")
        print(f"  {', '.join(negativos)} no encontró hecho publicable.")
        otro = "contexto" if negativos == ["indicadores"] else "indicadores"
        if len(negativos) == 1:
            lec = uno if otro == "indicadores" else dos
            print(f"  {otro} sí propuso uno: «{str(lec.get('hecho_anunciado'))[:110]}…» "
                  f"({lec.get('probabilidad')}, confianza {lec.get('confianza')}).")
            print("  Los dos quedan en el expediente. **Decide la dirección**: descartar, "
                  "o encargar otra pregunta sobre la misma señal.")
        return

    # ══════════════════════════════════════════════════════════════════════
    # SI ANUNCIAN HECHOS DISTINTOS, NO SE MEZCLA NADA.
    #
    # La regla de la banda más baja y el plazo más corto vale **sobre el mismo
    # hecho**: es la casa siendo conservadora con su propio anuncio. Aplicada a
    # dos hechos distintos no conserva nada, fabrica: toma la banda de un hecho,
    # el plazo del otro y los cuelga de ninguno, porque `hecho_anunciado` sólo
    # se copia cuando los dos coinciden.
    #
    # LO QUE COSTÓ, medido el 1/12/2026 sobre dos alertas del mismo día: las dos
    # salieron de acá con banda, plazo y confianza puestos y con el hecho en
    # «COMPLETAR». Una de las dos llegó así hasta el momento de publicarse y lo
    # frenó un control de última hora. La Oficina la consolidó a mano sin
    # advertir que la herramienta ya había hecho lo mismo mal.
    #
    # Ahora la máquina **se niega a mezclar** y deja la elección donde
    # corresponde. No decide: detecta que no puede decidir, arma los dos
    # paquetes completos y frena. El que elige es quien tiene que elegir, y
    # cuando elige, la banda, el plazo y el criterio **viajan juntos con su
    # hecho** —que es la parte que a mano se hace mal—.
    if uno.get("hecho_anunciado") != dos.get("hecho_anunciado"):
        a["panel"]["divergencia"] = (
            "Los dos analistas **anunciaron hechos distintos**, así que no rige "
            "«manda la banda más baja»: esa regla compara el mismo hecho. La Oficina "
            "elige cuál se publica y por qué, y el décimo hombre impugna esa elección.")
        a["panel"]["mismo_hecho"] = False
        a["eleccion_pendiente"] = {
            "fecha": date.today().isoformat(),
            "regla": ("Se elige UNA de las dos formulaciones entera. La banda, el plazo, "
                      "la confianza y el criterio viajan con el hecho elegido: no se "
                      "toma la banda de uno con el plazo del otro."),
            "opciones": {q: {"hecho_anunciado": lec.get("hecho_anunciado"),
                             "probabilidad": lec.get("probabilidad"),
                             "confianza": lec.get("confianza"),
                             "plazo_dias": lec.get("plazo_dias")}
                         for q, lec in (("indicadores", uno), ("contexto", dos))},
            "como_se_resuelve": f"python alerta.py elegir {ident} <indicadores|contexto> \"<motivo>\"",
        }
        _guardar(a)
        print(f"{ident} · EL PANEL ANUNCIÓ HECHOS DISTINTOS. No se consolida.")
        for q, lec in (("indicadores", uno), ("contexto", dos)):
            print(f"  {q:12s} {lec.get('probabilidad'):18s} "
                  f"confianza {str(lec.get('confianza')):6s} "
                  f"{int(lec.get('plazo_dias') or 0):3d} días")
            print(f"               «{str(lec.get('hecho_anunciado'))[:120]}…»")
        print("  Elige la Oficina, con motivo escrito:")
        print(f"    python alerta.py elegir {ident} <indicadores|contexto> \"<motivo>\"")
        return

    menor = min(uno, dos, key=lambda x: BANDAS.index(x["probabilidad"]))
    confianzas = ["baja", "media", "alta"]
    j = a["juicio"]
    j["probabilidad"] = menor["probabilidad"]
    j["plazo_dias"] = min(int(uno["plazo_dias"]), int(dos["plazo_dias"]))
    j["confianza"] = min([uno.get("confianza", "baja"), dos.get("confianza", "baja")],
                         key=lambda c: confianzas.index(c) if c in confianzas else 0)
    for campo, clave in (("hecho_anunciado", "hecho_anunciado"),
                         ("fundamento", "fundamento")):
        if uno.get(clave) == dos.get(clave):
            j[campo] = uno.get(clave)
    if uno.get("criterio_de_resolucion") == dos.get("criterio_de_resolucion"):
        a["criterio_de_resolucion"] = uno.get("criterio_de_resolucion")
    # La divergencia se mide en dos planos, y el segundo es el que importa.
    # Coincidir en la banda no es coincidir: el 27/9/2026 los dos analistas de
    # la alerta de Cuba dijeron «muy probable» sobre **hechos distintos** —uno,
    # que la tasa de bloqueo se sostiene; el otro, que la mensajería sigue sin
    # bloquearse—, y el tablero lo mostró como acuerdo. Dos respuestas seguras
    # a dos preguntas distintas no son un acuerdo: son un panel sin pregunta.
    partes = []
    if uno["probabilidad"] != dos["probabilidad"]:
        partes.append(f"difirieron en la banda: indicadores dijo "
                      f"«{uno['probabilidad']}» y contexto, «{dos['probabilidad']}». "
                      "Rige la más baja")
    else:
        partes.append(f"coincidieron en la banda «{uno['probabilidad']}»")
    if uno.get("hecho_anunciado") != dos.get("hecho_anunciado"):
        partes.append("**anunciaron hechos distintos**, así que la coincidencia de "
                      "banda no es acuerdo. Indicadores anuncia: "
                      f"«{str(uno.get('hecho_anunciado'))[:180]}». Contexto anuncia: "
                      f"«{str(dos.get('hecho_anunciado'))[:180]}». La Oficina elige "
                      "cuál se publica y por qué, y el décimo hombre impugna esa "
                      "elección")
    a["panel"]["divergencia"] = "Los dos analistas " + "; ".join(partes) + "."
    a["panel"]["mismo_hecho"] = uno.get("hecho_anunciado") == dos.get("hecho_anunciado")
    # Foto de lo que propuso el panel, antes de que la dirección toque nada. Es
    # contra esta foto que se mide después qué corrige la curaduría.
    a["juicio_propuesto"] = {"probabilidad": j["probabilidad"], "plazo_dias": j["plazo_dias"],
                             "confianza": j["confianza"],
                             "hecho_anunciado": j.get("hecho_anunciado"),
                             "criterio_de_resolucion": a.get("criterio_de_resolucion")}
    a["reglas_aplicadas"] = _aplicar_reglas(a)
    # **El vencimiento lo fija el panel, y acá.** Va después de las reglas de
    # curaduría porque algunas ajustan el plazo, y antes de cualquier otra cosa
    # porque el plazo corre desde que se juzgó el hecho —la fecha de corte del
    # panel—, no desde el trámite posterior.
    #
    # Hasta el 22/10/2026 lo fijaba `publicar`, con `hoy + plazo_dias`. Eso
    # quería decir que una alerta aprobada que esperaba tres días para salir
    # **se llevaba su ventana tres días adelante**, en silencio; y cuando el
    # hecho anunciado nombra fechas propias —«entre el 23 de octubre y el 3 de
    # noviembre»— el vencimiento terminaba contradiciendo a la alerta misma. No
    # se notó antes porque las dos alertas de ese día se curaron y publicaron el
    # mismo día y las fechas coincidieron por casualidad.
    # **El vencimiento tambien viaja, y esta linea costo encontrarlo.** Hasta el
    # 9/12/2026 esta funcion prometia en su propio encabezado que el paquete
    # viajaba entero y despues recalculaba `vence` desde el dia de la eleccion,
    # tirando la fecha que el analista habia escrito. Medido ese dia sobre
    # `2026-12-02-GTM-S`: el analista de contexto fijo la ventana del criterio
    # entre el 9 y el 23/12 y puso `vence 2026-12-23`; la eleccion la movio al
    # 27/12. **La alerta quedaba vigente cuatro dias despues de que su propio
    # criterio dejara de poder resolverla** — y el criterio se fija al nacer y
    # no se corrige despues, que es la leccion del 17/11/2026. El plazo no es
    # una cuenta de dias: es el otro extremo de la ventana del criterio.
    if lec.get("vence"):
        j["vence"] = lec["vence"]
        j["vence_lo_fijo"] = f"el analista de {quien}, con el criterio"
        # **De donde se cuenta el plazo, que no es lo mismo que cuando se
        # fijo.** Los analistas cuentan los dias DESDE EL NACIMIENTO de la
        # alerta y lo escriben asi; la Oficina elige dias despues. Sin esta
        # distincion, `publicar` comparaba el plazo contra el dia de la
        # eleccion y se negaba a publicar las dos alertas del 9/12/2026: para
        # Guatemala leia 18 dias desde el 9/12, o sea el 27, contra el 23 que
        # habia fijado el analista contando desde el 5. Las dos cuentas eran
        # correctas y median cosas distintas.
        j["plazo_contado_desde"] = a.get("nace") or date.today().isoformat()
    else:
        j["vence"] = (date.today() + timedelta(days=int(j["plazo_dias"]))).isoformat()
        j["vence_lo_fijo"] = "la Oficina: el analista no escribio fecha de vencimiento"
        j["plazo_contado_desde"] = date.today().isoformat()
    j["vence_fijado_el"] = date.today().isoformat()
    # **`elegir` NO ESCRIBIA `plazo_contado_desde` Y `panel` SI.** Las dos
    # puertas consolidan lo mismo y una se olvidaba del campo, de modo que
    # `publicar` caia al respaldo -contar desde el dia en que se asento el
    # panel- y frenaba alertas correctas. Las cuatro del 30 y 31/12/2026
    # salieron por esta puerta y ninguna traia el campo. Ahora lo pone la
    # misma funcion en las dos, y sale de la ventana del criterio.
    corregido = _fijar_plazo_con_la_ventana(a, j)
    fuera = _vence_fuera_de_la_ventana(a.get("criterio_de_resolucion") or "", j["vence"])
    _guardar(a)
    print(f"{ident}: panel consolidado · {j['probabilidad']} · confianza {j['confianza']} "
          f"· {j['plazo_dias']} días · vence {j['vence']}")
    if corregido:
        print(f"  corregido: {corregido}")
    for r in a["reglas_aplicadas"]:
        print(f"  regla de curaduría aplicada: {r}")
    print("  " + a["panel"]["divergencia"])
    falta = _pendientes(a)
    for f in falta:
        print(f"  falta: {f}")


def disenso(ident):
    """Entra el dictamen del décimo hombre al expediente, sin que nadie lo copie.

    **POR QUE EXISTE.** La lectura de cada analista entra por `consolidar`, que
    la copia entera y se queja si falta algo. El dictamen no tenia ese paso:
    hasta el 9/12/2026 alguien lo pegaba a mano desde `-dictamen.json` al campo
    `dictamen` del expediente. Es la tercera vez en el dia que aparece el mismo
    molde —el 1/12 fue un hecho que no se copio, hoy fue el vencimiento que no
    viajaba y la banda sin formato declarado—, y el molde es siempre el mismo:
    **lo que se copia a mano se copia mal el dia que nadie mira.**

    No juzga y no toca el juicio. Solo copia, avisa si el veredicto pide mover
    la banda, y deja constancia.
    """
    a = _cargar(ident)
    f = ALERTAS / f"{ident}-dictamen.json"
    if not f.exists():
        sys.exit(f"No esta el dictamen. Falta `{f.name}`: "
                 f"corré antes `python encargo.py {ident} decimo` y mandalo al puesto.")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"`{f.name}` no parsea: {e}. No se copia un dictamen a medias.")
    faltan = [k for k in ("veredicto", "tesis_contraria", "evidencia",
                          "defectos_del_criterio", "que_se_pierde_si_no_sale",
                          "vacios_declarados") if not d.get(k)]
    if faltan:
        sys.exit(f"El dictamen no trae: {', '.join(faltan)}. "
                 f"El disenso incompleto no entra al expediente.")
    # **El dictamen viejo no se pisa: se guarda al lado.** `a["dictamen"] = d`
    # borraba el anterior sin decir nada, y una alerta puede recibir un segundo
    # disenso cuando aparece un hecho que el expediente no tenia —le paso a
    # `2026-11-27-VEN-G` el 9/12/2026, con el cierre del periodo de sesiones de
    # la Asamblea venezolana—. Perder el primero seria borrar la objecion que ya
    # se respondio y la respuesta que la Oficina le dio. Es el septimo caso del
    # mismo molde en dos dias: un campo con dos escritores y uno que reescribe.
    # La comparacion NO puede ser por firma: los dos dictamenes salen del mismo
    # puesto y la firma es la misma. Se comparo asi la primera vez y el guardado
    # no se activo: el primer dictamen se piso igual, y se recupero de una copia
    # hecha a mano. **La unica comparacion que sirve es el contenido entero.**
    previo = a.get("dictamen")
    if previo and previo != d:
        a.setdefault("dictamenes_previos", []).append(previo)
        print(f"  el dictamen anterior queda guardado: ya van "
              f"{len(a['dictamenes_previos']) + 1} sobre esta alerta")
    a["dictamen"] = d
    _registrar(a, "disenso", f"veredicto {d.get('veredicto')}")
    _guardar(a)
    ver = str(d.get("veredicto") or "")
    print(f"{ident}: dictamen incorporado · veredicto {ver}")
    if d.get("probabilidad_alternativa"):
        print(f"  el décimo hombre propone otra banda: {d['probabilidad_alternativa']}")
        print(f"  la que lleva el juicio adoptado: {(a.get('juicio') or {}).get('probabilidad')}")
    n = d.get("defectos_del_criterio")
    if isinstance(n, (list, tuple)):
        print(f"  defectos del criterio señalados: {len(n)}")
    for x in _pendientes(a):
        print(f"  falta: {x}")


def elegir(ident, quien, motivo):
    """La Oficina elige una de las dos formulaciones, y el paquete viaja entero.

    EL JUICIO LO HACE UNA PERSONA; ESTA FUNCION SOLO IMPIDE QUE SE PIERDA ALGO
    AL COPIARLO. Cuando los dos analistas ciegos anuncian hechos distintos,
    elegir es un acto de criterio y la casa no lo automatiza. Lo que si se
    automatiza es lo de alrededor: que la banda, el plazo, la confianza, el
    fundamento y el criterio de resolucion se copien **juntos y del mismo
    analista**, que el motivo sea obligatorio, y que quede la foto de lo que el
    panel propuso antes de que nadie toque nada.

    Hecho a mano, eso es justamente donde se cuela el error: el 1/12/2026 la
    Oficina eligio bien en dos alertas y en una de ellas dejo el hecho sin
    copiar, que llego asi hasta el momento de publicarse.
    """
    a = _cargar(ident)
    if quien not in ("indicadores", "contexto"):
        sys.exit("Se elige «indicadores» o «contexto».")
    if not str(motivo or "").strip():
        sys.exit("El motivo es obligatorio: queda publicado al lado del juicio, y es "
                 "lo que el décimo hombre impugna.")
    lec = (a.get("panel") or {}).get(quien)
    if not lec:
        sys.exit(f"No está la lectura de {quien}. Corré antes: python alerta.py panel {ident}")
    j = a.setdefault("juicio", {})
    for campo in ("hecho_anunciado", "probabilidad", "confianza", "plazo_dias", "fundamento"):
        if lec.get(campo) not in (None, ""):
            j[campo] = lec[campo]
    if lec.get("criterio_de_resolucion"):
        a["criterio_de_resolucion"] = lec["criterio_de_resolucion"]
    # **El vencimiento tambien viaja, y esta linea costo encontrarlo.** Hasta el
    # 9/12/2026 esta funcion prometia en su propio encabezado que el paquete
    # viajaba entero y despues recalculaba `vence` desde el dia de la eleccion,
    # tirando la fecha que el analista habia escrito. Medido ese dia sobre
    # `2026-12-02-GTM-S`: el analista de contexto fijo la ventana del criterio
    # entre el 9 y el 23/12 y puso `vence 2026-12-23`; la eleccion la movio al
    # 27/12. **La alerta quedaba vigente cuatro dias despues de que su propio
    # criterio dejara de poder resolverla** — y el criterio se fija al nacer y
    # no se corrige despues, que es la leccion del 17/11/2026. El plazo no es
    # una cuenta de dias: es el otro extremo de la ventana del criterio.
    if lec.get("vence"):
        j["vence"] = lec["vence"]
        j["vence_lo_fijo"] = f"el analista de {quien}, con el criterio"
    else:
        j["vence"] = (date.today() + timedelta(days=int(j["plazo_dias"]))).isoformat()
        j["vence_lo_fijo"] = "la Oficina: el analista no escribio fecha de vencimiento"
    j["vence_fijado_el"] = date.today().isoformat()
    # **`elegir` NO ESCRIBIA `plazo_contado_desde` Y `panel` SI.** Las dos
    # puertas consolidan lo mismo y una se olvidaba del campo, de modo que
    # `publicar` caia al respaldo -contar desde el dia en que se asento el
    # panel- y frenaba alertas correctas. Las cuatro del 30 y 31/12/2026
    # salieron por esta puerta y ninguna traia el campo. Ahora lo pone la
    # misma funcion en las dos, y sale de la ventana del criterio.
    corregido = _fijar_plazo_con_la_ventana(a, j)
    fuera = _vence_fuera_de_la_ventana(a.get("criterio_de_resolucion") or "", j["vence"])
    # **LA ELECCION ANTERIOR NO SE PISA: SE GUARDA AL LADO.** Es el octavo caso del
    # mismo molde -un campo con dos escritores y uno que reescribe-, y el septimo
    # fue el campo `dictamen`, cuatro lineas de codigo mas abajo. Hallado el
    # 30/12/2026 al ir a corregir la eleccion de `2026-12-11-BLZ-S`: la Oficina la
    # habia resuelto sobre una cuenta mal leida -«cuatro aplicaciones» donde el
    # documento decia seis- y el decimo hombre la impugno por eso mismo. Rehacerla
    # habria borrado la eleccion errada, que es **la prueba de la objecion que la
    # Oficina tiene que responder**. Una correccion que borra lo que corrige deja
    # el expediente mas pobre que antes, y el libro de curaduria no alcanza: ahi
    # queda el motivo recortado a 160 caracteres, no la elección entera.
    if corregido:
        print(f"  corregido: {corregido}")
    previa = a.get("eleccion_de_la_oficina")
    if previa:
        a.setdefault("elecciones_previas", []).append(previa)
        print(f"  la elección anterior queda guardada: ya van "
              f"{len(a['elecciones_previas']) + 1} sobre esta alerta")
    a["eleccion_de_la_oficina"] = {
        "fecha": date.today().isoformat(),
        "se_adopta": f"la formulación del analista de {quien}",
        "motivo_breve": motivo.strip(),
        "banda_que_viaja": (f"La del hecho adoptado: {j.get('probabilidad')}, confianza "
                            f"{j.get('confianza')}, vence {j.get('vence')}."),
    }
    a.pop("eleccion_pendiente", None)
    a["juicio_propuesto"] = {"probabilidad": j.get("probabilidad"),
                             "plazo_dias": j.get("plazo_dias"),
                             "confianza": j.get("confianza"),
                             "hecho_anunciado": j.get("hecho_anunciado"),
                             "criterio_de_resolucion": a.get("criterio_de_resolucion")}
    a["reglas_aplicadas"] = _aplicar_reglas(a)
    _registrar(a, "elegir", f"{quien}: {motivo.strip()[:160]}")
    _guardar(a)
    print(f"{ident}: se adopta {quien} · {j.get('probabilidad')} · confianza "
          f"{j.get('confianza')} · {j.get('plazo_dias')} días · vence {j.get('vence')}")
    if fuera:
        print(f"  ATENCION: {fuera}")
    for r in a["reglas_aplicadas"]:
        print(f"  regla de curaduría aplicada: {r}")
    for f in _pendientes(a):
        print(f"  falta: {f}")


MESES_DEL_CRITERIO = ("enero", "febrero", "marzo", "abril", "mayo", "junio",
                      "julio", "agosto", "septiembre", "octubre", "noviembre",
                      "diciembre")


def _cierre_del_criterio(criterio):
    """Solo el CIERRE de la ventana, y acepta que la apertura no sea una fecha.

    **ESTE ES EL LECTOR VIEJO, Y SE CONSERVA TAL CUAL A PROPOSITO.** El
    1/1/2027, al escribir `_ventana_del_criterio` -que necesita las dos puntas
    y por lo tanto exige que las dos sean fechas-, se lo uso tambien para este
    control y se midio el resultado antes de empujar: SIETE alertas perdieron
    su cierre, porque sus criterios escriben la apertura sin fecha -«entre la
    sancion de la norma y el 3 de noviembre de 2026»- y el lector estricto no
    las ve. Haiti del 2/10, Mexico del 13/10, Colombia del 15/10, Belice del
    11/11, Venezuela del 27/11, Honduras del 9/12 y Venezuela del 29/12.

    Habria sido apagar un control que funciona para encender otro. Son dos
    preguntas distintas y cada una necesita lo suyo: para saber si el
    vencimiento cae donde cierra el acto alcanza con el cierre, y ahi conviene
    leer todo lo que se pueda; para contar el largo de la ventana hacen falta
    las dos puntas, y ahi hay que exigirlas.
    """
    plano = unicodedata.normalize("NFKD", (criterio or "").lower())
    plano = "".join(c for c in plano if not unicodedata.combining(c))
    cierre = None
    pat = r"(?:entre el|entre|del)\s.{0,60}?\s(?:y el|al|y)\sDIA"
    for texto, arma in (
            (pat.replace("DIA", r"(\d{1,2}) de ([a-z]+) de (20\d\d)"),
             lambda g: date(int(g[2]), MESES_DEL_CRITERIO.index(g[1]) + 1, int(g[0]))
             if g[1] in MESES_DEL_CRITERIO else None),
            (pat.replace("DIA", r"(20\d\d)-(\d\d)-(\d\d)"),
             lambda g: date(int(g[0]), int(g[1]), int(g[2])))):
        for m in re.finditer(texto, plano):
            try:
                f = arma(m.groups())
            except (ValueError, IndexError):
                f = None
            if f and (cierre is None or f > cierre):
                cierre = f
    return cierre


def _ventana_del_criterio(texto):
    """Las DOS puntas de la ventana del acto, o None si el criterio no la escribe.

    **Antes devolvia una sola punta, y por eso hubo que escribirla de nuevo.**
    Hasta el 1/1/2027 esta lectura vivia adentro de `_vence_fuera_de_la_ventana`
    y sacaba unicamente el CIERRE, que es lo unico que aquel control compara.
    La apertura estaba en la misma frase y se tiraba. El 1/1/2027 hizo falta:
    resulto ser el unico dato escrito en el expediente que dice DESDE CUANDO se
    cuenta el plazo, y sin el `publicar` comparaba el plazo contra el dia en que
    el panel quedo asentado, que es una fecha de tramite que el lector no ve.

    **Entiende la ventana solo cuando el criterio la escribe como la pide el
    control c2** -«entre el A y el B», «del A al B»-, igual que antes, y por el
    mismo motivo: un control que adivina marca en falso, y un control que marca
    en falso se empieza a ignorar.

    De varias ventanas se queda con la que cierra mas tarde, que es la del acto
    cuando el criterio nombra tambien la fecha de quien resuelve.
    """
    plano = unicodedata.normalize("NFKD", (texto or "").lower())
    plano = "".join(c for c in plano if not unicodedata.combining(c))
    LARGA = r"(\d{1,2}) de ([a-z]+) de (20\d\d)"
    CORTA = r"(20\d\d)-(\d\d)-(\d\d)"

    def _larga(g):
        return (date(int(g[2]), MESES_DEL_CRITERIO.index(g[1]) + 1, int(g[0]))
                if g[1] in MESES_DEL_CRITERIO else None)

    def _corta(g):
        return date(int(g[0]), int(g[1]), int(g[2]))

    pares = []
    for abre_pat, abre_arma in ((LARGA, _larga), (CORTA, _corta)):
        for cierra_pat, cierra_arma in ((LARGA, _larga), (CORTA, _corta)):
            pat = (r"(?:entre el|entre|del)\s+" + abre_pat
                   + r"\s+(?:y el|al|y)\s+" + cierra_pat)
            for m in re.finditer(pat, plano):
                g = m.groups()
                try:
                    abre, cierra = abre_arma(g[:3]), cierra_arma(g[3:6])
                except (ValueError, IndexError):
                    continue
                if abre and cierra and abre <= cierra:
                    pares.append((abre, cierra))
    return max(pares, key=lambda p: p[1]) if pares else None


def _fijar_plazo_con_la_ventana(a, j):
    """Hace que `plazo_dias` DIGA la ventana del criterio, en vez de opinar sobre ella.

    **EL HALLAZGO DEL 1/1/2027, Y ESTA MEDIDO.** De las siete alertas cuyo
    enunciado escribe la ventana, el vencimiento coincide con el cierre de esa
    ventana en SIETE de siete. `plazo_dias` coincide con el largo de la misma
    ventana en DOS de siete: Brasil del 9/12 (14) y Belice del 11/12 (21)
    aciertan; Colombia del 11/12 dice 20 sobre una ventana de 10, Paraguay del
    12/12 dice 21 sobre 15, Panama del 24/12 dice 15 sobre 16, Cuba del 29/12
    dice 21 sobre 20 y Venezuela del 29/12 dice 21 sobre 22.

    No son errores de los analistas: es que `plazo_dias` NUNCA TUVO DEFINICION
    EN LA CASA. Cada puesto contaba desde donde le parecia -unos desde el
    nacimiento de la alerta, otros desde el primer dia de su propia ventana,
    inclusivo o exclusivo- y la prueba mas limpia esta en Panama del 24/12: los
    dos analistas escribieron el MISMO vencimiento para la MISMA ventana y uno
    puso 16 dias y el otro 15.

    **ASI QUE DEJA DE SER UNA AFIRMACION Y PASA A SER UNA CUENTA.** Donde el
    criterio escribe su ventana, el plazo es el largo de esa ventana contando
    las dos puntas, que es lo unico que un lector puede verificar: cuenta los
    dias entre las dos fechas del enunciado y le tienen que dar. Asi no puede
    contradecir al vencimiento, porque los dos salen del mismo lugar.

    **EL VENCIMIENTO NO SE TOCA NUNCA ACA.** Ese si es el juicio -lo escribio
    el analista con el criterio y se fija al nacer-. Lo que se corrige es el
    numero que lo describe, que no aparece ni en el enunciado ni en el criterio
    de resolucion y que el lector ve al lado de ellos.

    Donde el criterio no escribe la ventana -el estilo anterior al 9/12/2026-
    no hace nada y rige lo de antes.
    """
    fuente = a.get("criterio_de_resolucion") or ""
    ventana = _ventana_del_criterio(fuente)
    if ventana is None:
        ventana = _ventana_del_criterio(j.get("hecho_anunciado") or "")
        fuente = "el enunciado"
    else:
        fuente = "el criterio de resolucion"
    if ventana is None:
        return None
    abre, cierra = ventana
    largo = (cierra - abre).days + 1
    antes = j.get("plazo_dias")
    j["plazo_contado_desde"] = abre.isoformat()
    j["plazo_origen"] = "ventana del criterio, las dos puntas incluidas"
    j["plazo_dias"] = largo
    if str(antes) != str(largo):
        j["plazo_corregido"] = {
            "decia": antes, "dice": largo, "fecha": date.today().isoformat(),
            "por_que": (f"La ventana que {fuente} declara va del {abre.isoformat()} al "
                        f"{cierra.isoformat()}: son {largo} dias contando las dos puntas. "
                        f"El numero anterior no surgia de ningun origen declarado. El "
                        f"vencimiento no se movio.")}
        return (f"plazo_dias: {antes} a {largo} dias, para que diga la ventana "
                f"{abre.isoformat()} a {cierra.isoformat()} que declara {fuente}")
    return None


def _vence_fuera_de_la_ventana(criterio, vence):
    """¿El vencimiento de la alerta coincide con el cierre de la ventana del acto?

    No corrige nada: avisa. Si la ventana cierra antes del vencimiento, la
    alerta queda viva sin nada que pueda resolverla; si cierra despues, el
    vencimiento llega antes de que el acto pueda verse.

    **Mira la ventana del ACTO y nada mas, y eso fue el segundo intento.** La
    primera version tomaba la ultima fecha que el criterio nombrara, y el
    9/12/2026 marco en falso la alerta de Guatemala: el criterio decia
    «resuelve el 24/12 o despues», que es la fecha de QUIEN RESUELVE, no del
    acto. El analista de contexto de Panama lo habia anticipado en sus vacios
    el mismo dia. Un criterio bien escrito nombra las dos cosas, y confundirlas
    convierte el control en ruido — y un control que marca en falso se empieza
    a ignorar, que es peor que no tenerlo.

    Por eso solo entiende la ventana cuando el criterio la escribe como la pide
    el control c2: «entre el A y el B», o «del A al B». Si no la encuentra,
    calla.
    """
    cierre = _cierre_del_criterio(criterio)
    if cierre is None:
        return None
    v = date.fromisoformat(vence)
    if v > cierre:
        return (f"la ventana del acto cierra el {cierre.isoformat()} y la alerta vence "
                f"el {vence}: quedan {(v - cierre).days} dias en los que esta vigente "
                f"y nada puede ocurrir que la resuelva. Volve al analista.")
    if v < cierre:
        return (f"la ventana del acto cierra el {cierre.isoformat()}, despues del "
                f"vencimiento {vence}: el acto podria ocurrir ya cerrada la alerta. "
                f"Volve al analista.")
    return None


def _aplicar_reglas(a):
    """Aplica las correcciones que la dirección viene haciendo siempre y que ya
    autorizó a automatizar. Ninguna regla se aplica sola: entra en juego cuando
    la dirección la aprueba en el aprendiz. Lo aplicado queda a la vista."""
    archivo = RAIZ / "curaduria" / "reglas.json"
    if not archivo.exists():
        return []
    aplicadas = []
    j = a["juicio"]
    for regla in json.loads(archivo.read_text(encoding="utf-8")):
        if regla.get("estado") != "aprobada":
            continue
        if regla["tipo"] == "banda" and j["probabilidad"] in BANDAS:
            i = BANDAS.index(j["probabilidad"]) + int(regla["ajuste"])
            i = max(0, min(len(BANDAS) - 1, i))
            if BANDAS[i] != j["probabilidad"]:
                aplicadas.append(f"{regla['id']}: {j['probabilidad']} a {BANDAS[i]}")
                j["probabilidad"] = BANDAS[i]
        elif regla["tipo"] == "plazo":
            nuevo = max(7, min(21, int(j["plazo_dias"]) + int(regla["ajuste"])))
            if nuevo != int(j["plazo_dias"]):
                aplicadas.append(f"{regla['id']}: {j['plazo_dias']} a {nuevo} días")
                j["plazo_dias"] = nuevo
        elif regla["tipo"] == "fuente_unica" and a["senal"].get("fuente_unica"):
            aplicadas.append(f"{regla['id']}: fuente única, no se eleva a curaduría")
            a["estado"] = "detenida"
    return aplicadas


def _registrar(a, accion, motivo):
    """Todo lo que la dirección corrige o rechaza queda anotado. De acá aprende
    el aprendiz: sin registro no hay nada que aprender.

    LA CARPETA CUELGA DE `ALERTAS`, NO DE LA RAIZ, Y ESO NO ES UN DETALLE. El
    1/12/2026, probando la eleccion del panel contra expedientes de mentira en
    una carpeta temporal, las anotaciones igual cayeron en el libro de curaduria
    de PRODUCCION: una linea con el pais «TST» quedo entre los juicios reales, y
    de ese libro aprende el aprendiz. Se detecto al ir a empujar y se revirtio.

    Ahora basta con mover `ALERTAS` para que el libro se mueva con ella: probar
    deja de poder ensuciar lo que la casa usa para aprender.
    """
    carpeta = ALERTAS.parent / "curaduria"
    carpeta.mkdir(exist_ok=True)
    prop = a.get("juicio_propuesto") or {}
    j = a["juicio"]
    final = {"probabilidad": j.get("probabilidad"), "plazo_dias": j.get("plazo_dias"),
             "confianza": j.get("confianza"), "hecho_anunciado": j.get("hecho_anunciado"),
             "criterio_de_resolucion": a.get("criterio_de_resolucion")}
    cambios = [k for k, v in final.items() if prop.get(k) is not None and prop.get(k) != v]
    registro = {"fecha": date.today().isoformat(), "id": a["id"], "iso3": a["iso3"],
                "eje": a["eje"], "accion": accion, "motivo": motivo,
                "propuesto": prop, "final": final, "cambios": cambios,
                "fuente_unica": a["senal"].get("fuente_unica"),
                "familias": a["senal"].get("familias"),
                "hecho_duro": a["senal"].get("hecho_duro"),
                "reglas_aplicadas": a.get("reglas_aplicadas", [])}
    with (carpeta / "registro.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + chr(10))
    return cambios


def reservar(ident, motivo):
    """Reserva la identidad de la fuente en lo publicado. **No borra la traza**:
    el expediente sigue nombrándola y por eso la alerta sigue siendo auditable
    puertas adentro. Lo que cambia es la tarjeta pública, que dice «fuente
    reservada» y el motivo, con su calificación a la vista.

    No afecta la regla de las dos fuentes: una fuente reservada sigue necesitando
    corroboración, y si es la única, la alerta se rotula igual."""
    a = _cargar(ident)
    a["reserva"] = {"aplicada": True, "motivo": motivo,
                    "autorizada_por": "dirección", "fecha": date.today().isoformat()}
    _guardar(a)
    print(f"{ident}: fuente reservada en lo publicado. Motivo: {motivo}")
    print("  La traza interna queda intacta; la corroboración sigue exigiéndose igual.")


def revisar(ident):
    a = _cargar(ident)
    falta = _pendientes(a)
    print(f"{ident} · {a['estado']}")
    if not falta:
        if not a.get("entregada"):
            j = a["juicio"]
            a["entregada"] = date.today().isoformat()
            a["juicio_propuesto"] = {
                "probabilidad": j["probabilidad"], "plazo_dias": j["plazo_dias"],
                "confianza": j["confianza"], "hecho_anunciado": j.get("hecho_anunciado"),
                "criterio_de_resolucion": a.get("criterio_de_resolucion")}
            _guardar(a)
        print("  Completa. Lista para la curaduría de la dirección.")
    for f in falta:
        print(f"  falta: {f}")
    return falta


def _sin_leer(a):
    """Dias de la ventana de esta alerta que nadie leyo.

    POR QUE ESTA ACA Y NO SOLO EN EL CONTROL DIARIO. `control_corpus.py` avisa
    todos los dias, y avisar no es impedir: la falla que importa no ocurre al
    publicar sino **al resolver**, cuando una alerta cierra NO OCURRIDO sobre un
    dia que nadie miro. Este es el unico punto por donde eso pasa.

    Devuelve `(dias, medible)`. `medible` en False significa que no se pudo
    mirar el corpus —no esta la carpeta, o el archivo no llego— y NO significa
    que este todo bien. Quien llama lo dice en voz alta y sigue: frenar un
    cierre porque falta el archivo seria cambiar una falla por otra, y el paso
    que trae el archivo ya avisa de lo suyo.
    """
    try:
        import control_corpus
    except ImportError:
        return [], False
    try:
        nace = date.fromisoformat(str(a["id"])[:10])
        vence = date.fromisoformat(str((a.get("juicio") or {}).get("vence"))[:10])
    except (TypeError, ValueError, KeyError):
        return [], False
    try:
        return control_corpus.sin_leer_en(nace, vence)
    except Exception:
        return [], False


def curar(ident, motivo=None):
    a = _cargar(ident)
    if _pendientes(a):
        sys.exit("No esta lista para curar:" + chr(10) + "  " +
                 (chr(10) + "  ").join(_pendientes(a)))
    # EL CORPUS, ANTES DE CURAR. Acá **avisa y no frena**, a diferencia de
    # `vencer`: la dirección puede curar a sabiendas una alerta que va a cerrar
    # sin evidencia, y frenarle la decisión sería obligarla a esquivar la
    # herramienta. Lo que no puede es enterarse después.
    sin_leer, medible = _sin_leer(a)
    cambios = _registrar(a, "curada", motivo)
    a["curaduria"] = {"por": "direccion", "fecha": date.today().isoformat(),
                      "motivo": motivo, "cambios": cambios}
    if sin_leer:
        a["curaduria"]["dias_sin_leer_al_curar"] = sin_leer
    a["estado"] = "curada"
    _guardar(a)
    print(f"{ident}: curada por la direccion. Ya puede publicarse.")
    print("  sin correcciones" if not cambios else f"  corregido: {', '.join(cambios)}")
    if not medible:
        print("  OJO: no se pudo mirar el corpus. No quiere decir que esté completo.")
    elif sin_leer:
        print(f"  OJO: {len(sin_leer)} día(s) de su ventana no los leyó nadie: "
              + ", ".join(sin_leer))
        print("    queda anotado en la curaduría. Al vencer no va a poder cerrar")
        print("    NO OCURRIDO sobre esos días sin declararlo.")

def descartar(ident, motivo):
    """La alerta no sale, y **se anota por qué**.

    Es un final legítimo del ciclo y no un fracaso: el disenso existe para
    frenar una alerta antes de que se publique, y cuando lo consigue tiene que
    quedar escrito. Descartar no borra nada —el expediente, las lecturas del
    panel y el dictamen quedan donde estaban— y entra al registro de curaduría
    como cualquier otra decisión, porque el aprendiz también aprende de lo que
    la dirección decide no publicar."""
    if not motivo or not motivo.strip():
        sys.exit("Una alerta no se descarta sin motivo escrito.")
    a = _cargar(ident)
    if a["estado"] in ("publicada", "vencida"):
        sys.exit(f"{ident} está en «{a['estado']}»: lo publicado no se descarta, "
                 "se vence con su resultado.")
    cambios = _registrar(a, "descartada", motivo)
    a["descarte"] = {"por": "dirección", "fecha": date.today().isoformat(),
                     "motivo": motivo,
                     "veredicto_del_decimo_hombre": (a.get("dictamen") or {}).get("veredicto")}
    a["estado"] = "descartada"
    _guardar(a)
    print(f"{ident}: descartada. No se publica.")
    print(f"  motivo: {motivo[:160]}")
    if cambios:
        print(f"  la dirección había corregido: {', '.join(cambios)}")


def publicar(ident):
    a = _cargar(ident)
    if a["estado"] != "curada":
        sys.exit(f"{ident} está en «{a['estado']}». Sin curaduría de la dirección no se publica.")
    # **Publicar no toca el vencimiento: lo fijó el panel.** Antes lo
    # recalculaba con `hoy + plazo_dias`, y eso corría la ventana en silencio
    # cada día que la alerta esperaba entre la curaduría y la salida.
    vence = str(a["juicio"].get("vence") or "")
    try:
        cuando = date.fromisoformat(vence)
    except ValueError:
        sys.exit(f"{ident} no tiene vencimiento fijado por el panel. El plazo lo fija "
                 "quien juzga el hecho, no el trámite de publicación: corré "
                 f"`python alerta.py panel {ident}` o escribilo a mano con su motivo.")
    if cuando <= date.today():
        sys.exit(f"{ident} vence el {vence}, que ya pasó o es hoy. Una alerta no nace "
                 "vencida: si el hecho sigue en pie hay que abrirla de nuevo con una "
                 "ventana propia, y si no, no se publica.")
    # El plazo declarado y el vencimiento tienen que decir lo mismo, contados
    # desde el día en que el panel lo fijó. Si no coinciden, alguien movió uno
    # de los dos sin el otro y el lector vería dos plazos distintos.
    # El plazo se cuenta desde `plazo_contado_desde` cuando esta -el
    # nacimiento, si el vencimiento lo trajo el analista-, y desde el dia en
    # que se fijo cuando no, que es como se comportaba antes de que la
    # distincion existiera.
    fijado = a["juicio"].get("plazo_contado_desde") or a["juicio"].get("vence_fijado_el")
    if fijado:
        # Cuando el plazo sale de la ventana del criterio, cuenta las DOS
        # puntas -es el largo de un periodo, no un salto de dias-, asi que el
        # ultimo dia es el primero mas el plazo menos uno. En el modo anterior,
        # que cuenta dias desde una fecha, sigue siendo la suma a secas.
        inclusivo = 1 if a["juicio"].get("plazo_origen") else 0
        try:
            esperado = (date.fromisoformat(fijado)
                        + timedelta(days=int(a["juicio"]["plazo_dias"]) - inclusivo))
        except (TypeError, ValueError):
            esperado = None
        if esperado and esperado != cuando:
            sys.exit(f"{ident}: el plazo dice {a['juicio']['plazo_dias']} días desde el "
                     f"{fijado} —o sea el {esperado}— y el vencimiento dice {vence}. "
                     "Son dos plazos distintos para el mismo hecho: hay que corregir uno.")
    a["estado"] = "publicada"
    a["publicada"] = date.today().isoformat()
    _guardar(a)
    print(f"{ident}: publicada. Vence el {vence}, como lo fijó el panel.")


def vencer(ident, resultado, declarado=None):
    """Cierra la alerta con su resultado.

    **ACÁ ESTÁ EL CORTE DEL CORPUS, Y CORTA UNA SOLA COSA.** Si la ventana tiene
    días que nadie leyó, no se cierra NO OCURRIDO sin declararlo. Las otras dos
    salidas pasan, y por motivo y no por descuido:

      ocurrió        el hecho apareció. Que falte un día no lo borra.
      sin evidencia  es la salida HONESTA cuando faltan días. Frenarla sería
                     frenar justamente la respuesta correcta.
      no ocurrió     es la única que afirma algo sobre los días que faltan, y
                     afirmarlo sobre un día que nadie miró es tomar una ausencia
                     por un cero. Es lo que mató a 2026-11-11-BLZ-S.

    LA DECLARACIÓN NO ES UNA LLAVE PARA SALTEARSE EL CONTROL: es lo que el propio
    criterio pide. Los criterios de la casa dicen que el silencio de la prensa no
    se usa como prueba «salvo que las vías hayan sido efectivamente leídas y la
    lectura quede fechada en el acta de cierre». `--declarar` escribe esa
    constancia dentro del resultado, con los días y el motivo, de modo que quien
    lea el cierre vea sobre qué se apoyó. Sin constancia no hay cierre; con
    constancia, el cierre queda auditable. No hay tercera forma.
    """
    if resultado not in RESULTADOS:
        sys.exit("El resultado es ocurrio, no_ocurrio o sin_evidencia")
    a = _cargar(ident)
    if a["estado"] != "publicada":
        sys.exit(f"{ident} está en «{a['estado']}»")

    sin_leer, medible = _sin_leer(a)
    if not medible:
        # No frena. El archivo de mensajes vive afuera desde el 29/12/2026 y
        # puede no estar acá; frenar un cierre por eso sería cambiar una falla
        # por otra. Pero se dice, porque una ausencia muda es la cara.
        print("  OJO: no se pudo mirar el corpus para esta ventana.")
        print("    No quiere decir que esté completo. Quien cierra lo asume.")
    if sin_leer and resultado == "no_ocurrio" and not declarado:
        sys.exit(
            f"{ident} no puede cerrar NO OCURRIDO: {len(sin_leer)} día(s) de su "
            "ventana no los leyó nadie." + chr(10) +
            "  sin leer: " + ", ".join(sin_leer) + chr(10) +
            "  Una ausencia no es un cero. Hay dos caminos y los dos son" + chr(10) +
            "  trabajo, no un interruptor:" + chr(10) +
            "    1. cerrar sin_evidencia, que es lo que esos días sostienen; o" + chr(10) +
            "    2. leer esos días por otra vía y declararlo:" + chr(10) +
            f"       python alerta.py vencer {ident} no_ocurrio --declarar \"<qué se leyó, dónde y cuándo>\""
        )

    a["resultado"] = {"valor": resultado, "leyenda": RESULTADOS[resultado],
                      "cerrada": date.today().isoformat(),
                      "criterio": a["criterio_de_resolucion"]}
    if sin_leer:
        a["resultado"]["dias_sin_leer_en_el_corpus"] = sin_leer
    if not medible:
        a["resultado"]["corpus_no_verificado"] = True
    if declarado:
        a["resultado"]["lectura_declarada_en_el_acta"] = declarado
    a["estado"] = "vencida"
    _guardar(a)
    print(f"{ident}: {RESULTADOS[resultado]}.")
    if sin_leer:
        print(f"  queda anotado: {len(sin_leer)} día(s) sin leer en el corpus · "
              + ", ".join(sin_leer))
    if declarado:
        print(f"  lectura declarada: {declarado[:160]}")


def marcador():
    vencidas = [a for a in _todas() if a["estado"] == "vencida"]
    m = CONF.get("marcador", {})
    if not vencidas:
        print("Todavía no venció ninguna alerta.")
        return
    acertadas = [a for a in vencidas if a["resultado"]["valor"] == "ocurrio"]
    naranjas = [a for a in vencidas if a["resultado"]["valor"] == "sin_evidencia"]
    leyenda = f" · {m.get('leyenda')}" if len(vencidas) < 20 else ""
    print(f"Marcador: {len(acertadas)} de {len(vencidas)} alertas vencidas ocurrieron{leyenda}")
    print(f"  sin evidencia suficiente para calificar (naranja): {len(naranjas)}")
    for banda in BANDAS:
        de_la_banda = [a for a in vencidas if a["juicio"]["probabilidad"] == banda]
        if de_la_banda:
            ok = sum(1 for a in de_la_banda if a["resultado"]["valor"] == "ocurrio")
            print(f"  {banda:20s} {ok}/{len(de_la_banda)}")


def tablero():
    todas = _todas()
    if not todas:
        print("Sin alertas todavía.")
        return
    hoy = date.today()
    nuevas = len(_nuevas_en_la_semana(hoy))
    print(f"FEMÓNOE · {len(todas)} {'alerta' if len(todas) == 1 else 'alertas'} · "
          f"{nuevas} {'nueva' if nuevas == 1 else 'nuevas'} en los últimos siete días "
          f"(tope {CONF.get('tope_semanal', 5)})")
    print("")
    for a in todas:
        cola = ""
        if a["estado"] == "publicada":
            dias = (date.fromisoformat(a["juicio"]["vence"]) - hoy).days
            cola = f" · vence en {dias} días" if dias >= 0 else f" · VENCIDA hace {-dias} días"
        elif a["estado"] == "vencida":
            cola = " · " + a["resultado"]["leyenda"]
        elif a["estado"] == "borrador":
            cola = " · falta: " + ", ".join(_pendientes(a)[:2])
        print(f"  {a['id']:22s} {a['pais']:22s} {a['estado']:12s}{cola}")


def _en_lineas(x):
    """Un campo del expediente, en líneas de texto, sea lo que sea.

    **Por qué existe.** El 22/10/2026 `descartar` se cayó con
    `expected str instance, dict found`: la tarjeta pegaba
    `respuesta_de_la_oficina` tal cual en la lista de líneas, y ese campo había
    pasado de ser un párrafo a ser un objeto —porque la regla 14 manda que la
    Oficina conteste **objeción por objeción**, y eso no es un párrafo—. El
    expediente estaba bien; la tarjeta suponía una forma. Acá se deja de suponer.
    """
    if x is None or x == "":
        return []
    if isinstance(x, str):
        return [x]
    if isinstance(x, (list, tuple)):
        return [l for y in x for l in _en_lineas(y)]
    if isinstance(x, dict):
        salida = []
        for k, v in x.items():
            lineas = _en_lineas(v)
            if not lineas:
                continue
            rotulo = k.replace("_", " ").capitalize()
            if len(lineas) == 1 and len(lineas[0]) < 400:
                salida.append(f"**{rotulo}:** {lineas[0]}")
            else:
                salida += [f"**{rotulo}:**"] + lineas
        return salida
    return [str(x)]


def _respuesta_en_markdown(r):
    """La respuesta de la Oficina, en la forma que exige la regla 14.

    Si es un párrafo, se deja como está —así vienen los expedientes viejos—. Si
    viene estructurada, cada objeción se imprime con su respuesta debajo, que es
    lo que el lector tiene que poder cotejar: qué se le objetó a la casa y qué
    contestó, una por una, sin que ninguna se pierda en un párrafo.
    """
    if not isinstance(r, dict):
        return _en_lineas(r)
    L = []
    if r.get("resultado"):
        L += [r["resultado"], ""]
    for i, par in enumerate(r.get("objecion_por_objecion") or [], 1):
        if not isinstance(par, dict):
            L += _en_lineas(par)
            continue
        L += [f"**Objeción {i}.** {par.get('objecion', '')}", "",
              f"> {par.get('respuesta', '')}", ""]
    resto = {k: v for k, v in r.items()
             if k not in ("resultado", "objecion_por_objecion")}
    L += _en_lineas(resto)
    return L


def tarjeta(a):
    # Un expediente a medio camino tiene el juicio vacío a propósito: cuando el
    # panel anunció hechos distintos, la consolidación **no inventa** una banda y
    # deja la elección a la Oficina. Esa tarjeta tiene que poder escribirse igual
    # —si no, guardar el expediente revienta justo en el estado que el método
    # creó a propósito—, y tiene que decir qué falta en vez de fingir un juicio.
    j, d = a.get("juicio") or {}, a.get("dictamen")
    def _c(clave, falta="— sin definir —"):
        v = j.get(clave)
        return falta if v in (None, "", "COMPLETAR") else v
    L = [f"# {a['pais']} · {a['eje']}", "",
         f"**{_c('hecho_anunciado', '— el panel anunció hechos distintos: falta la elección de la Oficina —')}**", "",
         f"- Probabilidad: **{_c('probabilidad')}** · confianza {_c('confianza')}",
         f"- Plazo: {_c('plazo_dias')} días · vence {j.get('vence') or '—'}",
         f"- Nace: {a['nace']} · estado: **{a['estado']}**", ""]
    if a.get("rotulo"):
        L += [f"> {a['rotulo']}", ""]
    L += ["## El dato que la disparó", ""]
    for x in a["senal"]["detalle"]:
        det = x["detalle"] or f"valor {x['valor']} contra mediana {x['mediana']}"
        L.append(f"- `{x['senal']}` ({x['familia']}): {det}")
    L += ["", f"Familias de fuentes: {', '.join(a['senal']['familias'])}. "
              f"Umbrales {a['senal']['umbrales_version']} "
              f"(huella {a['senal']['umbrales_huella']}).",
          "", "## Fundamento", "", _c("fundamento", "— falta —"), "",
          "## Criterio de resolución", "",
          f"Fijado al nacer la alerta: {a.get('criterio_de_resolucion') or '— falta —'}", ""]
    panel = a.get("panel") or {}
    if panel.get("indicadores") and panel.get("contexto"):
        L += ["## El panel", "",
              f"Dos analistas leyeron la señal sin verse. {panel.get('divergencia', '')}",
              f"- Indicadores: {panel['indicadores'].get('probabilidad')} · "
              f"{panel['indicadores'].get('fundamento', '')}",
              f"- Contexto: {panel['contexto'].get('probabilidad')} · "
              f"{panel['contexto'].get('fundamento', '')}", ""]
    L += ["## El décimo hombre", ""]
    if not d:
        L.append("*Pendiente. Sin dictamen, esta alerta no pasa a la dirección.*")
    else:
        # **Lee las claves que el encargo pide, y despues las viejas.** Hasta el
        # 9/12/2026 esta tarjeta exigia `d['tesis']` y `d['razones']`, dos
        # nombres que el encargo del decimo hombre no pide desde que existe:
        # pide `tesis_contraria` y `evidencia`. Incorporar los dos dictamenes de
        # ese dia volteo el guardado con KeyError. Es el cuarto caso del mismo
        # molde en la jornada: **un consumidor que exige un nombre que nadie
        # pide no revela un dictamen incompleto, revela dos listas que dejaron
        # de ser la misma**. Los nombres viejos se conservan por las alertas ya
        # cerradas, que no se reescriben.
        tesis = d.get("tesis_contraria") or d.get("tesis")
        L += [f"El décimo hombre sostiene que {tesis}" if tesis
              else "*El dictamen no trae tesis contraria escrita.*", ""]
        for r in (d.get("evidencia") or d.get("razones") or []):
            L += [f"- {x}" for x in _en_lineas(r)]
        defectos = d.get("defectos_del_criterio")
        if defectos:
            L += ["", "**Defectos del criterio que señala:**"]
            L += [f"- {x}" for x in _en_lineas(defectos)]
        alternativa = (f" ({d['probabilidad_alternativa']})"
                       if d.get("probabilidad_alternativa") else "")
        L += [""]
        if d.get("tasa_base"):
            L.append(f"Tasa base: {d['tasa_base']}")
        L.append(f"Veredicto: **{d.get('veredicto')}**" + alternativa)
        if d.get("que_me_haria_cambiar"):
            L.append(f"Lo que lo daría por refutado: {d['que_me_haria_cambiar']}")
        if d.get("que_se_pierde_si_no_sale"):
            L += ["", "**Qué se pierde si no sale:**"]
            L += [f"- {x}" for x in _en_lineas(d["que_se_pierde_si_no_sale"])]
        L += ["", "### Respuesta de la Oficina", ""] + _respuesta_en_markdown(
            a["respuesta_de_la_oficina"]) + [""]
    if a.get("resultado"):
        L += ["## Resultado", "",
              f"{a['resultado']['leyenda']} · cerrada el {a['resultado']['cerrada']}", ""]
    L += ["---", "", a["firma"]]
    if a.get("curaduria"):
        L.append(f"Curada por la dirección el {a['curaduria']['fecha']}.")
    return "\n".join(L) + "\n"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    orden, resto = sys.argv[1], sys.argv[2:]
    if orden == "abrir":
        abrir(resto[0], int(resto[1]))
    elif orden == "horizonte":
        abrir_horizonte(resto[0], " ".join(resto[1:]))
    elif orden == "tablero":
        tablero()
    elif orden == "panel":
        consolidar(resto[0])
    elif orden == "elegir":
        if len(resto) < 3:
            sys.exit("python alerta.py elegir <id> <indicadores|contexto> <motivo>")
        elegir(resto[0], resto[1], " ".join(resto[2:]))
    elif orden == "disenso":
        disenso(resto[0])
    elif orden == "revisar":
        revisar(resto[0])
    elif orden == "reservar":
        if len(resto) < 2:
            sys.exit("Hace falta el motivo: python alerta.py reservar <id> <motivo>")
        reservar(resto[0], " ".join(resto[1:]))
    elif orden == "curar":
        curar(resto[0], " ".join(resto[1:]) or None)
    elif orden == "descartar":
        if len(resto) < 2:
            sys.exit("Hace falta el motivo: python alerta.py descartar <id> <motivo>")
        descartar(resto[0], " ".join(resto[1:]))
    elif orden == "publicar":
        publicar(resto[0])
    elif orden == "vencer":
        # `--declarar` cierra NO OCURRIDO sobre una ventana con días sin leer,
        # dejando escrito qué se leyó. Ver la docstring de `vencer`.
        declarado = None
        if "--declarar" in resto:
            i = resto.index("--declarar")
            declarado = " ".join(resto[i + 1:]).strip() or None
            if not declarado:
                sys.exit("--declarar necesita el texto: qué se leyó, dónde y cuándo.")
            resto = resto[:i]
        if len(resto) < 2:
            sys.exit("Hace falta el resultado: python alerta.py vencer <id> "
                     "<ocurrio|no_ocurrio|sin_evidencia> [--declarar \"...\"]")
        vencer(resto[0], resto[1], declarado)
    elif orden == "marcador":
        marcador()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
