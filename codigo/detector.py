# -*- coding: utf-8 -*-
"""Detector de FEMÓNOE: aplica umbrales.json a las series y decide qué señales
le llegan a una persona. **No emite alertas**: la alerta la escribe una persona.

Salida:
  senales/AAAA-MM-DD.json   todo lo que pasó el umbral, con su motivo (registro)
  senales/ultimo.md         el resumen para leer
Uso: python detector.py [AAAA-MM-DD]   (sin fecha, evalúa ayer)
     python detector.py --ensayo 90    (corre el detector sobre los últimos 90 días)
"""
import hashlib
import json
import math
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colectores"))
from comun import EVENTOS, RAIZ, leer_serie, padron  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import zonas  # noqa: E402

CONF_TXT = (RAIZ / "umbrales.json").read_text(encoding="utf-8")
CONF = json.loads(CONF_TXT)
HUELLA = hashlib.sha256(CONF_TXT.encode()).hexdigest()[:12]
C = CONF["comun"]
NOMBRE = {p["iso3"]: p["nombre"] for p in padron()}


def _mediana_mad(valores):
    med = statistics.median(valores)
    mad = statistics.median([abs(v - med) for v in valores])
    return med, mad


def _poisson_cola(k, lam):
    """P(X >= k) con media lam."""
    lam = max(lam, 0.1)
    termino, acumulado = math.exp(-lam), 0.0
    for i in range(int(k)):
        acumulado += termino
        termino *= lam / (i + 1)
        if acumulado >= 1:
            break
    return max(0.0, 1 - acumulado)


def _admite_mediana_cero(familia: str, dia: date) -> bool:
    """¿Se le permite a esta familia cruzar por la rama de mediana cero?

    **Por qué existe.** La regla tiene dos caminos. Con mediana mayor que cero
    exige múltiplo **y** z robusto, que son pruebas exigentes. Con mediana cero
    no puede usar ninguna de las dos y cae en una cola de Poisson contra la
    media — y una serie que viene de ceros y hoy marca decenas da p≈0 siempre.

    Medido el 25/10/2026 sobre treinta días con la regla exacta del detector:
    **`redes` cruzaba 274 veces y todas las familias maduras juntas, 27.** Diez
    a uno. Y **el 85 % de esos cruces salía por esta rama**, porque su línea de
    base está contaminada por su propio arranque: el total regional diario de
    `redes_seguridad` pasó de 0 el 10/9 a 578 el 24/10 —el colector creciendo,
    no la región— y la mediana de los 28 días previos sigue en cero para 25 de
    los 33 Estados.

    Hoy eso no hacía daño porque `redes` entra marcada «en puesta en marcha» y
    no corrobora. **Pero al madurar pasa a contar como segunda fuente**, y con
    esa frecuencia casi cualquier señal tendría «dos familias»: el rótulo de
    fuente única dejaría de significar algo, que es la defensa central del
    método.

    **Lo que hace este guardián, y lo que deliberadamente NO hace.** Una familia
    sin línea de base no cruza por la rama que justamente no tiene con qué
    probar nada. Nada más. **No toca a ninguna familia madura** —les quita seis
    cruces en treinta días y a `redes` le quita 232—, no apaga `redes`, que
    sigue entrando como evidencia, y es reversible: el día que la familia tenga
    base, la rama vuelve sola.

    **Y no resuelve el defecto de fondo**, que es otro y está elevado a
    doctrina: Poisson supone varianza igual a la media, y estas series tienen
    dispersión de 22 a 32 —son conteos agrupados—. Eso le pega también a
    `eventos_violencia`, que es de familia madura. Cambiarlo afecta a todas las
    familias y no se toca sin disenso.
    """
    return _madura(familia, dia)


def _sensibles(dia: date) -> set:
    """Países con calendario institucional o desastre natural grave en la ventana."""
    salida = set()
    for archivo in ("calendario.json", "datos/contexto.json"):
        f = RAIZ / archivo
        if not f.exists():
            continue
        for e in json.loads(f.read_text(encoding="utf-8")):
            try:
                d = date.fromisoformat(str(e.get("fecha"))[:10])
            except ValueError:
                continue
            if abs((d - dia).days) <= C["multiplicador_calendario_dias"]:
                salida.add(e["iso3"])
    return salida


