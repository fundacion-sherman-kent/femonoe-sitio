# -*- coding: utf-8 -*-
"""Mide contra el historico dos cambios de regla, SIN aplicarlos.

**Por que existe.** Diez de los 33 Estados no pueden abrir una alerta propia.
La direccion pidio el 18/12/2026 preparar y medir dos cambios antes de decidir
nada. Los umbrales estan congelados durante la prueba y la pagina de Metodo lo
dice: una correccion se declara, con su fecha y su motivo. Esto no corrige
nada; mide que pasaria.

**Que mide, con la regla de verdad.** Llama a `detector._desvio_diario`, la
misma funcion que abre las alertas en produccion, no una copia. Medir una parte
de la regla y llamarla la regla ya costo caro en esta casa: el registro decia
cinco Estados mudos y eran seis.

    BASE    la regla vigente: el umbral se cruza hoy y ayer, en una serie que
            abre, de una familia madura.
    PISO    el piso absoluto de cada serie baja, SOLO para el Estado que nunca
            podria alcanzarlo: pasa a ser su propio maximo historico, y nunca
            menos de 1. Para un Estado grande no cambia nada.
    SOLO    lo mismo que UNDIA, pero aplicado UNICAMENTE a los Estados que con
            la regla vigente no pueden abrir ninguna alerta. Donde la regla ya
            funciona no se afloja nada, asi que no puede ensuciar lo que hoy
            anda ni comerse el tope con Estados que ya tienen voz.
    UNDIA   se cambia la persistencia temporal por corroboracion entre
            familias: alcanza con un dia de cruce si otra familia distinta
            cruza el mismo Estado dentro de la ventana de corroboracion de la
            casa (72 h). Es la doctrina de siempre -dos fuentes- aplicada al
            tiempo.

**Lo que NO mide: cuantas de esas senales serian falsas.** No hay con que: el
marcador tiene cinco alertas resueltas. Decir una tasa de falsos positivos
seria inventarla. Lo que si se mide es la CARGA: cuantas senales por semana
sumaria cada variante contra el tope de 5 alertas nuevas semanales que fijo la
direccion. Una variante que se come el tope desplaza alertas reales.
"""
import csv
import io
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import detector

# **La prueba cachea la lectura de series; produccion no se toca.** `detector`
# relee el CSV entero en cada llamada, lo que esta bien para una corrida diaria
# y es inusable para una medicion que recorre meses: la primera version tardo
# mas de diez minutos sin terminar. El cache vive solo en este proceso.
_CACHE = {}
_LEER = detector.leer_serie


def _leer_cacheado(senal):
    if senal not in _CACHE:
        _CACHE[senal] = _LEER(senal)
    return _CACHE[senal]


detector.leer_serie = _leer_cacheado

RAIZ = Path(__file__).resolve().parent
CONF = json.loads((RAIZ / "umbrales.json").read_text(encoding="utf-8"))
PADRON = json.loads((RAIZ / "padron.json").read_text(encoding="utf-8"))["estados"]
ISO = [p["iso3"] for p in PADRON]
ABREN = [n for n, u in CONF["diarias"].items() if u.get("abre", True)]
VENTANA = CONF["comun"]["horas_corroboracion"] // 24


def _serie(nombre):
    d = {}
    f = RAIZ / "datos" / "series" / f"{nombre}.csv"
    if not f.exists():
        return d
    for r in csv.DictReader(io.open(f, encoding="utf-8")):
        d.setdefault(r["iso3"], {})[r["fecha"]] = float(r["valor"])
    return d


def _dias():
    todos = set()
    for n in CONF["diarias"]:
        for v in _serie(n).values():
            todos |= set(v)
    return sorted(todos)


def _piso_por_estado(nombre, reglas):
    """El piso de un Estado que nunca lo alcanza pasa a ser su propio maximo."""
    s = _serie(nombre)
    salida = {}
    for i in ISO:
        vs = (s.get(i) or {}).values()
        tope = max(vs) if vs else 0
        salida[i] = reglas["piso"] if tope >= reglas["piso"] else max(1, int(tope))
    return salida


