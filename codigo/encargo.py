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
        (con `decimo`, el encargo se invierte solo si la banda esta en el piso)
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
    "decimo_piso": ("DÉCIMO HOMBRE · ENCARGO INVERTIDO",
                    "El panel ya dijo que el hecho es improbable, así que sostener que no "
                    "va a ocurrir sería coincidir. Tu caso contrario es el otro: sostené "
                    "que la banda está DEMASIADO BAJA, o que esta alerta NO DEBERÍA "
                    "EXISTIR porque en el piso no advierte nada. Elegí una de las dos y "
                    "construila con evidencia propia."),
}

# Las bandas en las que el encargo del décimo hombre se da vuelta solo.
#
# **POR QUE.** El 9/12/2026, sobre `2026-12-01-PAN-S`, los dos analistas ciegos
# coincidieron en «muy improbable» y el de indicadores escribió que la alerta
# «no advierte una escalada: desinfla la señal». Mandarle a esa alerta el
# encargo de siempre —«sostené que el hecho no va a ocurrir»— es pedirle al
# décimo hombre que le dé la razón al panel: el disenso se vuelve tramite.
#
# En el piso el caso contrario es el otro, y son dos y no uno: que la banda
# quedó corta, o que la alerta no tiene razon de ser. Las dos impugnan, y las
# dos pueden matar la alerta o subirla, que es lo que el disenso existe para
# hacer. La direccion lo autorizo ese mismo dia.
#
# Arriba no hace falta invertir nada: contra «casi con certeza», sostener que
# el hecho no va a ocurrir ya es la objecion mas fuerte que hay.
PISO = ("casi con certeza no", "muy improbable")

ENTREGA = {
    "indicadores": "alertas/{id}-indicadores.json",
    "contexto": "alertas/{id}-contexto.json",
    "decimo": "alertas/{id}-dictamen.json",
    "decimo_piso": "alertas/{id}-dictamen.json",
}


def _cumple(cuando, a):
    """¿Esta trampa aplica a ESTA alerta? Sin `cuando`, siempre."""
    if not cuando:
        return True
    s = a.get("senal") or {}
    return {"fuente_unica": bool(s.get("fuente_unica")),
            "hecho_duro": bool(s.get("hecho_duro")),
            "zona": bool(a.get("zona"))}.get(cuando, True)


def _banda_adoptada(a):
    """La banda del juicio ya adoptado, en minuscula y sin el rango al lado."""
    cruda = str((a.get("juicio") or {}).get("probabilidad") or "").lower()
    cruda = cruda.split("(")[0].strip().rstrip(".")
    return cruda


def armar(ident, puesto):
    a = json.loads((ALERTAS / f"{ident}.json").read_text(encoding="utf-8"))
    d = json.loads(TRAMPAS.read_text(encoding="utf-8"))
    # El encargo del décimo hombre se da vuelta solo cuando la banda está en el
    # piso. No hay que acordarse: si hubiera que acordarse, el día que nadie se
    # acuerde sale un disenso que le da la razón al panel.
    if puesto == "decimo" and _banda_adoptada(a) in PISO:
        puesto = "decimo_piso"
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

    if puesto.startswith("decimo"):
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

    clave = "decimo" if puesto.startswith("decimo") else puesto
    aplican = [t for t in d["trampas"] if clave in t["para"] and _cumple(t.get("cuando"), a)]
    L += [f"## Lo que esta casa ya pagó ({len(aplican)} advertencias)", "",
          "No son consejos: cada una costó una alerta muerta o un trabajo perdido, "
          "y al lado va el expediente que la pagó.", ""]
    for t in aplican:
        L += [f"**{t['texto']}**", f"— *{t['caso']}*", ""]

    L += ["## Lo que tenés que entregar", ""]
    if puesto == "decimo_piso":
        L += ["Veredicto explícito —¿la banda quedó corta, o la alerta no debería "
              "existir?—, el caso con evidencia propia, los defectos del criterio, y "
              "qué se pierde si no sale y qué se pierde si sale así.", "",
              "**No sostengas que el hecho no va a ocurrir: eso ya lo dice el panel.** "
              "Si después de buscar no encontrás con qué subir la banda ni con qué "
              "sostener que la alerta no advierte, decilo —el disenso que no encuentra "
              "nada es un dictamen válido y vale más que uno armado para cumplir.", "",
              f"Escribilo en `{ENTREGA[puesto].format(id=ident)}` con las claves "
              "`veredicto`, `tesis_contraria`, `evidencia`, `defectos_del_criterio`, "
              "`que_se_pierde_si_no_sale`, `vacios_declarados`.", ""]
    elif puesto == "decimo":
        L += ["Veredicto explícito, el caso contrario con evidencia propia, los defectos "
              "del criterio, y qué se pierde si no se publica.", "",
              f"Escribilo en `{ENTREGA[puesto].format(id=ident)}` con las claves "
              "`veredicto`, `tesis_contraria`, `evidencia`, `defectos_del_criterio`, "
              "`que_se_pierde_si_no_sale`, `vacios_declarados`.", ""]
    else:
        L += ["1. **Hecho anunciado** — concreto, fechado y comprobable.",
              "2. **Probabilidad** en léxico de Kent, y **el campo lleva el término pelado**: "
              "`muy improbable`, o `muy improbable (5-20 %)` con su rango y nada más. "
              "Una glosa después del paréntesis rompe el lector de bandas y la Oficina no "
              "convierte en juicio una cadena que no entiende — lo paga el panel de México "
              "del 13/10/2026. Lo que quieras aclarar va en `fundamento`.",
              "3. **Confianza** (alta/media/baja) y por qué.",
              "4. **Plazo en días** y fecha de vencimiento.",
              "5. **Criterio de resolución**: quién lo resuelve, en qué dirección exacta "
              "—la URL completa, no el organismo—, con dos fechas que acoten la ventana, "
              "y qué cuenta como ocurrido y qué como no ocurrido.",
              "6. **Prueba del criterio corrida hacia atrás**: aplicalo a los casos "
              "anteriores comparables y decí en cuántos se habría cumplido y en cuántos "
              "no. Si no falla nunca, el criterio no mide: estrechá el hecho o subí la "
              "banda. **Sin esta prueba el control mecánico frena la alerta**, y es el "
              "control, no un criterio de nadie: corre antes del panel y lo paga "
              "`2026-11-11-BLZ-S`.", "",
              f"Escribilo en `{ENTREGA[puesto].format(id=ident)}` con las claves "
              "`hecho_anunciado`, `probabilidad`, `confianza`, `plazo_dias`, `vence`, "
              "`criterio_de_resolucion`, `prueba_del_criterio`, `fundamento`, "
              "`vacios_declarados`.", "",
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
