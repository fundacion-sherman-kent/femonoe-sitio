# -*- coding: utf-8 -*-
"""Calendario institucional de FEMÓNOE · elecciones y fechas fijas de los 33.

Para qué sirve. Los umbrales bajan de 3 a 2 desvíos cuando el país tiene una
elección o un vencimiento institucional dentro de los 21 días: en esas ventanas
lo mismo vale más. El detector lee ese calendario desde que se escribieron los
umbrales, pero el archivo no existía: **hasta hoy el multiplicador nunca se
activó.**

De dónde sale. Dos fuentes, y se declara cuál sostiene cada fecha:

1. `calendario_base.json` —opcional, escrito a mano— para lo confirmado contra
   la autoridad electoral del país o el boletín oficial. Lleva `confirmado: true`.
2. **Wikidata**, consultada por SPARQL, gratis y sin clave. Cobertura despareja,
   sobre todo en el Caribe oriental: entra como `confirmado: false`.

Una fecha sin confirmar **sirve para bajar el umbral** —es un uso conservador:
mirar mejor nunca es el riesgo— pero **no se publica** en el calendario público
hasta que una segunda fuente la sostenga. Es la regla de la casa.

  python colectores/calendario.py          actualiza calendario.json
  python colectores/calendario.py --ver    muestra lo que hay, sin consultar
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

from comun import RAIZ, UA, padron

SALIDA = RAIZ / "calendario.json"
BASE = RAIZ / "calendario_base.json"
SPARQL = "https://query.wikidata.org/sparql"
MINUTOS = 40          # presupuesto: si se agota, guarda lo que juntó
DIAS_ATRAS = 60       # una elección reciente también mueve el umbral
DIAS_ADELANTE = 540

# Clases de Wikidata que cuentan como fecha institucional. Verificadas en vivo el
# 23/9/2026: Q40231 es «elección» y Q43109, «referéndum». Las dos que se habían
# usado antes —Q4504495 y Q380782— resultaron ser «ceremonia de premiación» y
# «comandante en jefe», y metían ruido. Lo demás —juicios, plazos
# constitucionales, asunciones— entra por `calendario_base.json`, a mano.
CLASES = {"Q40231": "elección", "Q43109": "referéndum"}

# **Las fechas que escribe OTRO colector, y por que hay que nombrarlas acá.**
# `calendario.json` tiene dos escritores: este, que lo regenera ENTERO, y
# `colectores/elecciones.py`, que trae las elecciones de ElectionGuide (IFES) y
# fusiona sin pisar. El que regenera entero gana, y el 9/12/2026 se llevo puesta
# una eleccion confirmada de Haiti -la Camara de Diputados del 18/7/2027- que
# `_verificado()` no retuvo porque exige `confirmacion.organismo`, un campo que
# ElectionGuide no escribe nunca. La corrida diaria siguiente la repone, asi que
# el dato oscilaba en vez de perderse; entre una corrida y la otra el calendario
# quedaba sin ella, y si ElectionGuide algun dia no responde -ahi no toca el
# archivo, por diseño- se perdia de verdad.
#
# Es el mismo molde que ya costo tres fechas el 2/10/2026 y que `_verificado()`
# vino a tapar: **un archivo con dos dueños donde uno escribe de nuevo todo.** Si
# mañana un tercer colector escribe acá, su firma va en esta lista, y este
# comentario es el motivo.
AJENAS = ("ElectionGuide (IFES)",)


def _consultar(consulta: str, segundos: int = 120) -> list:
    datos = urllib.parse.urlencode({"query": consulta, "format": "json"}).encode()
    req = urllib.request.Request(SPARQL, data=datos, headers={
        "User-Agent": UA, "Accept": "application/sparql-results+json",
        "Content-Type": "application/x-www-form-urlencoded"})
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=segundos) as r:
                return json.load(r)["results"]["bindings"]
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            if intento == 2:
                print(f"  Wikidata no respondió: {e}")
                return []
            time.sleep(20 * (intento + 1))
    return []


def _qids(isos: list) -> dict:
    """ISO3 -> identificador de Wikidata. Una sola consulta, por P298."""
    valores = " ".join(f'"{i}"' for i in isos)
    filas = _consultar(f"""SELECT ?iso ?p WHERE {{
      VALUES ?iso {{ {valores} }}
      ?p wdt:P298 ?iso .
    }}""")
    return {f["iso"]["value"]: f["p"]["value"].rsplit("/", 1)[-1] for f in filas}


def _fechas_del_pais(qid: str, desde: date, hasta: date) -> list:
    """Sólo fechas con precisión de día. Wikidata guarda muchas elecciones con
    precisión de año, y las devuelve como «1 de enero»: tomarlas por buenas haría
    bajar el umbral un día cualquiera. Se descartan."""
    clases = " ".join(f"wd:{q}" for q in CLASES)
    filas = _consultar(f"""SELECT DISTINCT ?e ?eLabel ?fecha ?raizLabel WHERE {{
      VALUES ?raiz {{ {clases} }}
      ?e wdt:P17 wd:{qid} ; wdt:P31/wdt:P279* ?raiz ; p:P585 ?dec .
      ?dec psv:P585 ?nodo .
      ?nodo wikibase:timeValue ?fecha ; wikibase:timePrecision ?precision .
      FILTER(?precision >= 11)
      FILTER(?fecha >= "{desde}T00:00:00Z"^^xsd:dateTime
             && ?fecha <= "{hasta}T00:00:00Z"^^xsd:dateTime)
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "es,en". }}
    }} ORDER BY ?fecha LIMIT 40""")
    salida, vistos = [], set()
    for f in filas:
        clave = (f["e"]["value"], f["fecha"]["value"][:10])
        if clave in vistos:
            continue
        vistos.add(clave)
        salida.append({
            "fecha": f["fecha"]["value"][:10],
            "tipo": f.get("raizLabel", {}).get("value", "fecha institucional"),
            "titulo": f.get("eLabel", {}).get("value", ""),
            "fuente": "Wikidata",
            "url": f["e"]["value"],
            "confirmado": False,
        })
    return salida


def _base() -> list:
    """Lo que no sale de Wikidata: audiencias, nodos de un proceso electoral,
    vencimientos. Vive en `calendario_base.json`.

    **DOS COSAS QUE CAMBIARON EL 17/11/2026, y las dos eran defectos.**

    *Primero, la forma.* Esto esperaba una lista pelada. El archivo real lleva
    además su propia explicación —qué es, por qué no existía, y la regla de cada
    entrada—, porque un archivo que se escribe a mano **tiene que explicarse a sí
    mismo** o el próximo que lo abra no sabe qué puede poner. Ahora se acepta la
    lista pelada y también el objeto con la clave `fechas`.

    *Segundo, y es el que importa: esto FORZABA `confirmado: True` en todo.* Se
    escribió suponiendo que el archivo sólo iba a tener fechas cotejadas contra
    el organismo que las dicta. No es así: hay fechas que **la fuente que debería
    confirmarlas no publica**. El caso que lo destapó: las audiencias de la Corte
    Internacional por el diferendo Belice-Guatemala las publicó la prensa
    beliceña en septiembre de 2026 y **la página del propio caso 177 no las
    menciona**, verificado en vivo. Marcarla «cotejada» porque está en este
    archivo era convertir dos fuentes secundarias en una confirmación oficial,
    que es exactamente lo que la regla 10 de la casa prohíbe.

    **Ahora se respeta lo que cada entrada declara.** Si no declara nada, entra
    como NO confirmada: el silencio no acredita.
    """
    if not BASE.exists():
        return []
    crudo = json.loads(BASE.read_text(encoding="utf-8"))
    entradas = crudo if isinstance(crudo, list) else (crudo.get("fechas") or [])
    for e in entradas:
        e["confirmado"] = bool(e.get("confirmado", False))
        e.setdefault("fuente", "autoridad nacional")
    return entradas



def _periodos(desde: date, hasta: date) -> list:
    """Los períodos de sesiones del órgano legislativo, generados desde su REGLA.

    **POR QUE LA REGLA Y NO LAS FECHAS.** Una lista de fechas fijas se vence en
    un año y nadie avisa cuando se vence: queda un calendario que parece lleno y
    está muerto. La regla —«el Congreso sesiona del 20 de julio al 16 de
    diciembre»— genera los nodos de este año, del que viene y de los que sigan,
    sola y para siempre.

    **POR QUE ESTOS NODOS Y NO OTROS.** La apertura y el cierre del período
    ordinario son lo que ORDENA una alerta sobre un acto legislativo: saber que
    la cámara cierra el 16 de diciembre cambia por completo la lectura de un
    anuncio de noviembre. Las dos alertas publicadas el 1/12/2026 se juzgaron
    con el calendario VACIO para sus dos países, y las dos lo declararon.

    **LO QUE NO HACE, a propósito.** No inventa fechas para los Estados que no
    las tienen. Buena parte del Caribe es de tradición parlamentaria británica:
    el año abre cuando se lo convoca, con un intervalo máximo entre sesiones y
    una disolución a los cinco años. Esos Estados llevan `sesiones: []` y su
    regla escrita en `nota`: un calendario honesto y vacío sirve; uno inventado,
    no.

    Un período que cruza el fin de año —Paraguay, del 1 de julio al 30 de junio—
    se cierra en el año siguiente al que abre.
    """
    if not BASE.exists():
        return []
    crudo = json.loads(BASE.read_text(encoding="utf-8"))
    if isinstance(crudo, list):
        return []
    salida = []
    for p in crudo.get("periodos") or []:
        for anio in range(desde.year, hasta.year + 2):
            for s in p.get("sesiones") or []:
                # Dos formas, porque las constituciones usan las dos. La mayoría
                # fija las dos puntas —["07-20", "12-16"]—; la dominicana fija la
                # apertura y una DURACIÓN en días —["02-27", 150]—, y calcular
                # ese cierre a mano una vez por año es justo lo que esta función
                # existe para evitar.
                abre_m, abre_d = (int(x) for x in str(s[0]).split("-"))
                try:
                    abre = date(anio, abre_m, abre_d)
                except ValueError:
                    continue
                if isinstance(s[1], int):
                    cierra = abre + timedelta(days=s[1])
                else:
                    cierra_m, cierra_d = (int(x) for x in str(s[1]).split("-"))
                    try:
                        # Si el cierre cae antes que la apertura, el período cruza el año.
                        cierra = date(anio + (1 if (cierra_m, cierra_d) < (abre_m, abre_d) else 0),
                                      cierra_m, cierra_d)
                    except ValueError:
                        continue
                for cuando, que in ((abre, "apertura"), (cierra, "cierre")):
                    if not (desde <= cuando <= hasta):
                        continue
                    salida.append({
                        "iso3": p["iso3"], "fecha": cuando.isoformat(),
                        "tipo": "periodo legislativo",
                        "titulo": f"{que.capitalize()} del período ordinario de sesiones · "
                                  f"{p.get('organo', 'órgano legislativo')}",
                        "fuente": p.get("norma", "norma no declarada"),
                        "url": p.get("url", ""),
                        "confirmado": bool(p.get("confirmado", False)),
                        "nota": ("Generado desde la regla declarada en `calendario_base.json`, "
                                 "no cargado a mano: si la regla cambia, cambian todos los años "
                                 "de una vez. " + str(p.get("nota", ""))),
                    })
    return salida


def _anuales(desde: date, hasta: date) -> list:
    """Las fechas que caen el mismo dia todos los años, generadas desde su regla.

    **POR QUE NO VAN EN `fechas`.** Por lo mismo que los periodos de sesiones: una
    lista de fechas se vence en un año y nadie avisa cuando se vence. Un dia de
    duelo nacional vuelve cada diciembre, y cargarlo a mano una vez por año es
    justo lo que este colector existe para evitar.

    **QUE ENTRA ACA.** La fecha que cambia lo que un Estado puede hacer o publicar
    ese dia, o lo que pasa en la calle: un duelo nacional de descanso obligatorio
    detiene la publicacion oficial, y la publicacion oficial es el resolvedor de
    media docena de alertas de la casa. El feriado que no mueve nada de eso no
    entra: el calendario no es una lista de feriados.

    Lo pidieron los dos analistas de Panama el 1/12/2026 por el 20 de diciembre, y
    el calendario no tenia donde ponerlo.
    """
    if not BASE.exists():
        return []
    crudo = json.loads(BASE.read_text(encoding="utf-8"))
    if isinstance(crudo, list):
        return []
    salida = []
    for a in crudo.get("anuales") or []:
        try:
            mes, dia = (int(x) for x in str(a["mes_dia"]).split("-"))
        except (KeyError, ValueError):
            continue
        for anio in range(desde.year, hasta.year + 2):
            try:
                cuando = date(anio, mes, dia)
            except ValueError:
                continue
            if not (desde <= cuando <= hasta):
                continue
            salida.append({
                "iso3": a["iso3"], "fecha": cuando.isoformat(),
                "tipo": a.get("tipo", "fecha anual"),
                "titulo": a.get("titulo", ""),
                "fuente": a.get("norma", "norma no declarada"),
                "url": a.get("url", ""),
                "confirmado": bool(a.get("confirmado", False)),
                "nota": ("Generado desde la regla anual declarada en "
                         "`calendario_base.json`, no cargado a mano. "
                         + str(a.get("nota", ""))),
            })
    return salida


def _verificado() -> list:
    """Lo que ya se coteja contra el organismo del país **no se vuelve a pedir**.

    Esto existe por un accidente del 2/10/2026: este colector se regenera entero
    desde Wikidata, y al correr se llevó puestas tres fechas que se habían
    verificado a mano contra la ONPE y el TSE, con enlace y cita. La regla de
    la casa dice que todo dato se actualiza solo; **actualizar no puede ser
    borrar una verificación**. Una fecha confirmada contra su organismo es un
    hecho acreditado, y lo acreditado no vuelve a dudar porque pasó un robot.

    Entra primero en la fusión, así que manda sobre lo que traiga Wikidata."""
    if not SALIDA.exists():
        return []
    try:
        previas = json.loads(SALIDA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in previas
            if (e.get("confirmado") and (e.get("confirmacion") or {}).get("organismo"))
            or e.get("fuente") in AJENAS]


def _fusionar(base: list, hallado: list) -> list:
    """Una entrada por país y día. Lo confirmado manda: si la base ya tiene esa
    fecha, la de Wikidata no la duplica ni la pisa. Dos actos el mismo día en el
    mismo país son la misma ventana: se juntan en una sola línea.

    **DENTRO DE `base` TAMBIEN SE JUNTAN, Y ANTES NO.** Esto armaba el indice con
    una comprension de diccionario, donde la ULTIMA entrada de la lista pisa a la
    primera. Como la lista llega en el orden `_verificado + _base + _periodos +
    _anuales`, una regla generada pisaba en silencio una fecha escrita a mano.
    Lo encontre el 9/12/2026 al cargar la regla de sesiones de Venezuela: su
    segundo periodo cierra el 15 de diciembre, justo el dia donde un panel habia
    cargado a mano el plazo de sancion de las leyes de Presupuesto y de
    Endeudamiento 2027, con la lectura del disenso al pie. El nodo generado
    -"Cierre del periodo ordinario de sesiones"- habria borrado esa lectura, y el
    expediente de la alerta `2026-11-27-VEN-G`, que corre hasta el 19/12, habria
    perdido el plazo presupuestario sin que nadie se enterara.

    Ahora manda la PRIMERA, que es la mas trabajada -lo cotejado, despues lo
    escrito a mano, despues lo generado por regla-, y el titulo de la otra se
    agrega al lado. Las dos cosas pasan el mismo dia y las dos importan: el
    plazo del presupuesto vence el 15 PORQUE ese dia cierra el periodo."""
    por_dia = {}
    for e in base:
        clave = (e["iso3"], e["fecha"])
        previa = por_dia.get(clave)
        if previa is None:
            por_dia[clave] = e
        elif (e["titulo"] and e["titulo"] not in previa["titulo"]
              and e.get("tipo") != previa.get("tipo")):
            # **Del mismo tipo no se juntan: se repiten.** Dos actos del mismo
            # dia se suman cuando son cosas DISTINTAS -el plazo del presupuesto
            # venezolano y el cierre del periodo-, porque ahi la suma explica.
            # Cuando son del mismo tipo, la suma dice dos veces lo mismo con
            # otras palabras: Colombia quedaba con "Cierre del primer periodo de
            # sesiones ordinarias del Congreso de la Republica · Cierre del
            # periodo ordinario de sesiones · Congreso de la Republica", que es
            # el nodo escrito a mano y el generado por la regla diciendo lo
            # mismo. Manda el escrito a mano, que lleva la lectura del panel, y
            # el generado se descarta en silencio.
            previa["titulo"] = f"{previa['titulo']} · {e['titulo']}"
            previa["fuente"] = f"{previa.get('fuente', '')} · {e.get('fuente', '')}".strip(" ·")
    for e in hallado:
        clave = (e["iso3"], e["fecha"])
        previa = por_dia.get(clave)
        if previa is None:
            por_dia[clave] = e
        elif not previa.get("confirmado") and e["titulo"] not in previa["titulo"]:
            previa["titulo"] = f"{previa['titulo']} · {e['titulo']}"
    return sorted(por_dia.values(), key=lambda e: (e["fecha"], e["iso3"]))


def ver():
    if not SALIDA.exists():
        print("Todavía no hay calendario.")
        return
    d = json.loads(SALIDA.read_text(encoding="utf-8"))
    hoy = date.today()
    proximas = [e for e in d if e["fecha"] >= hoy.isoformat()]
    confirmadas = [e for e in proximas if e.get("confirmado")]
    print(f"{len(d)} fechas · {len(proximas)} por venir · "
          f"{len(confirmadas)} confirmadas por fuente oficial")
    for e in proximas[:25]:
        sello = "confirmada" if e.get("confirmado") else "sin confirmar"
        print(f"  {e['fecha']}  {e['iso3']}  {e['titulo'][:60]:60s} {sello}")


def main():
    if "--ver" in sys.argv:
        ver()
        return
    isos = [p["iso3"] for p in padron()]
    desde, hasta = date.today() - timedelta(days=DIAS_ATRAS), date.today() + timedelta(days=DIAS_ADELANTE)
    print(f"Calendario: {len(isos)} Estados, del {desde} al {hasta}")
    qids = _qids(isos)
    faltan = [i for i in isos if i not in qids]
    if faltan:
        print(f"  Sin identificador en Wikidata: {', '.join(faltan)}")
    hallado, limite = [], time.time() + MINUTOS * 60
    for n, iso in enumerate(isos, 1):
        if iso not in qids:
            continue
        if time.time() > limite:
            print(f"  Presupuesto agotado en {iso} ({n} de {len(isos)}): se guarda lo juntado")
            break
        for e in _fechas_del_pais(qids[iso], desde, hasta):
            hallado.append({"iso3": iso, **e})
    entradas = _fusionar(_verificado() + _base() + _periodos(desde, hasta)
                         + _anuales(desde, hasta), hallado)
    SALIDA.write_text(json.dumps(entradas, ensure_ascii=False, indent=1), encoding="utf-8")
    paises = len({e["iso3"] for e in entradas})
    print(f"Calendario: {len(entradas)} fechas en {paises} Estados "
          f"({sum(1 for e in entradas if e.get('confirmado'))} confirmadas)")


if __name__ == "__main__":
    main()
