# -*- coding: utf-8 -*-
"""Hechos acreditados · lo que ocurrió, publicado en tiempo real y SIN juicio.

**QUE ES Y QUE NO ES.** Una alerta anuncia un hecho que todavía no pasó, con
probabilidad, plazo y criterio de resolución, y pasa por panel ciego y disenso.
Un **hecho acreditado** no anuncia nada: dice que algo ocurrió, con su medición
y su fuente. No lleva probabilidad ni plazo porque no hay nada que predecir, y
por eso puede salir sin que nadie lo juzgue: **no hay juicio que automatizar.**

Autorizado por la dirección el 1/12/2026 como «nivel uno» de la puesta en
tiempo real.

**POR QUE SOLO ALGUNAS CLASES, y es la decisión que define este programa.**
Los hechos duros de la casa son de dos naturalezas distintas:

  * **Mediciones** —I-1 cortes de internet, I-2 bloqueos confirmados, S-3
    muertes—. Son recuentos de instrumentos independientes. No hay frase que
    interpretar: o tres mediciones vieron caer internet y una no se recuperó, o
    no. **Estas salen solas.**

  * **Textos** —G-8 y S-9, la familia `oficial`—. Dependen de leer un titular y
    hacerlo coincidir con un vocabulario. El 28/11/2026 el PRIMER hecho que esa
    puerta produjo en su vida fue un operativo policial para la final de la Copa
    Libertadores: la cadena funcionó entera sobre un partido de fútbol. **Estas
    NO salen solas**: avisan al instante por Telegram, y esperan una lectura.

La regla, en una línea: **tiempo real donde el hecho es una medición; lectura
humana donde el hecho es una frase.**

    python hechos.py            mira el día y escribe los que correspondan
    python hechos.py --ver      muestra los acreditados vigentes
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SENALES = RAIZ / "senales"
CARPETA = RAIZ / "hechos"

# Las clases que pueden publicarse sin lectura. Agregar una acá es una decisión
# de la dirección, no una mejora: significa que algo sale sin que nadie lo lea.
MEDICIONES = {
    "I-1": "corte de internet",
    "I-2": "bloqueo de internet confirmado",
    "S-3": "hecho grave con víctimas",
}
# Las que avisan pero NO se publican solas, y por qué.
TEXTOS = {
    "G-8": "medida de excepción publicada por un organismo del Estado",
    "S-9": "medida de excepción publicada por un organismo del Estado",
}
DIAS_VISIBLE = 7     # un hecho acreditado se muestra una semana y después baja


def _del_dia(dia):
    f = SENALES / f"{dia}.json"
    if not f.exists():
        return []
    return json.loads(f.read_text(encoding="utf-8")).get("senales") or []


def _acreditables(dia):
    """Los hechos de medición del día, uno por (Estado, código)."""
    salida, vistos = [], set()
    for s in _del_dia(dia):
        if not s.get("hecho_duro"):
            continue
        for det in s.get("senales") or []:
            codigo = det.get("codigo")
            if codigo not in MEDICIONES or det.get("clase") != "hecho_duro":
                continue
            clave = (s["iso3"], codigo, dia)
            if clave in vistos:
                continue
            vistos.add(clave)
            salida.append({
                "id": f"{dia}-{s['iso3']}-{codigo}",
                "fecha": str(dia), "iso3": s["iso3"], "pais": s.get("pais"),
                "eje": s.get("eje"), "codigo": codigo, "clase": MEDICIONES[codigo],
                "detalle": det.get("detalle") or "",
                "familia": det.get("familia"),
                "familias": s.get("familias") or [],
                "visto_a_las": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "leyenda": ("Esto NO es una alerta y no anuncia nada. Es un hecho "
                            "ocurrido, medido por instrumentos independientes y "
                            "publicado sin juicio de esta casa. No lleva probabilidad "
                            "ni plazo porque no hay nada que predecir."),
            })
    return salida


def _pendientes_de_lectura(dia):
    """Los de la familia `oficial`: avisan, no se publican solos."""
    salida = []
    for s in _del_dia(dia):
        for det in s.get("senales") or []:
            if det.get("codigo") in TEXTOS and det.get("clase") == "hecho_duro":
                salida.append((s["iso3"], det.get("codigo"), det.get("detalle") or ""))
    return salida


def main():
    CARPETA.mkdir(exist_ok=True)
    if "--ver" in sys.argv:
        hoy = date.today()
        vivos = []
        for f in sorted(CARPETA.glob("*.json")):
            h = json.loads(f.read_text(encoding="utf-8"))
            if (hoy - date.fromisoformat(h["fecha"])).days <= DIAS_VISIBLE:
                vivos.append(h)
        print(f"Hechos acreditados vigentes: {len(vivos)}")
        for h in vivos:
            print(f"  {h['fecha']} {h['iso3']} {h['codigo']} · {h['detalle'][:80]}")
        return

    # El día en curso y el anterior: el detector ya mira los dos.
    nuevos = 0
    for k in (0, 1):
        dia = date.today() - timedelta(days=k)
        for h in _acreditables(dia):
            f = CARPETA / f"{h['id']}.json"
            if f.exists():
                continue
            f.write_text(json.dumps(h, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            nuevos += 1
            print(f"HECHO ACREDITADO · {h['iso3']} {h['codigo']} · {h['detalle'][:70]}")
        for iso, codigo, det in _pendientes_de_lectura(dia):
            print(f"  (espera lectura: {iso} {codigo} · {det[:60]}) "
                  f"— la familia `oficial` avisa pero no se publica sola")
    print(f"hechos.py: {nuevos} hecho(s) acreditado(s) nuevo(s)")


if __name__ == "__main__":
    main()