def _desvio_diario(senal, reglas, dia, sensibles, persistencia=2):
    """`persistencia` existe SOLO para poder medir la regla sin tocarla.

    Por defecto vale 2 y el comportamiento es el de siempre: el umbral tiene que
    cruzarse hoy y ayer. `prueba_reglas.py` la baja a 1 para medir contra el
    historico que pasaria si la persistencia temporal se cambiara por
    corroboracion entre familias. **Ningun camino de produccion le pasa otro
    valor**, y los umbrales siguen congelados durante la prueba."""
    serie = leer_serie(senal)
    salida = []
    for iso, s in serie.items():
        def cruza(d):
            v = s.get(d.isoformat())
            base = [s[(d - timedelta(days=k)).isoformat()] for k in range(1, C["dias_base"] + 1)
                    if (d - timedelta(days=k)).isoformat() in s]
            if v is None or len(base) < C["dias_base"] // 2 or v < reglas["piso"]:
                return None
            med, mad = _mediana_mad(base)
            veces, zmin = reglas["veces_mediana"], reglas.get("z_robusto", 3)
            if iso in sensibles:
                veces, zmin = CONF["calendario"]["veces_mediana"], CONF["calendario"]["z_robusto"]
            if med == 0:
                if not _admite_mediana_cero(reglas.get("familia", ""), d):
                    return None
                p = _poisson_cola(v, statistics.mean(base))
                return {"valor": v, "mediana": med, "p_poisson": round(p, 6)} if p < C["poisson_p"] else None
            z = (v - med) / (1.4826 * mad) if mad else float("inf")
            if v >= veces * med and z >= zmin:
                return {"valor": v, "mediana": med, "veces": round(v / med, 1)}
            return None
        hoy = cruza(dia)
        ayer = cruza(dia - timedelta(days=1)) if persistencia >= 2 else True
        if hoy and ayer:  # persistencia: dos corridas seguidas
            salida.append({"iso3": iso, "senal": senal, "clase": "desvio", **reglas, **hoy,
                           "sensible": iso in sensibles})
    return salida


def _desvio_zona(senal, reglas, dia):
    """El mismo desvío, pero sobre la zona y no sobre el país.

    **Por qué suma antes de medir.** Tres Estados con un alza del treinta por
    ciento cada uno no pasan ningún umbral por separado, y juntos sí: es un
    solo hecho repartido. Medir primero y agregar después habría perdido
    exactamente el caso que las zonas vienen a recuperar.

    El piso se exige sobre el total de la zona, no sobre cada Estado. La línea
    de base es la de la zona, calculada sobre su propia serie sumada."""
    serie = leer_serie(senal)
    salida = []
    for z in zonas.zonas():
        s = zonas.serie_de_zona(serie, z)
        if not s:
            continue

        def cruza(d, s=s, z=z):
            v = s.get(d.isoformat())
            base = [s[(d - timedelta(days=k)).isoformat()]
                    for k in range(1, C["dias_base"] + 1)
                    if (d - timedelta(days=k)).isoformat() in s]
            if v is None or len(base) < C["dias_base"] // 2 or v < reglas["piso"]:
                return None
            med, mad = _mediana_mad(base)
            if med == 0:
                if not _admite_mediana_cero(reglas.get("familia", ""), d):
                    return None
                p = _poisson_cola(v, statistics.mean(base))
                return ({"valor": v, "mediana": med, "p_poisson": round(p, 6)}
                        if p < C["poisson_p"] else None)
            zr = (v - med) / (1.4826 * mad) if mad else float("inf")
            if v >= reglas["veces_mediana"] * med and zr >= reglas.get("z_robusto", 3):
                return {"valor": v, "mediana": med, "veces": round(v / med, 1)}
            return None

        hoy, ayer = cruza(dia), cruza(dia - timedelta(days=1))
        if not (hoy and ayer):
            continue
        # De qué Estados salió. El expediente nunca pierde el origen: la zona
        # es la unidad de análisis, no una forma de borrar el dato.
        reparto = {iso: serie.get(iso, {}).get(dia.isoformat(), 0)
                   for iso in z["estados"]}
        # **Prueba de reparto, y es la que hace honesta a la zona.** Sumar
        # antes de medir deja que un solo país se disfrace de zona: medido el
        # 1/10/2026, de siete señales de zona cinco eran un país solo —Haití
        # con el 93 % de la frontera con Dominicana, Argentina con el 100 % de
        # la Triple Frontera—. Un hecho de frontera se ve de los dos lados; si
        # no se ve, es un hecho nacional con nombre prestado.
        total = sum(reparto.values()) or 1
        mayor = max(reparto.values()) / total
        if mayor > CONF.get("zonas", {}).get("concentracion_maxima", 0.75):
            continue
        salida.append({"iso3": z["codigo"], "zona": True,
                       "concentracion": round(mayor, 2),
                       "nombre_zona": z["nombre"], "estados": z["estados"],
                       "senal": senal, "clase": "desvio", **reglas, **hoy,
                       "reparto": reparto, "sensible": False})
    return salida


