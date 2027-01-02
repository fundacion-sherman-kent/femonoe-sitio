# -*- coding: utf-8 -*-
"""Arma solo el expediente de evaluación cuando una alerta vence. No juzga.

**EL GEMELO DE `expediente.py`.** Aquél reúne, sin gastar un token, todo lo que
el panel necesita para ABRIR una alerta. Éste hace lo mismo para CERRARLA, que
es la mitad que faltaba: el 20/12/2026 dos alertas habían vencido sin evaluar
—Colombia y Venezuela— y armar sus dos expedientes llevó una tarde de trabajo
manual que el robot podía haber dejado servida.

**QUÉ NO HACE, Y NO ES UN FALTANTE.** No decide. `ocurrió`, `no ocurrió` y `sin
evidencia` los firma la dirección contra el criterio. Tampoco escribe hallazgos:
deja los apartados de evidencia vacíos y rotulados. Se automatiza el proceso,
nunca el juicio.

**QUÉ SÍ HACE, Y ES EXACTAMENTE LO QUE SE HIZO A MANO LAS DOS VECES.**

  1. **Copia el criterio textual.** Queda fijado al nacer la alerta y no se
     corrige al vencer, así que se transcribe entero y a la vista.
  2. **Prueba en vivo cada canal que el criterio nombra.** Las dos veces, el
     apartado más laborioso fue la tabla de lo que no se pudo leer: la Asamblea
     Nacional con el certificado vencido, la Gaceta Oficial sin DNS,
     secretariasenado sin responder. Eso es trabajo de robot, no de analista, y
     además caduca: probarlo el día que se juzga vale más que haberlo probado
     tres semanas antes.
  3. **Avisa si el criterio lleva cláusula de silencio.** Es lo que más cambia
     el cierre y lo más fácil de pasar por alto. En Venezuela, la ausencia de
     publicación oficial NO resuelve: sin corroboración activa la alerta cierra
     como no evaluable y queda fuera del puntaje. Quien no lo lee, la cierra mal.
  4. **Extrae la lista de lo que NO cuenta.** Es la trampa de la lección L-02, y
     las dos veces apareció material excluido que un buscador devuelve primero:
     la Ley de Endeudamiento aprobada en segunda discusión justo antes de la
     ventana, los dos titulares que dicen «radicado» y describen otro proyecto.
  5. **Trae la prensa del propio país**, de las fuentes del padrón, que la casa
     ya recolectó y no cuesta nada volver a leer.

**NO PISA NADA.** Si el expediente ya existe no lo toca: lo que escribió una
persona no lo reescribe el robot.
"""
import json
import sys
from datetime import date
from pathlib import Path

import control_criterio as cc          # _canales y _responde: una sola prueba
                                       # para los dos programas, corregida el
                                       # 21/12/2026 y medida contra canales
                                       # leídos en vivo el día anterior.
import expediente as exp               # _prensa, el mismo que usa la apertura
from control_vencimientos import vencidas_sin_juzgar

RAIZ = Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"

# Lo que delata una cláusula de silencio. No se adivina: se busca lo que esas
# cláusulas efectivamente dicen en los criterios de la casa.
SILENCIO = ("clausula de silencio", "cláusula de silencio",
            "no prueba la ausencia", "no resuelve la alerta por si sola",
            "no resuelve la alerta por sí sola", "no evaluable",
            "la ausencia de publicacion", "la ausencia de publicación")

def _lo_que_no_cuenta(criterio):
    """El pasaje de exclusiones, tal como está escrito."""
    plano = criterio.lower()
    for marca in ("no cuenta como ocurrido", "no cuentan como ocurrido",
                  "no cuentan como ocurrida"):
        i = plano.find(marca)
        if i >= 0:
            trozo = criterio[i:]
            corte = trozo.find("\n\n")
            return trozo[:corte if corte > 0 else 1800].strip()
    return ""


