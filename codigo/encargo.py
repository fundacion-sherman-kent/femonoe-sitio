# -*- coding: utf-8 -*-
"""El pedido que recibe cada puesto del panel, armado solo.

**POR QUE EXISTE.** Hasta el 1/12/2026 la Oficina escribia a mano el encargo de
cada analista, y con el las advertencias que la casa fue pagando con alertas
muertas. Ese dia se olvido una en el encargo a un analista de Colombia: el
analista anuncio un hecho sobre la propia serie de la casa —el molde que la
direccion rechaza desde el 17/11— y su trabajo entero quedo fuera por forma.
**El defecto era del pedido, no del analista.**

Lo que se automatiza aca es el PROCESO, nunca el juicio: la maquina arma el
sobre —la señal medida, donde mirar, y las trampas que corresponden a ese
puesto y a esa alerta—, y el que juzga sigue siendo quien juzga. Una leccion
nueva se agrega una vez a `trampas.json` y desde entonces llega sola a todos
los encargos siguientes, que es exactamente lo que fallo.

    python encargo.py <id-de-alerta> <indicadores|contexto|decimo>
    python encargo.py <id-de-alerta>            # los tres, uno abajo del otro
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"
TRAMPAS = RAIZ / "trampas.json"

PUESTOS = {
    "indicadores": ("ANALISTA DE INDICADORES",
                    "Leé la señal DESDE EL DATO: la serie, su línea de base, la tasa base "
                    "histórica, y qué sostiene el número y qué NO sostiene."),
    "contexto": ("ANALISTA DE CONTEXTO",
                 "Leé la señal DESDE LOS ACTORES Y LAS INSTITUCIONES, no desde el número: "
                 "quién está actuando, qué vence, qué pasó las veces anteriores."),
    "decimo": ("DÉCIMO HOMBRE",
               "Sostené que el hecho anunciado NO va a ocurrir, con tu propia evidencia. "
               "No critiques el razonamiento punto por punto: construí el caso contrario."),
}

ENTREGA = {
    "indicadores": "alertas/{id}-indicadores.json",
    "contexto": "alertas/{id}-contexto.json",
    "decimo": "alertas/{id}-dictamen.json",
}


def _cumple(cuando, a):
    """¿Esta trampa aplica a ESTA alerta? Sin `cuando`, siempre."""
    if not cuando:
        return True
    s = a.get("senal") or {}
    return {"fuente_unica": bool(s.get("fuente_unica")),
            "hecho_duro": bool(s.get("hecho_duro")),
            "zona": bool(a.get("zona"))}.get(cuando, True)


def armar(ident, puesto):
    a = json.loads((ALERTAS / f"{ident}.json").read_text(encoding="utf-8"))
    d = json.loads(TRAMPAS.read_text(encoding="utf-8"))
    titulo, mirada = PUESTOS[puesto]
    s = a.get("senal") or {}

    L = [f"# Encargo · {titulo} · alerta {ident}", "",
         f"**{a.get('pais')} · eje {a.get('eje')}** · nace {a.get('nace')}", "",
         f"Directorio: `{RAIZ}`", "",
         "## Lo que disparó la señal", ""]
    for x in (s.get("detalle") or []):
        det = x.get("detalle") or (f"valor {x.get('valor')} contra mediana {x.get('mediana')}")
        L.append(f"- `{x.get('senal')}` ({x.get('familia')}, {x.get('codigo')}): {det}")
    L += ["", f"Familias: {', '.join(s.get('familias') or []) or '—'}. "
              f"Fuente única: {'sí' if s.get('fuente_unica') else 'no'}. "
              f"Hecho duro: {'sí' if s.get('hecho_duro') else 'no'}.", ""]

    if puesto == "decimo":
        j = a.get("juicio") or {}
        L += ["## El juicio que tenés que atacar", "",
              f"> {j.get('hecho_anunciado')}", "",
              f"**{j.get('probabilidad')}**, confianza {j.get('confianza')}, "
              f"plazo {j.get('plazo_dias')} días.", ""]
        el = a.get("eleccion_de_la_oficina") or {}
        if el:
            L += [f"La Oficina adoptó {el.get('se_adopta')}. Motivo: "
                  f"{el.get('motivo_breve')}", ""]

    L += ["## Tu mirada", "", mirada, "",
          "## Dónde mirar", "",
          f"- El expediente ya armado: `alertas/{ident}-expediente.md`",
          "- La serie: `datos/series/<nombre>.csv`, columnas fecha, iso3, valor",
          "- El calendario: `calendario.json` y `calendario_base.json`",
          "- Antecedentes: `fuentes/juicios.md`, `fuentes/serie-informes.md`",
          "- El léxico de probabilidad: `doctrina/lexico.md`", ""]

    aplican = [t for t in d["trampas"] if puesto in t["para"] and _cumple(t.get("cuando"), a)]
    L += [f"## Lo que esta casa ya pagó ({len(aplican)} advertencias)", "",
          "No son consejos: cada una costó una alerta muerta o un trabajo perdido, "
          "y al lado va el expediente que la pagó.", ""]
    for t in aplican:
        L += [f"**{t['texto']}**", f"— *{t['caso']}*", ""]

    L += ["## Lo que tenés que entregar", ""]
    if puesto == "decimo":
        L += ["Veredicto explícito, el caso contrario con evidencia propia, los defectos "
              "del criterio, y qué se pierde si no se publica.", "",
              f"Escribilo en `{ENTREGA[puesto].format(id=ident)}` con las claves "
              "`veredicto`, `tesis_contraria`, `evidencia`, `defectos_del_criterio`, "
              "`que_se_pierde_si_no_sale`, `vacios_declarados`.", ""]
    else:
        L += ["1. **Hecho anunciado** — concreto, fechado y comprobable.",
              "2. **Probabilidad** en léxico de Kent.",
              "3. **Confianza** (alta/media/baja) y por qué.",
              "4. **Plazo en días** y fecha de vencimiento.",
              "5. **Criterio de resolución**: quién lo resuelve, en qué dirección exacta, "
              "y qué cuenta como ocurrido y qué como no ocurrido.", "",
              f"Escribilo en `{ENTREGA[puesto].format(id=ident)}` con las claves "
              "`hecho_anunciado`, `probabilidad`, `confianza`, `plazo_dias`, `vence`, "
              "`criterio_de_resolucion`, `fundamento`, `vacios_declarados`.", "",
              f"**No toques `alertas/{ident}.json`** ni el archivo del otro analista: "
              "la consolidación la hace la Oficina, y el panel es ciego.", ""]
    return "\n".join(L)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ident = sys.argv[1]
    puestos = [sys.argv[2]] if len(sys.argv) > 2 else list(PUESTOS)
    for p in puestos:
        if p not in PUESTOS:
            sys.exit(f"Puesto desconocido: {p}. Son: {', '.join(PUESTOS)}")
        print(armar(ident, p))
        print("\n" + "─" * 70 + "\n")


if __name__ == "__main__":
    main()
