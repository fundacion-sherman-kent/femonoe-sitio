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
import sys

# **ESTE PROGRAMA IMPRIME EN CASTELLANO Y LA CONSOLA DE WINDOWS NO.** Sin esto
# muere con UnicodeEncodeError en la primera raya separadora: la consola abre
# en cp1252, que no tiene ni la raya ni las tildes. Reventaba al segundo
# encargo, con el primero ya impreso, de modo que parecia que habia funcionado.
# Medido el 29/12/2026. Se arregla aca y no pidiendole a quien lo corre que se
# acuerde de una variable de entorno.
for _canal in (sys.stdout, sys.stderr):
    try:
        _canal.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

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

    # **EL ENCARGO MANDABA A LEER CUATRO ARCHIVOS QUE NO EXISTEN.** Medido el
    # 1/1/2027, antes de lanzar el dictamen de Cuba: de los seis lugares que
    # esta lista nombraba, `doctrina/lexico.md`, `fuentes/juicios.md` y
    # `fuentes/serie-informes.md` no estan en este deposito -son rutas de la
    # casa grande, que vive en otro- y el expediente de la alerta faltaba
    # tambien, que es lo que `control_expediente.py` ya habia encontrado.
    #
    # NO ES UN DETALLE DE PROLIJIDAD. A un analista que busca un archivo y no
    # lo encuentra le quedan dos caminos y los dos son malos: no mirar, o
    # reconstruir de memoria lo que el nombre promete. Lo segundo es fabricar,
    # y fabricar esta prohibido. Un encargo que manda a un lugar vacio empuja
    # justo a eso.
    #
    # ASI QUE LA LISTA SE COMPRUEBA CONTRA EL DISCO y lo que falta se dice con
    # todas las letras, en vez de nombrarse como si estuviera. Un vacio
    # declarado es trabajo; un vacio callado es una invitacion a inventarlo.
    lugares = [
        (f"alertas/{ident}-expediente.md", f"El expediente ya armado: `alertas/{ident}-expediente.md`"),
        ("datos/series", "La serie: `datos/series/<nombre>.csv`, columnas fecha, iso3, valor"),
        ("calendario.json", "El calendario: `calendario.json` y `calendario_base.json`"),
        ("LECCIONES.md", "Lo que la casa ya aprendio y pago: `LECCIONES.md`"),
        ("curaduria/aprendizaje.md", "Lo que la direccion viene corrigiendo: `curaduria/aprendizaje.md`"),
        ("alerta.py", "El lexico de probabilidad: `BANDAS` en `alerta.py`, y los puntos "
                      "medios de cada banda en `PUNTO_MEDIO`, dentro de `tablero.py`"),
    ]
    hay = [t for ruta, t in lugares if (RAIZ / ruta).exists()]
    faltan = [ruta for ruta, _ in lugares if not (RAIZ / ruta).exists()]

    # **HASTA DONDE LLEGA EL CORPUS DE PRENSA, DICHO EN EL ENCARGO.** El 29/12/2026
    # el archivo de mensajes se mudo al deposito privado y `datos/mensajes/` salio
    # del deposito publico. La copia local dejo de recibir jornadas nuevas y NADA
    # se lo avisa a quien la lee: el 1/1/2027 terminaba en el 29/12 mientras las
    # series corrian hasta el 2/1. Dos analistas leyeron ese corpus ese dia; uno lo
    # detecto y lo declaro como vacio, el otro no podia saberlo, y la afirmacion
    # central de uno de los dos juicios -que no aparece episodio nuevo en el pais-
    # descansaba sobre tres dias de agujero en el borde mismo de la ventana.
    #
    # UN CORPUS QUE TERMINA ANTES DE HOY Y NO LO DICE CONVIERTE SU PROPIO FINAL EN
    # SILENCIO DEL PAIS. Es la forma mas barata de hacer que un analista honesto
    # escriba algo falso: no le falta el dato, le falta saber que le falta.
    jornadas = sorted(p.stem for p in (RAIZ / "datos" / "mensajes").glob("*.jsonl")) \
        if (RAIZ / "datos" / "mensajes").is_dir() else []
    if jornadas:
        L += [f"**El corpus de prensa y mensajes local llega hasta el {jornadas[-1]} "
              f"inclusive** (`datos/mensajes/`, {len(jornadas)} jornadas). Lo que venga "
              f"después de esa fecha NO ESTÁ EN TU COPIA: el archivo vive en el depósito "
              f"privado desde el 29/12/2026 y la copia local no se actualiza sola. **No "
              f"leas el final del corpus como silencio del país.** Si tu ventana pasa de "
              f"esa fecha, decilo como vacío y buscá en vivo lo que te falte.", ""]
    else:
        L += ["**No hay corpus de prensa local**: `datos/mensajes/` está vacío o no "
              "existe. No lo leas como silencio del país; verificá en vivo.", ""]
    L += ["## Tu mirada", "", mirada, "", "## Dónde mirar", ""]
    L += [f"- {t}" for t in hay]
    L += [""]
    if faltan:
        L += ["**Y lo que NO vas a encontrar, porque no está:** "
              + ", ".join(f"`{x}`" for x in faltan)
              + ". No lo busques y no lo reconstruyas de memoria: si te falta para "
                "sostener algo, decí que te falta y seguí. Un vacío declarado es "
                "trabajo; uno rellenado de memoria es una invención.", ""]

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