# El motivo lo nombra `control_criterio._responde`; acá se explica qué implica
# para quien va a juzgar. Un canal que no responde NO es un canal sin novedades:
# es un canal que no se leyó, y así entra en el expediente.
POR_QUE_MUERE = {
    "el dominio no resuelve": "el dominio no resuelve: puede ser una caída de DNS o "
                              "un error del propio criterio. Queda como canal no "
                              "consultado",
    "certificado vencido": "el certificado está vencido: el canal existe y no se "
                           "puede leer por vía automática. Queda como canal no "
                           "consultado",
    "tiempo agotado": "no contesta a tiempo. Queda como canal no consultado",
    "corta la conexión": "el servidor acepta y corta la conexión. Queda como canal "
                         "no consultado",
    "no conecta": "no se pudo conectar por ninguna vía. Queda como canal no "
                  "consultado",
}


def _lectura(dominio):
    """Qué contestó el canal, hoy. Lo que contestó, no lo que se espera."""
    codigo, nota = cc._responde(dominio)
    if codigo is None:
        return "no respondió", POR_QUE_MUERE.get(nota, POR_QUE_MUERE["no conecta"])
    sufijo = f" ({nota})" if nota else ""
    if codigo == 200:
        return f"{codigo}{sufijo}", "responde; falta leerlo"
    if codigo in (401, 403, 429):
        return f"{codigo}{sufijo}", ("responde pero rechaza la lectura automática: hay "
                             "que abrirlo en un navegador")
    if 300 <= codigo < 400:
        return f"{codigo}{sufijo}", "redirige; hay que seguir a dónde"
    return f"{codigo}{sufijo}", "contesta con error"


