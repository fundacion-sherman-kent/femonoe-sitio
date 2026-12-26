# -*- coding: utf-8 -*-
"""Control de vencimientos: ninguna alerta vence sin que alguien la juzgue.

**POR QUÉ EXISTE.** El 20/12/2026 la dirección pidió las alertas vigentes para
difusión y aparecieron dos que ya habían vencido sin evaluar: Colombia el 18 y
Venezuela el 19. La portada seguía anunciando «4 alertas vigentes» cuando había
dos. Nadie avisó: el plazo se cumplió y no pasó nada. Lo encontró una persona
preguntando por otra cosa, dos días tarde.

**POR QUÉ ES LO MÁS GRAVE QUE PUEDE FALLAR ACÁ.** Una plataforma de alerta
temprana no vale por lo que anuncia sino por su marcador, y el marcador sólo
existe si los plazos se cierran. Una alerta que vence y nadie juzga no es una
tarea pendiente: es un juicio que la casa evitó. Y mientras tanto la página dice
que sigue abierta, que es afirmar algo falso.

**QUÉ NO AUTOMATIZA.** El veredicto. `ocurrió`, `no ocurrió` y `sin evidencia`
los decide una persona contra el criterio de resolución, y así queda: se
automatiza el proceso, nunca el juicio. Esto avisa, arma el expediente y lo deja
a mano; firmar es de la dirección.

**EL ROJO QUIERE DECIR ALGO.** Un control que frena la corrida por algo ya
sabido deja la plataforma sin salir todos los días y a los quince nadie lo mira.
Así que hay dos tiempos, y están declarados:

  *gracia*   hasta TOLERANCIA días después de vencer. Avisa fuerte y no frena:
             el criterio suele apoyarse en un boletín oficial que se publica
             con un día de atraso, y juzgar antes sería juzgar sin la fuente.
  *rojo*     pasada la gracia. Ahí ya no es un trámite demorado, es un juicio
             abandonado, y corresponde parar.
"""
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"
TOLERANCIA = 3
# Desde este día el cierre sin prosa ni vías verificadas va en ROJO. Antes de él
# se informa y no frena: al nacer el control había tres cierres del 17/11/2026
# con leyenda en prosa pero sin vías, y un control que frena la corrida por algo
# ya sabido deja la plataforma sin salir todos los días, y a los quince nadie lo
# mira. Es la regla de la casa: lo ya declarado se publica a la vista, el rojo
# se guarda para la novedad.
DESDE_QUE_EXIGE_PROSA = "2026-12-21"


def vencidas_sin_juzgar(hoy=None):
    """Las publicadas cuyo plazo ya pasó y que no tienen resultado."""
    hoy = hoy or date.today()
    fuera = []
    for f in sorted(ALERTAS.glob("*.json")):
        if f.name.endswith("-dictamen.json"):
            continue
        a = json.loads(f.read_text(encoding="utf-8"))
        if a.get("estado") != "publicada" or a.get("resultado"):
            continue
        vence = (a.get("juicio") or {}).get("vence")
        if not vence or str(vence).startswith("COMPLETAR"):
            # Una alerta publicada sin fecha de vencimiento no puede cerrarse
            # nunca, así que es el mismo defecto por otra puerta y se informa.
            fuera.append((a, None))
            continue
        atraso = (hoy - date.fromisoformat(vence)).days
        if atraso > 0:
            fuera.append((a, atraso))
    return fuera


def cerradas_sin_prosa():
    """Las cerradas cuya leyenda es el valor crudo que escribe el motor.

    `alerta.py vencer` guarda como leyenda el texto de RESULTADOS —"no ocurrió",
    a secas—, pero la casa cierra en prosa: por qué se resolvió así, si la banda
    acertó, y el detalle de cada vía verificada con enlace y fecha de lectura.
    El 21/12/2026 las dos primeras alertas que se cerraron con el control ya
    puesto salieron con el veredicto pelado, y lo encontró una persona
    comparándolas a mano con una cerrada anterior. Lo que se encuentra a mano se
    encuentra una vez.
    """
    crudas = {"ocurrió", "no ocurrió", "vencida sin evidencia suficiente"}
    flojas = []
    for f in sorted(ALERTAS.glob("*.json")):
        if f.name.endswith("-dictamen.json"):
            continue
        a = json.loads(f.read_text(encoding="utf-8"))
        r = a.get("resultado") or {}
        if not r or a.get("estado") != "vencida":
            continue
        falta = []
        if (r.get("leyenda") or "").strip() in crudas:
            falta.append("leyenda sin prosa")
        if not r.get("verificacion"):
            falta.append("sin vías de verificación")
        if falta:
            flojas.append((a, falta))
    return flojas


