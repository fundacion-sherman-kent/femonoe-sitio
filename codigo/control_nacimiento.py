# -*- coding: utf-8 -*-
"""FEMONOE · el valor con que una alerta nacio contra el que la serie tiene hoy.

**Por que existe.** El 31/12/2026 se corrio el panel ciego sobre tres borradores
y uno de los seis puestos encontro esto: `ooni_panel` para Cuba el 29 de diciembre
valia **155** en el commit de ese dia y hoy vale **139**; `redes_informativo` paso
de **17** a **22**. Verificado contra el historial. Del otro lado, un expediente
nacio con 435 eventos de protesta y el archivo del 31 da **501**.

**Por que importa mas de lo que parece.** La direccion ya habia prohibido que un
criterio de resolucion se apoye en `datos/series/`. Esto es otra cosa y es peor:
**una alerta nace sobre un numero que despues cambia**. La que disparo con 155 hoy
no podria justificar su propio nacimiento con el archivo en la mano. El umbral que
se cruzo se cruzo contra un valor que ya no existe.

No es una falla del colector: las fuentes reescriben hacia atras —OONI consolida
mediciones que llegan tarde, GDELT recodifica— y esta bien que la serie mejore. Lo
que no esta bien es que **nadie lo mire**. La casa se entero por un analista que
fue a buscar otra cosa.

**Que mide.** Para cada alerta, cada senal que la hizo nacer: el valor asentado en
`senal.detalle` contra el valor que hoy tiene esa serie en ese pais y esa fecha.
Es una cuenta, no una opinion.

**Que NO hace, y es deliberado.** No frena nada y no corrige nada. La alerta ya
nacio, el juicio ya se emitio sobre el numero de entonces, y reescribirle el valor
seria falsificar el nacimiento. Lo unico que corresponde es **decirlo**, para que
la curaduria sepa que el piso se movio debajo de un juicio que ya esta escrito.

**Una ausencia no es un cero** (F-07). Si la serie no existe, o no tiene fila de
ese pais en esa fecha, NO se informa como diferencia: se informa como no medible,
con su motivo. Una fila que desaparecio es un dato distinto de una fila que cambio,
y confundirlos seria cambiar de victima.
"""
import csv
import io
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"
SERIES = RAIZ / "datos" / "series"
EVENTOS = RAIZ / "datos" / "eventos"

# Diferencia relativa por debajo de la cual no se informa: es ruido de coma
# flotante al ir y volver por JSON, no una reescritura de la fuente.
EPSILON = 1e-9


def _serie(nombre):
    """Devuelve {(iso3, fecha): valor} o None si la senal no esta en ningun lado.

    Una senal de FEMONOE viene en DOS formas y la primera version de este control
    solo conocia una. Las series viven en `datos/series/<nombre>.csv` con una
    columna `valor`. Los eventos viven en `datos/eventos/<nombre>.json` como una
    lista de hechos discretos SIN valor: ahi el valor de la alerta es el RECUENTO
    de eventos de ese pais en ese dia. Mirando solo las series, este control
    informaba que `ioda_corte` no estaba en el deposito; esta, y es medible.
    Siete alertas quedaron senaladas por un defecto del control y no de los datos
    —el falso positivo que F-07 describe, cometido por el control que F-08 pidio—.
    """
    f = SERIES / ("%s.csv" % nombre)
    if f.is_file():
        d = {}
        with io.open(f, encoding="utf-8") as fh:
            for x in csv.DictReader(fh):
                try:
                    d[(x["iso3"], x["fecha"])] = float(x["valor"])
                except (KeyError, TypeError, ValueError):
                    continue
        return d

    f = EVENTOS / ("%s.json" % nombre)
    if f.is_file():
        try:
            ev = json.loads(io.open(f, encoding="utf-8").read())
        except ValueError:
            return None
        if not isinstance(ev, list):
            return None
        d = {}
        for e in ev:
            k = (e.get("iso3"), e.get("fecha"))
            if k[0] and k[1]:
                d[k] = d.get(k, 0.0) + 1.0
        return d

    return None


def main():
    cache = {}
    movidas, sin_medir = [], []

    for f in sorted(ALERTAS.glob("*.json")):
        # Solo las alertas mismas: los juicios de panel y los dictamenes no
        # tienen senal propia.
        if any(s in f.stem for s in ("-indicadores", "-contexto", "-dictamen")):
            continue
        try:
            a = json.loads(io.open(f, encoding="utf-8").read())
        except ValueError:
            continue
        senal = a.get("senal") or {}
        fecha, iso3 = senal.get("fecha"), a.get("iso3")
        if not fecha or not iso3:
            continue

        for d in (senal.get("detalle") or []):
            nombre, valor = d.get("senal"), d.get("valor")
            if not nombre or valor is None:
                continue
            if nombre not in cache:
                cache[nombre] = _serie(nombre)
            s = cache[nombre]
            if s is None:
                sin_medir.append((a.get("id"), nombre, "la senal no esta ni en series ni en eventos"))
                continue
            if (iso3, fecha) not in s:
                sin_medir.append((a.get("id"), nombre,
                                  "ya no hay dato de %s para el %s" % (iso3, fecha)))
                continue
            ahora = s[(iso3, fecha)]
            base = max(abs(float(valor)), abs(ahora), 1.0)
            if abs(ahora - float(valor)) / base > EPSILON:
                movidas.append((a.get("id"), a.get("estado"), nombre,
                                float(valor), ahora, fecha))

    if movidas:
        print("ALTO. El valor con que nacieron %d senales NO es el que la fuente da hoy."
              % len(movidas))
        print()
        for ident, estado, nombre, antes, ahora, fecha in movidas:
            print("  %s  [%s]" % (ident, estado))
            print("      %s del %s: nacio con %g, hoy vale %g"
                  % (nombre, fecha, antes, ahora))
        print()
        print("  No se corrige ninguno: la alerta ya nacio y el juicio ya se emitio sobre")
        print("  el numero de entonces. Reescribirle el valor seria falsificar el")
        print("  nacimiento. Lo que corresponde es que la curaduria sepa que el piso se")
        print("  movio debajo de un juicio que ya esta escrito, y decida si el umbral")
        print("  seguiria cruzado con el valor de hoy.")

    if sin_medir:
        if movidas:
            print()
        print("NO SE PUEDE MEDIR %d senales, y eso NO quiere decir que esten bien:" % len(sin_medir))
        for ident, nombre, motivo in sin_medir:
            print("  %s · %s · %s" % (ident, nombre, motivo))
        print()
        print("  Una fila que desaparecio es un dato distinto de una fila que cambio.")

    if not movidas and not sin_medir:
        print("Todas las senales valen hoy lo que valian al nacer.")

    # No frena: informar es todo lo que corresponde.
    return 0


if __name__ == "__main__":
    sys.exit(main())