def armar(a, atraso, probar=True):
    j = a.get("juicio") or {}
    criterio = a.get("criterio_de_resolucion") or ""
    L = [f"# Evaluación preparada · {a['id']}", "",
         f"**{a['pais']} · {a['eje']} · venció el {j.get('vence')}"
         + (f", hace {atraso} día{'s' if atraso != 1 else ''}" if atraso else "")
         + f" · armado el {date.today().isoformat()}.**", "",
         "> **ESTO NO ES EL VEREDICTO.** Es el formulario que lo sostiene, armado",
         "> por el robot sin gastar un token. Lo firma la dirección contra el",
         f"> criterio, con `python alerta.py vencer {a['id']} <valor>`.",
         "> Se automatiza el proceso, nunca el juicio.", "",
         "## El hecho anunciado", "", str(j.get("hecho_anunciado", "")).strip(), "",
         f"Banda: **{j.get('probabilidad')}**. Confianza: **{j.get('confianza')}**. "
         f"Nació el {a.get('nace')}; se publicó el {a.get('publicada', '—')}.", ""]

    hay_silencio = [m for m in SILENCIO if m in criterio.lower()]
    if hay_silencio:
        L += ["## ⚠ Este criterio lleva cláusula de silencio", "",
              "**La ausencia de registro oficial NO resuelve esta alerta.** Hace falta",
              "corroboración activa de que el hecho no se produjo; sin ella, el cierre",
              "no es «no ocurrió» sino **no evaluable**, y queda fuera del puntaje.",
              "Leer la cláusula completa abajo antes de firmar: es lo que más cambia",
              "el cierre y lo más fácil de pasar por alto.", ""]

    L += ["## El criterio de resolución, textual", "",
          "Queda fijado al nacer la alerta y **no se corrige al vencer**.", "",
          criterio.strip() or "_El expediente no trae criterio escrito, y eso es "
          "por sí solo un defecto: una alerta sin criterio no puede cerrarse._", ""]

    canales = sorted(cc._canales(criterio))
    L += ["## Los canales que el criterio nombra, probados hoy", ""]
    if not canales:
        L += ["_El criterio no nombra ningún dominio. Hay que leerlo y anotar a mano "
              "contra qué se verifica._", ""]
    elif not probar:
        L += ["| Canal |", "|---|"] + [f"| `{d}` |" for d in canales] + [""]
    else:
        L += ["| Canal | Contestó | Qué significa |", "|---|---|---|"]
        for d in canales:
            codigo, que = _lectura(d)
            L.append(f"| `{d}` | {codigo} | {que} |")
        L += ["", "Probado el día en que se arma este expediente, no al abrirlo: un "
              "canal que respondía hace tres semanas puede estar caído hoy, y lo que "
              "importa es si se puede leer **ahora**. Un canal que no responde no es "
              "un canal que no tiene nada: es un canal que no se leyó, y así se "
              "escribe.", "",
              "**La tabla sólo alcanza a los canales escritos como dominio.** Un canal "
              "que el criterio nombra en prosa y sin dirección —una gaceta, un "
              "registro, un boletín— no aparece acá y hay que buscarlo y probarlo a "
              "mano. En el criterio de Venezuela, sin ir más lejos, la Gaceta Oficial "
              "es el órgano de publicación del hecho y está nombrada sin URL: es el "
              "canal más importante del expediente y esta tabla no lo ve.", ""]

    excluido = _lo_que_no_cuenta(criterio)
    if excluido:
        L += ["## Lo que NO cuenta, y conviene tener delante", "",
              "Por la lección L-02. Un buscador devuelve primero lo adyacente, y lo "
              "adyacente se parece al hecho.", "", excluido, ""]

    L += ["## Prensa del propio país, de las fuentes del padrón", ""]
    try:
        titulares = exp._prensa(a["iso3"], a["eje"], j.get("vence") or
                               date.today().isoformat())
    except Exception as e:                                   # noqa: BLE001
        titulares = []
        L += [f"_No se pudo armar este apartado ({type(e).__name__}). Un apartado "
              "vacío y declarado es información; uno lleno de ruido rotulado como "
              "prensa es desinformación al propio analista._", ""]
    if titulares:
        L += [f"- {t.get('fecha','')} · {t.get('fuente','')} · {t.get('titular','')}"
              for t in titulares[:40]] + [""]
    elif not L[-2].startswith("_No se pudo"):
        L += ["_Sin titulares de las fuentes del padrón en el período._", ""]

    L += ["---", "",
          "## (A) Evidencia de que el hecho ocurrió", "", "_A completar._", "",
          "## (B) Evidencia de que no ocurrió", "",
          ("_A completar. **Con cláusula de silencio, este apartado es el que "
           "decide**: sin corroboración activa acá, el cierre es no evaluable._"
           if hay_silencio else "_A completar._"), "",
          "## Lo que no se pudo leer", "",
          "_A completar con lo que la tabla de canales dejó en rojo, y con lo que "
          "se intente y falle al recolectar. Es lo que acota la confianza del "
          "cierre, y no se tapa._", "",
          "---", "",
          "Armado por el robot al vencer la alerta. El veredicto lo firma la "
          "dirección; esto es para que no tenga que buscar dónde mirar."]
    return "\n".join(L) + "\n"


def main():
    muestra = "--muestra" in sys.argv
    pendientes = vencidas_sin_juzgar()
    if not pendientes:
        print("Expediente de cierre: ninguna alerta venció sin juzgar.")
        return 0
    escritos, ya_estaban = [], []
    for a, atraso in pendientes:
        destino = ALERTAS / f"{a['id']}-evaluacion.md"
        if destino.exists() and not muestra:
            ya_estaban.append(a["id"])
            continue
        texto = armar(a, atraso)
        if muestra:
            print(texto)
            continue
        destino.write_text(texto, encoding="utf-8", newline="\n")
        escritos.append(destino.name)
    if muestra:
        return 0
    for n in escritos:
        print(f"Expediente de cierre armado: alertas/{n}")
    for i in ya_estaban:
        print(f"{i}: ya tenía expediente, no se toca. "
              "Lo que escribió una persona no lo reescribe el robot.")
    if escritos:
        print("\nFalta lo único que no se automatiza: el veredicto.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
