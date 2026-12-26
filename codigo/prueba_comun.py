# -*- coding: utf-8 -*-
"""Mide el conjunto comun de actos de excepcion contra lo ya descartado.

**Que compara.** Cada uno de los titulares de `datos/vigia_descartados.jsonl` fue
descartado por el vocabulario con la materia del organismo que lo publico. El
archivo no guarda cual era ese organismo, asi que acá se prueba con **las
materias que ese Estado realmente tiene vigiladas** en `autoridades.json`: si el
conjunto comun lo agarra bajo alguna de ellas, es un titular que el reparto viejo
perdio y el nuevo encuentra. Es la comparacion honesta que el archivo permite, y
su limite queda dicho: no se sabe cual organismo lo publico.

**Lo que no se mide, y hay que leerlo a mano.** Si lo que agarra de mas era un
hecho o no. Por eso imprime cada titular entero: el juicio es de una persona.
"""
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "colectores"))
import vocabulario as _voc  # noqa: E402

RAIZ = Path(__file__).resolve().parent
MUDOS = ("ATG", "BHS", "GUY", "KNA", "LCA", "NIC")


def _materias_por_estado():
    d = json.loads((RAIZ / "autoridades.json").read_text(encoding="utf-8"))
    salida = defaultdict(set)
    for a in d.get("autoridades", []):
        if a.get("iso3") and a.get("sitio"):
            salida[a["iso3"]].add((a.get("materia", "electoral"), a.get("idioma", "es")))
    return salida


def main():
    f = RAIZ / "datos" / "vigia_descartados.jsonl"
    if not f.exists():
        sys.exit("No hay descartes que medir.")
    filas = [json.loads(l) for l in io.open(f, encoding="utf-8") if l.strip()]
    materias = _materias_por_estado()

    nuevos, viejos_tambien = [], []
    for r in filas:
        for materia, idioma in materias.get(r["iso3"], {("electoral", "es")}):
            antes = _voc.menciona(r["titular"], materia, idioma)
            ahora = _voc.menciona(r["titular"], materia, idioma, comun=True)
            if ahora and not antes:
                nuevos.append((r["iso3"], materia, ahora, r["titular"]))
                break
            if ahora and antes:
                viejos_tambien.append((r["iso3"], materia, antes, r["titular"]))
                break

    print(f"Medido contra {len(filas)} titulares que el vocabulario ya descarto.\n")
    print(f"LO QUE EL REPARTO VIEJO PERDIA Y EL CONJUNTO COMUN ENCUENTRA: {len(nuevos)}\n")
    for iso, materia, palabra, t in nuevos:
        print(f"  {iso}  [{materia}]  «{palabra}»")
        print(f"      {t[:150]}")
    print()
    gana = sorted({i for i, *_ in nuevos})
    print(f"Estados alcanzados: {len(gana)} · {', '.join(gana) or 'ninguno'}")
    print(f"De los seis que no pueden abrir una alerta: "
          f"{', '.join(i for i in MUDOS if i in gana) or 'ninguno'}")
    print()
    print("CAMBIO DE EJE. Con el conjunto comun el eje lo decide el ACTO y no el "
          "organismo, asi que estos pasan al eje de seguridad:")
    for iso, materia, palabra, t in nuevos:
        if _voc.es_excepcion(palabra) and _voc.eje_de(materia) != "seguridad":
            print(f"  {iso}  de «{_voc.eje_de(materia)}» a «seguridad» por «{palabra}»")
    print()
    print(f"Ya coincidian de antes, sin cambio: {len(viejos_tambien)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
