# -*- coding: utf-8 -*-
"""Mide que pasaria si `ioda_alertas` abriera alertas. No lo cambia.

**Por que se mide esta y no otra.** De las dos familias que tienen dato en los
Estados chicos, la de redes mide volumen de prensa y la de IODA mide hechos de
infraestructura: cuantas alertas de corte de internet vio IODA en ese Estado ese
dia. Si alguna de las dos puede abrir una alerta sin convertir la plataforma en
un contador de noticias, es esta.

**La sospecha que hay que medir, y viene de la propia casa.** El detector ya
tiene una puerta de IODA, la de hechos duros, y su comentario dice por que es
estrecha: "una sola alerta critica es ruido -el 6 % de los dias-pais tiene
alguna-". Corregida el 5/10/2026, con el umbral viejo el hecho duro se declaraba
75 veces al ano, 1,43 por semana, porque tres parpadeos de pocas horas bastaban;
en Haiti una medicion repetia uno de esos parpadeos 31 veces al ano. Exigiendo
que al menos una critica no se recupere en seis horas quedo en 12 al ano, y no
se perdio ningun episodio real: los 74 que dejo de contar eran parpadeos.

Asi que la pregunta no es cuantas senales aparecen, sino **cuantas de esas serian
parpadeos de los que esta casa ya decidio no contar**. Por eso cada senal se
coteja contra `ioda_sostenidas`: si ese dia ninguna critica duro mas de seis
horas, la senal es del tipo que ya se descarto una vez.
"""
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import detector

_CACHE = {}
_LEER = detector.leer_serie


def _leer_cacheado(senal):
    if senal not in _CACHE:
        _CACHE[senal] = _LEER(senal)
    return _CACHE[senal]


detector.leer_serie = _leer_cacheado

RAIZ = Path(__file__).resolve().parent
CONF = json.loads((RAIZ / "umbrales.json").read_text(encoding="utf-8"))
ISO = [p["iso3"] for p in json.loads((RAIZ / "padron.json").read_text(encoding="utf-8"))["estados"]]
MUDOS = ("ATG", "BHS", "GUY", "KNA", "LCA", "NIC", "URY")


def main():
    reglas = CONF["diarias"]["ioda_alertas"]
    serie = detector.leer_serie("ioda_alertas")
    dias = sorted({f for s in serie.values() for f in s})
    if not dias:
        sys.exit("No hay serie de IODA que medir.")
    d0, d1 = date.fromisoformat(dias[0]), date.fromisoformat(dias[-1])
    tramo = max((d1 - d0).days, 1)
    sostenidas = detector.leer_serie("ioda_sostenidas")
    criticas = detector.leer_serie("ioda_criticas")

    por_estado = defaultdict(int)
    parpadeos = defaultdict(int)
    total = 0
    d = d0
    while d <= d1:
        f = d.isoformat()
        # La regla de verdad, con la unica diferencia de que esta serie abre.
        for x in detector._desvio_diario("ioda_alertas", reglas, d, set()):
            i = x["iso3"]
            por_estado[i] += 1
            total += 1
            if sostenidas.get(i, {}).get(f, 0) < 1:
                parpadeos[i] += 1
        d += timedelta(days=1)

    print(f"Medido del {d0} al {d1} · {tramo} días de historia\n")
    print(f"SEÑALES QUE ABRIRÍA: {total} · {total / tramo * 7:.1f} por semana "
          f"· el tope de la casa es {CONF['tope_semanal']} alertas nuevas por semana")
    pp = sum(parpadeos.values())
    print(f"DE ESAS, PARPADEOS: {pp} · {pp / total * 100:.0f} % · ningún corte crítico "
          f"de ese día duró más de seis horas" if total else "")
    print(f"Señales con un corte sostenido detrás: {total - pp}"
          f" · {(total - pp) / tramo * 7:.2f} por semana" if total else "")
    print()
    gana = sorted(i for i in MUDOS if por_estado.get(i))
    print(f"De los siete Estados que no pueden abrir una alerta, hablarían {len(gana)}: "
          f"{', '.join(gana) or 'ninguno'}")
    for i in gana:
        print(f"    {i}  {por_estado[i]} señales, de las cuales {parpadeos[i]} parpadeos")
    print()
    print("Los diez Estados con más señales:")
    for i, n in sorted(por_estado.items(), key=lambda x: -x[1])[:10]:
        tope = max((criticas.get(i) or {}).values() or [0])
        print(f"    {i}  {n:4} señales · {parpadeos[i]:4} parpadeos "
              f"· máximo de críticas en un día: {tope:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