def _cruces_de_otras_familias(dias):
    """Por Estado y dia, que familias distintas cruzaron su propio umbral.

    Usa TODAS las series, abran o no: una serie que corrobora existe para eso."""
    por_dia = defaultdict(lambda: defaultdict(set))
    for n, reglas in CONF["diarias"].items():
        fam = reglas.get("familia", "")
        serie = _serie(n)
        for i, sv in serie.items():
            for f, v in sv.items():
                if v >= reglas["piso"]:
                    por_dia[f][i].add(fam)
    return por_dia


def medir(desde=None, hasta=None):
    dias = _dias()
    if not dias:
        sys.exit("No hay series que medir.")
    d0 = date.fromisoformat(desde) if desde else date.fromisoformat(dias[0])
    d1 = date.fromisoformat(hasta) if hasta else date.fromisoformat(dias[-1])
    tramo = max((d1 - d0).days, 1)
    presencia = _cruces_de_otras_familias(dias)
    # Los pisos por Estado se calculan UNA vez: dependen del historico entero,
    # no del dia. Calcularlos adentro del bucle multiplicaba el trabajo por los
    # dias medidos y hacia la prueba inusable.
    pisos_por_serie = {n: _piso_por_estado(n, CONF["diarias"][n]) for n in ABREN}
    bajos_por_serie = {n: [i for i, p in v.items() if p != CONF["diarias"][n]["piso"]]
                       for n, v in pisos_por_serie.items()}

    VARIANTES = ("BASE", "PISO", "UNDIA", "SOLO")
    cuenta = {v: defaultdict(int) for v in VARIANTES}
    carga = {v: defaultdict(int) for v in VARIANTES}
    # Quienes son los mudos se decide con la regla VIGENTE sobre todo el
    # historico, antes de medir nada: si se decidiera adentro del bucle, la
    # lista cambiaria dia a dia y la variante se estaria midiendo contra si
    # misma.
    mudos_hoy = set(ISO) - {x["iso3"] for n in ABREN
                            for dd in (date.fromisoformat(f) for f in dias)
                            for x in detector._desvio_diario(n, CONF["diarias"][n],
                                                             dd, set(), 2)}

    d = d0
    while d <= d1:
        iso_dia = d.isoformat()
        for n in ABREN:
            reglas = CONF["diarias"][n]
            base_del_dia = {x["iso3"] for x in
                            detector._desvio_diario(n, CONF["diarias"][n], d, set(), 2)}
            for variante in VARIANTES:
                r = dict(reglas)
                persistencia = 1 if variante in ("UNDIA", "SOLO") else 2
                if variante == "PISO":
                    pisos = pisos_por_serie[n]
                    # Los Estados que YA alcanzan el piso global no cambian:
                    # su resultado es el de BASE y se cuenta igual. Si solo se
                    # contaran los Estados con piso bajado, la variante
                    # apareceria produciendo MENOS senales que la regla
                    # vigente, que es imposible y seria un error de conteo.
                    bajos = set(bajos_por_serie[n])
                    for x in detector._desvio_diario(n, r, d, set(), 2):
                        if x["iso3"] not in bajos:
                            cuenta[variante][x["iso3"]] += 1
                            carga[variante][iso_dia] += 1
                    for i in bajos_por_serie[n]:
                        ri = dict(r, piso=pisos[i])
                        for x in detector._desvio_diario(n, ri, d, set(), persistencia):
                            if x["iso3"] == i:
                                cuenta[variante][i] += 1
                                carga[variante][iso_dia] += 1
                else:
                    for x in detector._desvio_diario(n, r, d, set(), persistencia):
                        i = x["iso3"]
                        if variante == "SOLO" and i not in mudos_hoy:
                            # Un Estado que ya puede hablar sigue con la regla
                            # de dos dias: cuenta solo si ESE Estado cruza con
                            # persistencia. Mirar si cruzo "alguno" seria mirar
                            # a los demas y acreditarselo a este.
                            if i not in base_del_dia:
                                continue
                        elif variante in ("UNDIA", "SOLO"):
                            # **Solo corrobora una familia MADURA.** La casa
                            # ya lo tiene escrito: una familia sin historia
                            # suficiente es evidencia, no corroboracion. La
                            # primera version de esta prueba contaba cualquier
                            # familia por encima de su piso, incluida `redes`
                            # en puesta en marcha, y por eso daba 13 senales
                            # por semana contra un tope de 5.
                            cerca = set()
                            for k in range(VENTANA):
                                f2 = (d - timedelta(days=k)).isoformat()
                                cerca |= presencia.get(f2, {}).get(i, set())
                            cerca = {f for f in cerca if detector._madura(f, d)}
                            if len(cerca) < 2:
                                continue
                        cuenta[variante][i] += 1
                        carga[variante][iso_dia] += 1
        d += timedelta(days=1)

    return {"desde": d0.isoformat(), "hasta": d1.isoformat(), "dias": tramo,
            "cuenta": {v: dict(c) for v, c in cuenta.items()},
            "carga": {v: dict(c) for v, c in carga.items()}}