def _desvio_semanal(senal, reglas, dia):
    serie = leer_serie(senal)
    lunes = dia - timedelta(days=dia.weekday()) - timedelta(days=7)  # última semana completa
    salida = []
    n_base = reglas.get("semanas_base", C["semanas_base"])
    for iso, s in serie.items():
        v = s.get(lunes.isoformat())
        base = [s[(lunes - timedelta(weeks=k)).isoformat()] for k in range(1, n_base + 1)
                if (lunes - timedelta(weeks=k)).isoformat() in s]
        if v is None or len(base) < n_base // 2 or v < reglas["piso"]:
            continue
        med = statistics.median(base)
        ok = v >= reglas["veces_mediana"] * max(med, 1)
        if "percentil" in reglas:
            ok = ok and v >= sorted(base)[int(len(base) * reglas["percentil"] / 100) - 1]
        if ok:
            salida.append({"iso3": iso, "senal": senal, "clase": "desvio", **reglas,
                           "semana": lunes.isoformat(), "valor": v, "mediana": med,
                           "veces": round(v / max(med, 1), 1)})
    return salida


def _hechos_duros(dia):
    salida = []
    reglas = CONF["hechos_duros"]
    desde = dia - timedelta(days=7)
    f = EVENTOS / "acled_hecho_grave.json"
    if f.exists():
        for e in json.loads(f.read_text(encoding="utf-8")):
            if desde < date.fromisoformat(e["fecha"]) <= dia:
                salida.append({**reglas["acled_hecho_grave"], **e, "clase": "hecho_duro"})
    # corte de internet: una sola alerta crítica es ruido —el 6 % de los días-país
    # tiene alguna—; un corte real lo ven varias mediciones el mismo día
    r = reglas["ioda_corte"]
    sostenidas = leer_serie("ioda_sostenidas")
    for iso, s in leer_serie("ioda_criticas").items():
        v = s.get(dia.isoformat(), 0)
        # **No alcanza con contar críticas: al menos una tiene que haber durado.**
        # Corregido el 5/10/2026 y medido sobre los 33 Estados y 366 días: con
        # el umbral viejo el hecho duro se declaraba 75 veces, 1,43 por semana,
        # porque tres parpadeos de pocas horas bastaban. En Haití la medición
        # `gtr` repite uno de esos parpadeos 31 veces al año. Exigiendo que al
        # menos una crítica no se recupere en seis horas, se declara 12 veces,
        # una por mes en toda la región, y no se pierde ningún episodio real:
        # los 74 que deja de contar eran todos parpadeos.
        sost = sostenidas.get(iso, {}).get(dia.isoformat(), 0)
        if v >= r["criticas_minimas"] and sost >= r.get("sostenidas_minimas", 1):
            salida.append({**r, "iso3": iso, "senal": "ioda_corte", "clase": "hecho_duro",
                           "fecha": dia.isoformat(), "valor": v, "sostenidas": sost,
                           "detalle": (f"{int(v)} alertas críticas de corte en el día, "
                                       f"{int(sost)} sin recuperarse en seis horas")})
    # La familia `oficial`: un organismo del Estado publicó una medida de
    # excepción de su propia materia. Alcanza con UNA, y eso no es laxitud: el
    # vocabulario no persigue hechos —un homicidio, una reunión— sino actos de
    # autoridad raros. Un toque de queda anunciado una vez es el hecho completo.
    #
    # Nace el 7/10/2026 para que Bahamas y San Cristóbal dejen de tener una
    # sola familia. Como toda familia nueva, no corrobora hasta los 60 días:
    # de eso se ocupa `_madura`, no esta función.
    for clave in ("oficial_gobernabilidad", "oficial_seguridad"):
        r = reglas.get(clave)
        if not r:
            continue
        for iso, serie in leer_serie(r["serie"]).items():
            v = serie.get(dia.isoformat(), 0)
            if v >= r.get("publicaciones_minimas", 1):
                salida.append({**r, "iso3": iso, "senal": clave, "clase": "hecho_duro",
                               "fecha": dia.isoformat(), "valor": v,
                               "detalle": (f"{int(v)} publicación(es) de un organismo "
                                           f"del Estado con vocabulario de "
                                           f"{r['eje']}")})

    # bloqueo nuevo: confirmado hoy en un país sin bloqueos en los 28 días previos
    r = reglas["ooni_bloqueo"]
    for iso, s in leer_serie("ooni_confirmados").items():
        v = s.get(dia.isoformat(), 0)
        previos = [s.get((dia - timedelta(days=k)).isoformat(), 0) for k in range(1, r["dias_sin_previo"] + 1)]
        if v >= r["confirmados_minimos"] and not any(previos):
            salida.append({**r, "iso3": iso, "senal": "ooni_bloqueo", "clase": "hecho_duro",
                           "fecha": dia.isoformat(), "valor": v,
                           "detalle": f"{int(v)} bloqueos confirmados, ninguno en los 28 días previos"})
    return salida