def main():
    fuera = vencidas_sin_juzgar()
    flojas = cerradas_sin_prosa()
    if not fuera and not flojas:
        print("Control de vencimientos: ninguna alerta venció sin juzgar, "
              "y toda cerrada explica por qué.")
        return 0
    if not fuera:
        print(f"Control de vencimientos: ninguna venció sin juzgar, pero "
              f"{len(flojas)} cerrada{'s' if len(flojas) != 1 else ''} "
              f"sin explicar por qué.\n")
        return _informar_flojas(flojas)
    graves = [x for x in fuera if x[1] is None or x[1] > TOLERANCIA]
    print(f"Control de vencimientos: {len(fuera)} "
          f"{'alerta venció' if len(fuera) == 1 else 'alertas vencieron'} sin juzgar.\n")
    for a, atraso in fuera:
        j = a.get("juicio") or {}
        cuando = ("SIN FECHA DE VENCIMIENTO, no puede cerrarse nunca"
                  if atraso is None else
                  f"venció hace {atraso} día{'s' if atraso != 1 else ''} "
                  f"({j.get('vence')})")
        print(f"  {a['id']} · {a['pais']} · {a['eje']}")
        print(f"      {cuando}")
        print(f"      anunció: {str(j.get('hecho_anunciado'))[:120]}…")
        print(f"      banda: {j.get('probabilidad')} · confianza {j.get('confianza')}")
        print(f"      para cerrarla:  python alerta.py vencer {a['id']} "
              f"<ocurrio|no_ocurrio|sin_evidencia>")
        print("")
    if graves:
        print(f"  EN ROJO: {', '.join(x[0]['id'] for x in graves)}.")
        print(f"  Pasados {TOLERANCIA} días no es un trámite demorado: es un juicio")
        print("  abandonado, y la página sigue diciendo que esas alertas están abiertas.")
        return 1
    if flojas:
        _informar_flojas(flojas)
    print(f"  Dentro de la gracia de {TOLERANCIA} días: no frena la corrida.")
    print("  El criterio suele apoyarse en un boletín oficial que sale con atraso,")
    print("  y juzgar antes de que la fuente publique es juzgar sin la fuente.")
    return 0


def _informar_flojas(flojas):
    """Una alerta cerrada que no dice por qué no es un cierre: es un número."""
    nuevas = [(a, f) for a, f in flojas
              if (a["resultado"].get("cerrada") or "") >= DESDE_QUE_EXIGE_PROSA]
    for a, falta in flojas:
        r = a["resultado"]
        print(f"  {a['id']} · {a['pais']} · cerrada el {r.get('cerrada')} "
              f"como “{r.get('leyenda')}”")
        print(f"      le falta: {', y '.join(falta)}")
        print("")
    print("  El marcador cuenta el resultado, pero el lector lee la leyenda: una")
    print("  alerta cerrada que no dice por qué se resolvió así, ni contra qué se")
    print("  verificó, publica un veredicto sin rastro. Se escribe en el campo")
    print("  `resultado.leyenda` y en `resultado.verificacion` del expediente.")
    if not nuevas:
        print(f"\n  Todas son anteriores al {DESDE_QUE_EXIGE_PROSA}: ya estaban "
              "así cuando nació este\n  control, así que se informan y no frenan "
              "la corrida. Se completan cuando\n  la dirección lo disponga, "
              "porque reescribir un cierre ya publicado es\n  corregir algo "
              "entregado.")
        return 0
    print(f"\n  EN ROJO: {', '.join(a['id'] for a, _ in nuevas)}. Se cerró con este "
          "control ya\n  puesto, así que no hay excusa de herencia.")
    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
