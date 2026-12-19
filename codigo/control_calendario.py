# -*- coding: utf-8 -*-
"""Control del calendario institucional · FEMONOE.

**POR QUE EXISTE.** El calendario falla callado. No se cae, no tira error, no
pone nada en rojo: simplemente no tiene el nodo, y el expediente sale igual. El
9/12/2026 las dos alertas que la direccion publico colgaban las dos de una fecha
institucional, y el calendario no tenia ninguna de las dos: Panama no tenia una
sola entrada y Guatemala solo tenia nodos generados por regla, sin confirmar. En
las tres semanas anteriores el mismo vacio se cobro cuatro juicios mas -Haiti y
Belice el 17/11, Venezuela y Colombia el 1/12-, y las seis veces lo encontro un
analista leyendo, no un control.

Lo que un analista encuentra leyendo, lo encuentra una vez. Esto lo mira todos
los dias, y lo que mira es lo que ya fallo:

  1. **Estados sin nada**: ni una fecha ni una regla. Es el caso que hace que la
     frase \"sin fechas institucionales\" parezca un hallazgo.
  2. **Alertas vigentes sin un solo nodo dentro de su propia ventana.** Es
     exactamente lo que paso con las dos del 9/12, y es lo unico de esta lista
     que puede frenar un juicio en curso.
  3. **Reglas que no generan nada** en el horizonte: una regla cargada que no
     produce nodos esta rota o vencida.
  4. **Fechas de un solo uso ya pasadas**: la basura que nadie limpia y que deja
     un calendario que parece lleno y esta muerto.
  5. **Estados cuya regla esta vacia a proposito**, que no son una falta y se
     listan aparte para que no se cuenten como tal.

No arregla nada solo, y no debe: cargar un nodo es leer una norma y decidir si
la fuente alcanza, y eso es juicio. Lo que hace es que el vacio tenga voz.

  python control_calendario.py           informe completo
  python control_calendario.py --breve   solo lo que esta mal, para el flujo
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
# **366 y no 180, y el motivo es una regla real.** Paraguay sesiona del 1 de julio
# al 30 de junio: sus dos nodos caen el mismo par de dias cada año, y medio año
# cualquiera puede no contener ninguno de los dos. Con 180 dias este control
# acusaba a Paraguay de tener la regla rota el 9/12/2026, y la regla estaba bien.
# Un año es el periodo correcto: toda regla anual tiene que producir algo en un
# año, y el colector carga hasta 540 dias adelante, asi que mirar 366 no se cae
# del borde de lo cargado.
HORIZONTE = 366
VENTANA_ALERTA = 0     # margen: un nodo justo fuera de la ventana no cuenta


def _cargar(nombre, por_defecto):
    f = RAIZ / nombre
    if not f.exists():
        return por_defecto
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        return por_defecto


def revisar():
    hoy = date.today()
    cal = _cargar("calendario.json", [])
    base = _cargar("calendario_base.json", {})
    # El padron sale de `comun.padron()` y no de `padron.json`: ese archivo no
    # guarda la misma forma, y leerlo directo fue el primer error de este control.
    sys.path.insert(0, str(RAIZ / "colectores"))
    from comun import padron as _p
    padron = _p()
    isos = [p["iso3"] for p in padron]
    nombres = {p["iso3"]: p.get("pais", p["iso3"]) for p in padron}

    periodos = {p["iso3"]: p for p in (base.get("periodos") or [])}
    con_regla = {i for i, p in periodos.items() if p.get("sesiones")}
    con_regla |= {a["iso3"] for a in (base.get("anuales") or []) if a.get("iso3")}
    a_mano = {f["iso3"] for f in (base.get("fechas") or []) if f.get("iso3")}
    vacia_a_proposito = {i for i, p in periodos.items() if not p.get("sesiones")}
    con_nodo = {e["iso3"] for e in cal}

    hallazgos = []
    ventanas_vivas = []

    # 1 · Estados sin una sola fecha ni una sola regla.
    sin_nada = sorted(i for i in isos
                      if i not in con_nodo and i not in con_regla and i not in a_mano
                      and i not in vacia_a_proposito)
    if sin_nada:
        hallazgos.append(("sin nada cargado", "rojo",
                          f"{len(sin_nada)} Estado(s) no tienen ni una fecha ni una regla, "
                          f"y tampoco una regla declarada vacia a proposito: "
                          + ", ".join(f"{i} ({nombres.get(i, i)})" for i in sin_nada)))

    # 2 · Alertas vigentes sin un nodo en su propia ventana. El que importa.
    for f in sorted((RAIZ / "alertas").glob("*.json")):
        if f.stem.endswith(("-indicadores", "-contexto", "-dictamen")):
            continue
        a = _cargar(f"alertas/{f.name}", {})
        if a.get("estado") not in ("publicada", "curada", "borrador"):
            continue
        vence = (a.get("juicio") or {}).get("vence")
        nace = a.get("nace")
        if not (vence and nace):
            continue
        # Un borrador antes del panel lleva `vence: COMPLETAR`, que es su estado
        # normal y no un defecto: se saltea sin ruido. El que no se saltea es el
        # borrador que YA tiene ventana, porque ese ya se esta juzgando.
        try:
            desde = date.fromisoformat(nace) - timedelta(days=VENTANA_ALERTA)
            hasta = date.fromisoformat(vence) + timedelta(days=VENTANA_ALERTA)
        except ValueError:
            continue
        if hasta < hoy:
            continue
        ventanas_vivas.append({"iso3": a.get("iso3"), "desde": desde.isoformat(),
                                "hasta": hasta.isoformat(), "id": a["id"]})
        dentro = [e for e in cal if e["iso3"] == a.get("iso3")
                  and desde.isoformat() <= e["fecha"] <= hasta.isoformat()]
        if not dentro:
            hallazgos.append(("alerta sin nodo en su ventana", "rojo",
                              f"{a['id']} corre del {nace} al {vence} y el calendario de "
                              f"{a.get('iso3')} no tiene NI UN nodo en esa ventana. Si el juicio "
                              f"se apoya en una fecha institucional, esa fecha no esta cargada."))
        elif not any(e.get("confirmado") for e in dentro):
            hallazgos.append(("alerta con nodos sin confirmar", "amarillo",
                              f"{a['id']}: los {len(dentro)} nodo(s) de su ventana estan todos "
                              f"sin confirmar en primario. Sirven para mirar mejor, no para "
                              f"sostener un juicio de confianza alta."))

    # 3 · Reglas cargadas que no producen nada en el horizonte.
    tope = (hoy + timedelta(days=HORIZONTE)).isoformat()
    for iso in sorted(con_regla):
        futuros = [e for e in cal if e["iso3"] == iso and hoy.isoformat() <= e["fecha"] <= tope]
        if not futuros:
            hallazgos.append(("regla que no genera nada", "amarillo",
                              f"{iso} tiene regla cargada y no produce ningun nodo en los "
                              f"proximos {HORIZONTE} dias. O la regla esta mal escrita, o el "
                              f"colector no corrio desde que se cargo."))

    # 4 · Fechas de un solo uso ya pasadas: basura que nadie limpia.
    #
    # **Pero una fecha pasada que una alerta VIVA todavía tiene en su ventana no
    # es basura: es parte de su expediente.** Sin esta salvedad el control pedía
    # borrar el cierre de impugnaciones venezolano del 5/12/2026 mientras la
    # alerta `2026-11-27-VEN-G` corría hasta el 19/12 y lo usaba. Un control que
    # pide romper un expediente abierto se desobedece una vez y se ignora para
    # siempre.
    viejas = [f for f in (base.get("fechas") or [])
              if f.get("fecha") and f["fecha"] < hoy.isoformat()
              and not any(v["iso3"] == f.get("iso3")
                          and v["desde"] <= f["fecha"] <= v["hasta"] for v in ventanas_vivas)]
    if viejas:
        hallazgos.append(("fechas de un solo uso ya vencidas", "amarillo",
                          f"{len(viejas)} fecha(s) cargadas a mano ya pasaron y siguen en el "
                          f"archivo: " + ", ".join(f"{f['iso3']} {f['fecha']}" for f in viejas[:8])
                          + ". Un calendario que parece lleno y esta muerto es peor que uno vacio."))

    # 5 · Estados sobre los que NADIE DECIDIÓ si tienen regla de sesiones.
    #
    # No es lo mismo que el caso 1. Acá el Estado puede tener fechas cargadas a
    # mano por un panel —Colombia y Venezuela las tienen— y verse completo,
    # mientras su regla anual no existe: ni cargada ni declarada vacía. Las
    # fechas a mano se vencen en un año; la regla no. Un Estado así parece
    # atendido y vuelve a quedar vacío solo.
    sin_decidir = sorted(i for i in isos if i not in periodos)
    if sin_decidir:
        hallazgos.append(("regla de sesiones sin decidir", "amarillo",
                          f"{len(sin_decidir)} Estado(s) no tienen regla de sesiones cargada "
                          f"NI declarada vacía a propósito: " + ", ".join(sin_decidir)
                          + ". Puede que tengan fechas a mano y parezcan atendidos, pero una "
                          "fecha a mano se vence en un año y una regla no."))

    # 6 · LO ESCRITO A MANO QUE DESAPARECIO DEL CALENDARIO GENERADO.
    #
    # **Este control existe por un defecto real, encontrado el 9/12/2026.** El
    # calendario se arma mezclando cuatro origenes —lo cotejado, lo escrito a
    # mano en `calendario_base.json`, lo que generan las reglas de sesiones y lo
    # que generan las fechas anuales— y el que mezclaba armaba su indice con una
    # comprension de diccionario, donde la ULTIMA entrada pisa a la primera. Una
    # regla generada borraba en silencio una fecha que un panel habia cargado a
    # mano: el cierre del periodo venezolano, el 15 de diciembre, iba a tapar el
    # plazo de sancion del Presupuesto 2027 que estaba cargado ese mismo dia,
    # dentro de la ventana de una alerta viva.
    #
    # El defecto se arreglo. Este control esta para el proximo: cada entrada
    # escrita a mano tiene que seguir estando, con su texto, en el calendario
    # que se publica. **En rojo, porque lo que se pierde es trabajo de un panel
    # y nadie se entera: el archivo generado se ve completo.**
    por_clave = {(e["iso3"], e["fecha"]): e for e in cal}
    perdidas = []
    for f in (base.get("fechas") or []):
        if not (f.get("iso3") and f.get("fecha")):
            continue
        viva = por_clave.get((f["iso3"], f["fecha"]))
        titulo = (f.get("titulo") or "").strip()
        if viva is None:
            perdidas.append(f"{f['iso3']} {f['fecha']} desaparecio entero")
        elif titulo and titulo not in (viva.get("titulo") or ""):
            perdidas.append(f"{f['iso3']} {f['fecha']} perdio su texto: "
                            f"dice \"{(viva.get('titulo') or '')[:60]}\"")
    if perdidas:
        hallazgos.append(("lo escrito a mano se perdio", "rojo",
                          f"{len(perdidas)} entrada(s) de `calendario_base.json` no llegaron "
                          f"enteras al calendario publicado: " + " · ".join(perdidas)
                          + ". Eso es trabajo de un panel borrado por un proceso."))

    return hallazgos, {
        "estados": len(isos), "con_nodo": len(con_nodo),
        "con_regla": len(con_regla), "a_mano": len(a_mano),
        "vacia_a_proposito": sorted(vacia_a_proposito), "sin_nada": sin_nada,
        "nodos": len(cal),
        "confirmados": sum(1 for e in cal if e.get("confirmado")),
        "futuros": sum(1 for e in cal if e["fecha"] >= hoy.isoformat()),
    }


def main():
    hallazgos, r = revisar()
    breve = "--breve" in sys.argv
    if not breve:
        print(f"Calendario institucional: {r['nodos']} nodos en {r['con_nodo']} de "
              f"{r['estados']} Estados · {r['futuros']} por venir · "
              f"{r['confirmados']} confirmados en primario")
        print(f"  con regla de sesiones o anual: {r['con_regla']} · "
              f"con fechas a mano: {r['a_mano']}")
        print(f"  con la regla vacia A PROPOSITO ({len(r['vacia_a_proposito'])}): "
              + ", ".join(r["vacia_a_proposito"]))
        print()
    if not hallazgos:
        print("Control del calendario: sin hallazgos.")
        return 0
    rojos = [h for h in hallazgos if h[1] == "rojo"]
    for control, color, texto in hallazgos:
        print(f"  [{color.upper()}] {control}: {texto}")
    print()
    print(f"Control del calendario: {len(hallazgos)} hallazgo(s), {len(rojos)} en rojo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