DIAS_PARA_CORROBORAR = 60


def _madura(familia: str, dia: date) -> bool:
    """¿Esta familia lleva midiendo lo suficiente como para corroborar?

    Por qué existe. El 22/9/2026 la primera alerta de la casa figuraba sostenida
    por dos familias y en sustancia la sostenía una: la familia de redes había
    arrancado el 20/9 y saltó de casi nada a cientos de mensajes diarios **en los
    33 Estados a la vez**. Eso no es un hecho de un país: es la puesta en marcha
    del recolector, y una familia sin línea de base no puede decir si algo se
    salió de lo normal.

    No se deduce de la serie —un feed leído hoy trae notas de hace meses y simula
    una historia que el recolector no tuvo—: se declara en `umbrales.json`,
    familia por familia, con la fecha en que empezó a medir."""
    conf = CONF.get("familias", {})
    ficha = conf.get(familia)
    if not isinstance(ficha, dict) or not ficha.get("desde"):
        return True          # familia sin declaración: se asume con historia
    # UNA FECHA DE HABILITACION EXPLICITA MANDA SOBRE LOS 60 DIAS.
    #
    # `desde` es un HECHO: cuando la familia empezo a recolectar, y no se toca.
    # `corrobora_desde` es una DECISION de la direccion, con su motivo escrito
    # en la ficha. Separarlas importa: adelantar la madurez falsificando la
    # fecha de arranque dejaria el registro mintiendo sobre cuanta historia
    # tiene la familia, que es justo el dato que la regla de los 60 dias usa.
    if ficha.get("corrobora_desde"):
        try:
            return dia >= date.fromisoformat(ficha["corrobora_desde"])
        except ValueError:
            pass
    try:
        desde = date.fromisoformat(ficha["desde"])
    except ValueError:
        return True
    return (dia - desde).days >= conf.get("dias_para_corroborar", 60)