def porque(mudos):
    """En que escalon se queda cada Estado mudo, escalon por escalon.

    Saber que una regla no alcanza no dice donde esta el tapon. Esto lo dice:
    cuantos dias de los 3596 pasa cada Estado el piso, cuantos pasan ademas la
    prueba de desvio, cuantos la pasan dos dias seguidos, y cuantos tienen dos
    familias maduras que corroboren. El primer escalon que da cero es el tapon,
    y cada tapon se destraba de una manera distinta: el piso con un umbral, el
    desvio con una serie menos ruidosa, la persistencia con la regla de un dia,
    y la corroboracion con una fuente nueva."""
    dias = _dias()
    presencia = _cruces_de_otras_familias(dias)
    fechas = [date.fromisoformat(f) for f in dias]
    print(f"{'':5}{'serie':22}{'piso':>7}{'desvío':>8}{'2 días':>8}{'2 fam':>7}  tapón")
    for i in mudos:
        for n in ABREN:
            reglas = CONF["diarias"][n]
            serie = detector.leer_serie(n).get(i, {})
            if not serie:
                print(f"{i:5}{n:22}{'sin dato':>7}{'':8}{'':8}{'':7}  no hay serie")
                continue
            sobre_piso = sum(1 for v in serie.values() if v >= reglas["piso"])
            desvio = pers = 0
            for d in fechas:
                r = detector._desvio_diario(n, reglas, d, set(), 1)
                if any(x["iso3"] == i for x in r):
                    desvio += 1
                    r2 = detector._desvio_diario(n, reglas, d, set(), 2)
                    if any(x["iso3"] == i for x in r2):
                        pers += 1
            dos_fam = sum(1 for d in fechas
                          if len({f for k in range(VENTANA)
                                  for f in presencia.get((d - timedelta(days=k)).isoformat(),
                                                         {}).get(i, set())
                                  if detector._madura(f, d)}) >= 2)
            tapon = ("el piso" if not sobre_piso else
                     "la prueba de desvío" if not desvio else
                     "los dos días seguidos" if not pers else
                     "la corroboración" if not dos_fam else "ninguno")
            print(f"{i:5}{n:22}{sobre_piso:>7}{desvio:>8}{pers:>8}{dos_fam:>7}  {tapon}")
        print()
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--porque":
        return porque(sys.argv[2].split(",") if len(sys.argv) > 2
                      else ["ATG", "BHS", "GUY", "KNA", "LCA", "NIC", "URY"])

    desde = sys.argv[1] if len(sys.argv) > 1 else None
    r = medir(desde)
    tramo = r["dias"]
    print(f"Medido del {r['desde']} al {r['hasta']} · {tramo} días de historia")
    print()
    mudos = sorted(i for i in ISO if not r["cuenta"]["BASE"].get(i))
    print(f"MUDOS con la regla vigente: {len(mudos)} · " + ", ".join(mudos))
    for v in ("PISO", "UNDIA", "SOLO"):
        hablan = sorted(i for i in mudos if r["cuenta"][v].get(i))
        print(f"  con {v:6}: dejan de estar mudos {len(hablan):2} · "
              + (", ".join(hablan) if hablan else "ninguno"))
    print()
    print("CARGA, señales por semana en toda la región:")
    for v in ("BASE", "PISO", "UNDIA", "SOLO"):
        total = sum(r["cuenta"][v].values())
        print(f"  {v:6} {total:5} señales · {total / tramo * 7:5.1f} por semana "
              f"· el tope de la casa es {CONF['tope_semanal']} alertas nuevas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
