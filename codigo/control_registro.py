# -*- coding: utf-8 -*-
"""Control: ninguna alerta termina su vida sin quedar anotada en el registro.

**POR QUE EXISTE, y es un defecto propio y reciente.** El 1/12/2026 la Oficina
curó y publicó dos alertas **editando los expedientes a mano** en vez de usar
`alerta.py`. El estado quedó bien y las páginas salieron bien. Lo que no se hizo
fue la ANOTACIÓN en `curaduria/registro.jsonl` — y de ese registro, y de ningún
otro lado, aprende el aprendiz de curaduría.

O sea: la casa venía dejando sin comer al único mecanismo que diseñó para
automatizar el juicio, **justo mientras la dirección pedía automatizarlo**. Y no
se enteró por ningún control: se enteró porque alguien fue a mirar.

**Qué mira.** Toda alerta en estado terminal —publicada, descartada, vencida—
tiene que tener al menos una línea en el registro. Si no la tiene, su curaduría
se perdió: no hay de qué aprender y el aprendiz cuenta mal su propia tasa.

**Por qué no lo arregla solo.** Podría escribir la línea faltante, y sería peor:
inventaría un motivo que nadie escribió. Un registro de aprendizaje con motivos
inventados enseña lo que nadie decidió. El control dice qué falta y quién lo
escribió lo escribe.

    python control_registro.py
"""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"
REGISTRO = RAIZ / "curaduria" / "registro.jsonl"
SALIDA = RAIZ / "datos" / "control-registro.json"
TERMINALES = {"publicada", "descartada", "vencida", "curada"}


def _alertas():
    for f in sorted(ALERTAS.glob("20*.json")):
        if re.search(r"-(contexto|indicadores|dictamen|expediente)\.json$", f.name):
            continue
        try:
            yield json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue


def revisar():
    anotadas = set()
    if REGISTRO.exists():
        for linea in REGISTRO.read_text(encoding="utf-8").splitlines():
            if not linea.strip():
                continue
            try:
                anotadas.add(json.loads(linea)["id"])
            except (ValueError, KeyError):
                continue
    faltan = [{"id": a["id"], "estado": a.get("estado"),
               "curada_el": (a.get("curaduria") or {}).get("fecha"),
               "descartada_el": (a.get("descarte") or {}).get("fecha")}
              for a in _alertas()
              if a.get("estado") in TERMINALES and a["id"] not in anotadas]
    total = sum(1 for a in _alertas() if a.get("estado") in TERMINALES)
    return faltan, total, len(anotadas)


def main():
    faltan, total, anotadas = revisar()
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(
        {"alertas_terminadas": total, "lineas_en_el_registro": anotadas,
         "sin_anotar": faltan,
         "_que_es": "Alertas que terminaron su vida y no quedaron en el registro de "
                    "curaduria. Cada una es una leccion que el aprendiz nunca va a ver."},
        ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not faltan:
        print(f"Control del registro: {total} alertas terminadas, todas anotadas.")
        return
    print(f"CONTROL DEL REGISTRO EN ROJO: {len(faltan)} de {total} alertas "
          f"terminaron sin quedar anotadas.")
    for f in faltan:
        print(f"  {f['id']} · {f['estado']}")
    print("  De ese registro aprende el aprendiz. Lo que no esta anotado no se aprende,")
    print("  y el aprendiz cuenta mal su propia tasa. Se anota con el motivo REAL,")
    print("  escrito por quien curo: este control no lo inventa.")


if __name__ == "__main__":
    main()