def evaluar(dia: date, solo_duros: bool = False) -> list:
    """Las señales del día. Con `solo_duros`, **sólo las que no necesitan que el
    día haya terminado**.

    POR QUE EXISTE ESE MODO. El detector juzga siempre el día de AYER, y está
    bien: un día a medio llenar da desvíos falsos, porque la serie todavía no
    terminó de cargarse y cualquier valor parece bajo. Esa razón vale para la
    vía del desvío y **no vale para la de los hechos duros**.

    Un hecho duro no se compara contra nada: un organismo publicó un toque de
    queda, o tres mediciones independientes vieron caer internet y una no se
    recuperó. Eso es el hecho completo en el momento en que ocurre. Hacerlo
    esperar a que el día cierre le agregaba **hasta veintiocho horas** de demora
    a la única puerta que abre con una sola publicación y sin persistencia, que
    es justamente la que sirve para los Estados chicos.

    Y no puede producir un falso positivo por mirar un día incompleto: con menos
    datos el umbral se alcanza menos, nunca más. Si no llega hoy, la corrida de
    mañana sobre el día cerrado lo vuelve a ver. Duplicar tampoco puede:
    `triage.py` no abre un segundo expediente para el mismo Estado y eje dentro
    de la ventana.
    """
    sensibles = _sensibles(dia)
    crudas = _hechos_duros(dia)
    if not solo_duros:
        for senal, reglas in CONF["diarias"].items():
            crudas += _desvio_diario(senal, reglas, dia, sensibles)
            if CONF.get("zonas_activas", True):
                crudas += _desvio_zona(senal, reglas, dia)
        for senal, reglas in CONF["semanales"].items():
            crudas += _desvio_semanal(senal, reglas, dia)

    # corroboración: familias distintas por país y eje
    por_pais = {}
    for s in crudas:
        por_pais.setdefault(s["iso3"], []).append(s)
    salida = []
    for iso, lista in por_pais.items():
        ejes = {s["eje"] for s in lista}
        for eje in ejes:
            del_eje = [s for s in lista if s["eje"] == eje]
            familias = sorted({s["familia"] for s in del_eje})
            maduras = sorted({s["familia"] for s in del_eje if _madura(s["familia"], dia)})
            nuevas = [f for f in familias if f not in maduras]
            abre = [s for s in del_eje if s.get("abre", True)]
            if not abre:  # sólo GDELT: corrobora pero no abre
                continue
            salida.append({
                "iso3": iso, "eje": eje,
                "pais": (next((s.get("nombre_zona") for s in del_eje
                               if s.get("nombre_zona")), None)
                         or NOMBRE.get(iso, iso)),
                "zona": any(s.get("zona") for s in del_eje),
                "estados": next((s.get("estados") for s in del_eje
                                 if s.get("estados")), None),
                "hecho_duro": any(s["clase"] == "hecho_duro" for s in del_eje),
                "dos_ejes": len(ejes) > 1,
                "familias": familias,
                "familias_que_corroboran": maduras,
                "familias_en_puesta_en_marcha": nuevas,
                "fuente_unica": len(maduras) < 2,
                "tamano": max((s.get("veces") or 0) for s in del_eje),
                "senales": del_eje,
            })
    _corroborar_por_presencia(salida, dia)
    _vincular_zona_y_pais(salida)
    salida.sort(key=lambda x: (not x["hecho_duro"], not x["dos_ejes"], -len(x["familias"]), -x["tamano"]))
    return salida


SERIE_REDES = {"gobernabilidad": "redes_gobernabilidad", "seguridad": "redes_seguridad",
               "entorno informativo": "redes_informativo"}


def _corroborar_por_presencia(salida, dia):
    """Las redes todavía no tienen historia para medir desvíos. Mientras tanto
    confirman por presencia: mensajes del mismo país y eje, en las 72 horas previas,
    por encima del piso. Queda marcado así en la señal."""
    ventana = C["horas_corroboracion"] // 24
    for s in salida:
        if "redes" in s["familias"]:
            continue
        reglas = CONF["diarias"].get(SERIE_REDES[s["eje"]])
        serie = leer_serie(SERIE_REDES[s["eje"]]).get(s["iso3"], {})
        total = sum(serie.get((dia - timedelta(days=k)).isoformat(), 0) for k in range(ventana))
        if reglas and total >= reglas["piso"]:
            s["familias"] = sorted(s["familias"] + ["redes"])
            s["redes_por_presencia"] = int(total)
            # Sólo suma como segunda fuente si la serie de redes de ese país ya
            # tiene historia. Mientras arranca, es evidencia, no corroboración.
            if _madura("redes", dia):
                s["familias_que_corroboran"] = sorted(
                    s.get("familias_que_corroboran", []) + ["redes"])
            else:
                s["familias_en_puesta_en_marcha"] = sorted(
                    s.get("familias_en_puesta_en_marcha", []) + ["redes"])
            s["fuente_unica"] = len(s.get("familias_que_corroboran", [])) < 2



