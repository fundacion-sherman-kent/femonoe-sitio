# -*- coding: utf-8 -*-
"""Control: `alertas.json` no cambia de forma sin avisar.

**POR QUE EXISTE.** Desde el 4/12/2026 ese archivo es un CONTRATO con otro
producto: Ysyry lo lee para mostrar las alertas del corredor de la Hidrovia y
dejo el raspado del HTML solo como respaldo. Su regla es explicita: **si la
version es desconocida, vuelve al respaldo**; si la forma cambia y la version
NO sube, Ysyry sigue leyendo y lo que le llega esta mal.

Es decir que un retoque nuestro puede romper el producto de otro, en silencio y
sin que ninguno de los dos se entere. Esta casa ya pago varias veces el mismo
modo de falla: lo que no falla solo en rojo no se sostiene.

**QUE MIRA.** La huella de la FORMA -que campos tiene el archivo y que campos
tiene cada alerta-, no los datos. Si la forma cambia:

  * y `version` subio, el control acepta el cambio y guarda la huella nueva.
    Eso es un cambio declarado, que es lo que Ysyry sabe manejar.
  * y `version` NO subio, el control se pone en ROJO y dice exactamente que
    campo entro o salio.

**LO QUE NO HACE.** No sube la version solo. Subirla es decir "esto cambio a
proposito", y eso lo decide quien hizo el cambio, no un control.

    python control_contrato.py
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ARCHIVO = RAIZ / "tablero" / "alertas.json"
HUELLA = RAIZ / "datos" / "contrato-alertas.json"


def _forma(d):
    """Los campos, no los datos."""
    alertas = d.get("alertas") or []
    campos = sorted({k for a in alertas for k in a})
    return {"version": d.get("version"),
            "campos_raiz": sorted(k for k in d),
            "campos_alerta": campos}


def main():
    if not ARCHIVO.exists():
        print("Control del contrato: todavia no hay alertas.json. Nada que comparar.")
        return
    ahora = _forma(json.loads(ARCHIVO.read_text(encoding="utf-8")))
    if not HUELLA.exists():
        HUELLA.parent.mkdir(parents=True, exist_ok=True)
        HUELLA.write_text(json.dumps(
            {**ahora, "_que_es": "La forma de alertas.json tal como la lee Ysyry. "
             "Si cambia sin que suba `version`, el control se pone en rojo."},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"Control del contrato: huella inicial guardada (version {ahora['version']}, "
              f"{len(ahora['campos_alerta'])} campos por alerta).")
        return
    antes = json.loads(HUELLA.read_text(encoding="utf-8"))
    cambio = (ahora["campos_raiz"] != antes.get("campos_raiz")
              or ahora["campos_alerta"] != antes.get("campos_alerta"))
    if not cambio:
        print(f"Control del contrato: la forma no cambio (version {ahora['version']}).")
        return
    entraron = sorted(set(ahora["campos_alerta"]) - set(antes.get("campos_alerta") or []))
    salieron = sorted(set(antes.get("campos_alerta") or []) - set(ahora["campos_alerta"]))
    entraron += ["(raiz) " + x for x in
                 sorted(set(ahora["campos_raiz"]) - set(antes.get("campos_raiz") or []))]
    salieron += ["(raiz) " + x for x in
                 sorted(set(antes.get("campos_raiz") or []) - set(ahora["campos_raiz"]))]
    if ahora["version"] != antes.get("version"):
        HUELLA.write_text(json.dumps(
            {**ahora, "_que_es": antes.get("_que_es", "")}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
        print(f"Control del contrato: la forma cambio Y la version subio "
              f"({antes.get('version')} a {ahora['version']}). Cambio declarado, huella guardada.")
        if entraron:
            print(f"  entraron: {', '.join(entraron)}")
        if salieron:
            print(f"  salieron: {', '.join(salieron)}")
        return
    print(f"CONTROL DEL CONTRATO EN ROJO: la forma de alertas.json cambio y "
          f"`version` sigue en {ahora['version']}.")
    if entraron:
        print(f"  entraron: {', '.join(entraron)}")
    if salieron:
        print(f"  salieron: {', '.join(salieron)}")
    print("  Ysyry lee este archivo y SOLO vuelve a su respaldo si la version le resulta")
    print("  desconocida. Con la misma version sigue leyendo, y lo que le llega esta mal.")
    print("  Se sube `version` en tablero.py si el cambio es a proposito; si no, se revierte.")
    sys.exit(0)   # informa, no tumba la corrida: el que decide es quien lee esto


if __name__ == "__main__":
    main()
