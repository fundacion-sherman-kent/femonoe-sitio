# -*- coding: utf-8 -*-
"""FEMONOE · que cada alerta nacida tenga su expediente antes de que el panel trabaje.

**Por que existe.** El 31/12/2026, corriendo el panel ciego sobre tres borradores,
los DOS puestos de `2026-12-29-CUB-I` informaron lo mismo por separado: el
expediente de esa alerta no existe. Sus tres hermanas de la misma fecha y la misma
corrida lo tienen. Cada uno reconstruyo serie, tasa base y antecedentes desde cero,
sin saber que el otro estaba haciendo el mismo trabajo dos veces.

**Por que no lo vio nadie.** El expediente es insumo del panel, no producto de la
casa: no se publica, no entra al contrato del tablero y no rompe nada al faltar.
El analista lo nota recien cuando va a leerlo, y para entonces ya esta adentro del
encargo y lo resuelve como puede. Es L-15 una vez mas —un paso autorizado a fallar
necesita un detector de su propia ausencia—, y el paso es el robot que arma el
expediente, que puede fallar en una alerta y seguir con las otras sin decirlo.

**Por que importa aunque el analista se las arregle.** Porque se las arregla. El
juicio sale igual, con el mismo formato y la misma apariencia de respaldo, pero
construido sobre una reconstruccion hecha a las apuradas en lugar de sobre la
prensa filtrada y la tasa base ya medidas. La falta no se ve en el producto: se ve
en la calidad, que es donde no se mide. Y el puesto que lo declara queda en
desventaja frente al que no se dio cuenta.

**Que mide.** Una cuenta: para cada alerta que no esta descartada, si existe su
`alertas/<id>-expediente.md` y si tiene contenido. Nada mas.

**Que NO hace.** No arma el expediente faltante —eso es trabajo del robot, y
fabricarlo aca seria inventar el insumo del juicio— y no frena la corrida.
"""
import io
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"

# Un expediente por debajo de esto esta, pero no dice nada: se informa igual que
# si faltara, porque el analista lo abre y no encuentra con que trabajar.
MINIMO_BYTES = 300

# Estados en los que ya no hace falta: la alerta murio o ya se resolvio, y el
# panel no va a volver a leerla.
SIN_PANEL = ("descartada", "vencida")


def main():
    faltan, flacos = [], []

    for f in sorted(ALERTAS.glob("*.json")):
        if any(s in f.stem for s in ("-indicadores", "-contexto", "-dictamen")):
            continue
        try:
            a = json.loads(io.open(f, encoding="utf-8").read())
        except ValueError:
            continue
        if (a.get("estado") or "") in SIN_PANEL:
            continue
        ident = a.get("id") or f.stem
        exp = ALERTAS / ("%s-expediente.md" % ident)
        if not exp.is_file():
            faltan.append((ident, a.get("estado")))
        elif exp.stat().st_size < MINIMO_BYTES:
            flacos.append((ident, a.get("estado"), exp.stat().st_size))

    if faltan:
        print("ALTO. %d alertas nacieron SIN expediente." % len(faltan))
        for ident, estado in faltan:
            print("  %s  [%s]" % (ident, estado))
        print()
        print("  El panel de esas alertas trabaja a ciegas: sin la prensa filtrada por el")
        print("  eje y sin la tasa base ya medida. El juicio sale igual y con la misma")
        print("  apariencia de respaldo, asi que la falta no se ve en el producto.")
        print("  No se arma aca: el expediente lo arma el robot, y fabricarlo seria")
        print("  inventar el insumo del juicio.")

    if flacos:
        if faltan:
            print()
        print("%d expedientes estan pero no dicen nada:" % len(flacos))
        for ident, estado, n in flacos:
            print("  %s  [%s] · %d bytes" % (ident, estado, n))

    if not faltan and not flacos:
        print("Todas las alertas vivas tienen su expediente.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