def _vincular_zona_y_pais(salida):
    """Cuando una zona y uno de sus Estados se mueven el mismo día y en el
    mismo eje, casi siempre es **un solo hecho visto de dos maneras**. Medido
    el 1/10/2026: cinco de ocho señales de zona coincidían con una de país.

    No se suprime ninguna de las dos. Suprimir la de zona perdería que el hecho
    cruza la frontera; suprimir la de país perdería de qué lado pesa. Lo que se
    hace es **vincularlas**, para que quien abra la alerta sepa que la otra
    existe y abra una sola."""
    zonas_hoy = [s for s in salida if s.get("zona")]
    paises_hoy = [s for s in salida if not s.get("zona")]
    for z in zonas_hoy:
        miembros = [p for p in paises_hoy
                    if p["iso3"] in (z.get("estados") or []) and p["eje"] == z["eje"]]
        if not miembros:
            continue
        z["tambien_como_pais"] = [p["iso3"] for p in miembros]
        for p in miembros:
            p.setdefault("tambien_como_zona", []).append(z["iso3"])

def escribir(dia: date, senales: list):
    carpeta = RAIZ / "senales"
    carpeta.mkdir(exist_ok=True)
    registro = {"fecha": dia.isoformat(), "umbrales_version": CONF["version"],
                "umbrales_huella": HUELLA, "cantidad": len(senales), "senales": senales}
    (carpeta / f"{dia}.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    lineas = [f"# FEMÓNOE · señales del {dia}", "",
              f"Umbrales versión {CONF['version']} (huella {HUELLA}). "
              f"**{len(senales)} {'señal' if len(senales) == 1 else 'señales'}** "
              f"{'pasó' if len(senales) == 1 else 'pasaron'} el umbral. Ninguna es una alerta todavía: "
              "la alerta la escribe una persona.", ""]
    if not senales:
        lineas.append("Sin señales. Ningún país de los 33 se salió de lo habitual.")
    for i, s in enumerate(senales, 1):
        marca = "HECHO DURO · " if s["hecho_duro"] else ""
        unica = " · **fuente única**" if s["fuente_unica"] else ""
        lineas.append(f"{i}. **{s['pais']}** · {s['eje']} · {marca}familias: {', '.join(s['familias'])}{unica}")
        for x in s["senales"]:
            det = x.get("detalle") or f"valor {x.get('valor')} contra mediana {x.get('mediana')}"
            lineas.append(f"   - {x.get('codigo')} `{x['senal']}`: {det}")
    (carpeta / "ultimo.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--ensayo":
        dias = int(sys.argv[2])
        cuenta = {}
        for k in range(dias, 0, -1):
            d = date.today() - timedelta(days=k)
            for s in evaluar(d):
                clave = (s["eje"], "duro" if s["hecho_duro"] else "desvío")
                cuenta[clave] = cuenta.get(clave, 0) + 1
        total = sum(cuenta.values())
        print(f"Ensayo de {dias} días: {total} señales, {total / dias * 7:.1f} por semana")
        for (eje, clase), n in sorted(cuenta.items()):
            print(f"  {eje:22s} {clase:7s} {n:5d}  ({n / dias * 7:.1f}/semana)")
        return
    dia = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today() - timedelta(days=1)
    senales = evaluar(dia)
    escribir(dia, senales)
    print(f"{dia}: {len(senales)} señales")

    # Y EL DIA EN CURSO, SOLO POR HECHOS DUROS. Ver `evaluar`: lo que no se
    # compara contra una linea de base no necesita que el dia haya terminado, y
    # hacerlo esperar le agregaba hasta 28 horas a la puerta mas rapida que
    # tiene la casa. Se saltea si se pidio un dia explicito: ahi se esta
    # reconstruyendo historia, no vigilando.
    if len(sys.argv) <= 1:
        hoy = date.today()
        en_curso = evaluar(hoy, solo_duros=True)
        if en_curso:
            escribir(hoy, en_curso)
        print(f"{hoy} (en curso, solo hechos duros): {len(en_curso)} señales")


if __name__ == "__main__":
    main()
