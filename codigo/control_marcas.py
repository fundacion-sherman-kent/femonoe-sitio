# -*- coding: utf-8 -*-
"""Control de salida: que no llegue Markdown crudo a la vista del lector.

**Por qué existe.** La Oficina escribe los fundamentos, los dictámenes y los
criterios de resolución con las marcas de Markdown, porque así se redacta en el
expediente. Cuando un campo nuevo se muestra en la página y nadie se acuerda de
convertirlas, los asteriscos salen crudos. Medido el 2/10/2026, antes de este
control: **diecinueve marcas a la vista del lector** repartidas en seis páginas,
incluido un «**más de 628.755 electores inscriptos**» en el cuerpo de la alerta
de Haití. Lo encontró la dirección leyendo una captura, que es el peor lugar
donde puede encontrarse un defecto de edición.

**Qué hace.** Mira lo que el lector ve: saca los programas, los estilos y los
comentarios, y después busca marcas de Markdown en lo que queda. Si encuentra
alguna, **frena la publicación**. No propone, no avisa: frena. Un control que
sólo avisa es un control que alguien va a ignorar un viernes a la tarde.

**Lo que no controla.** Si la conversión es correcta —si `**x**` quedó como
negrita y no como otra cosa—. Eso lo mira una persona. Esto sólo garantiza que
no queda marca cruda, que es un defecto que ninguna persona debería tener que
buscar a mano en quince páginas.

    python control_marcas.py            revisa tablero/ y frena si hay marcas
    python control_marcas.py <carpeta>  revisa otra carpeta
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# Lo que el lector no ve no se controla: un `**` dentro de un comentario o de un
# programa es legítimo y marcarlo sería gritar por nada.
CITA_LITERAL = re.compile(r'(?is)<q class="literal">.*?</q>')
SCRIPT = re.compile(r"(?is)<(script|style)[^>]*>.*?</\1>")
COMENTARIO = re.compile(r"(?s)<!--.*?-->")
ETIQUETA = re.compile(r"<[^>]+>")

MARCAS = [
    ("negrita", re.compile(r"\*\*")),
    ("cursiva o viñeta", re.compile(r"(?<![\w*])\*(?!\*)\s*\S")),
    ("título", re.compile(r"(?m)^\s*#{1,6}\s")),
    ("código", re.compile(r"`")),
    ("enlace", re.compile(r"\[[^\]]{1,80}\]\([^)]{1,120}\)")),
]


# **Marcadores de trabajo interno**, que se buscan de otra manera que las
# marcas de Markdown: **en todo el archivo y no sólo en el texto visible**.
#
# POR QUÉ LA DIFERENCIA, y es el hueco por el que se escapó. El tablero lleva
# los datos de las fichas de los 33 Estados **dentro de un `<script>`**, y el
# navegador los convierte en el texto que la persona lee al tocar un país.
# `visible()` borra los `<script>` —para no acusar al código de usar asteriscos—
# y por eso este control **no veía** ese texto. Medido el 13/10/2026: el sitio
# publicado mostraba «COMPLETAR» cinco veces, y una de ellas —el «vence
# COMPLETAR» de la ficha de Haití— vivía justamente ahí.
#
# `COMPLETAR` es la marca con que `alerta.py` muestra qué le falta a un
# expediente. Es una herramienta interna y no se publica nunca.
PENDIENTES = [
    ("marcador de pendiente", re.compile(r"COMPLETAR")),
]


# **UN ROTULO QUE AVISA QUE ALGO ES DE PRUEBA, PUBLICADO, MIENTE AL REVES.**
#
# El 29/12/2026 la portada nueva salio a la calle con un cartel rojo al lado
# del nombre que decia «Copia de prueba», y una linea al pie que decia que la
# pagina no estaba publicada. Las dos cosas eran ciertas la vispera y falsas
# ese dia. La corrida termino en verde en todos sus pasos: ningun control
# miraba esto, y lo encontro un par de ojos en la web.
#
# Va contra lo que el lector VE -el HTML visible y los datos-, no contra el
# archivo entero, para que un comentario del codigo que explique este mismo
# defecto no dispare el control.
#
# La lista es corta y literal a proposito. «No esta publicada» NO entra: es
# una frase que una alerta puede decir con razon de un documento oficial.
ROTULOS = [
    ("rótulo de prueba", re.compile(
        r"(?i)copia de prueba|sitio de prueba|versi[oó]n de prueba|"
        r"borrador de dise[nñ]o|copia para mirar")),
]


# **HAY UNA PAGINA CUYO TEXTO NO ESTA EN EL HTML, SINO EN UN JSON.**
#
# La portada nueva es una sola pagina que arma todo lo que se lee con
# JavaScript, a partir de un `<script id="datos" type="application/json">`.
# `visible()` borra los `<script>` -y tiene que hacerlo, para no acusar al
# codigo de usar asteriscos-, de modo que sobre esa pagina este control
# pasaba **sin mirar una sola palabra de las que el lector ve**: 1.270 KB de
# pagina y un puñado de caracteres revisados.
#
# Medido el 29/12/2026, antes de esto: 117 marcas crudas en los fundamentos,
# y el control diciendo "sin marcas". Un control que pasa porque no mira es
# peor que no tenerlo, porque ademas tranquiliza.
#
# Se lee SOLO el bloque de datos, nunca los programas: ahi no hay codigo, hay
# texto para una persona. Si el bloque existe pero no se puede leer, **eso es
# un hallazgo y frena**, porque la alternativa es volver a pasar sin mirar.
DATOS = re.compile(r'(?is)<script id="datos" type="application/json">(.*?)</script>')


def texto_de_los_datos(crudo):
    """Las cadenas del bloque de datos, que son lo que la pagina va a mostrar.

    Devuelve (texto, falla). `falla` distinto de None quiere decir que habia
    bloque y no se pudo abrir: el que llama tiene que frenar.
    """
    m = DATOS.search(crudo)
    if not m:
        return "", None
    try:
        datos = json.loads(m.group(1).replace("<\\/", "</"))
    except ValueError as e:
        return "", f"el bloque de datos no se pudo leer ({e})"
    piezas = []

    def juntar(o):
        if isinstance(o, dict):
            for v in o.values():
                juntar(v)
        elif isinstance(o, list):
            for v in o:
                juntar(v)
        elif isinstance(o, str):
            piezas.append(o)

    juntar(datos)
    return "\n".join(piezas), None


def visible(html):
    """Lo que de verdad lee una persona."""
    return ETIQUETA.sub(" ", COMENTARIO.sub(" ", SCRIPT.sub(" ", html)))


def revisar(carpeta):
    paginas = sorted(Path(carpeta).rglob("*.html"))
    if not paginas:
        print(f"No hay páginas en {carpeta}. No se controla nada y eso también se dice.")
        return 1
    total = 0
    for f in paginas:
        crudo = f.read_text(encoding="utf-8")
        # **Una cita no es un andamio.** Un analista puede declarar como vacío
        # que otro archivo estaba «en plantilla con el texto COMPLETAR»: ahí la
        # palabra es el hecho que se denuncia, no un marcador olvidado. Se marca
        # con `<q class="literal">` al escribirla y el control la descuenta —
        # sólo para los marcadores de pendiente, nunca para las marcas de
        # Markdown, que crudas se ven mal venga de donde venga.
        crudo = CITA_LITERAL.sub(" ", crudo)
        texto = visible(crudo)
        datos, falla = texto_de_los_datos(crudo)
        hallazgos = []
        if falla:
            hallazgos.append(("datos ilegibles", falla))
        for donde, pares in ((texto, MARCAS + ROTULOS), (datos, MARCAS + ROTULOS),
                             (crudo, PENDIENTES)):
            for nombre, patron in pares:
                for m in patron.finditer(donde):
                    ctx = re.sub(r"\s+", " ",
                                 donde[max(0, m.start() - 55):m.start() + 55]).strip()
                    hallazgos.append((nombre, ctx))
        if hallazgos:
            total += len(hallazgos)
            print(f"\n{f.as_posix()} · {len(hallazgos)} marca(s)")
            for nombre, ctx in hallazgos[:8]:
                print(f"   [{nombre}] …{ctx}…")
            if len(hallazgos) > 8:
                print(f"   … y {len(hallazgos) - 8} más")
    print(f"\n{'=' * 62}")
    if total:
        print(f"  FRENADO: {total} marca(s) a la vista en "
              f"{len(paginas)} páginas revisadas.")
        print("  Si es una marca de Markdown, el campo que la trae hay que pasarlo")
        print("  por `_negritas` en el generador que lo escribe. Si es un marcador")
        print("  de pendiente, hay que pasarlo por `_o_falta` y decir con palabras")
        print("  qué falta: el andamio no sale a la calle.")
        print("  Si es un rótulo de prueba, se saca: publicado, dice del sitio")
        print("  algo que dejó de ser cierto el día que se publicó.")
        return 1
    print(f"  {len(paginas)} páginas revisadas: sin marcas de Markdown crudas,\n  sin marcadores de pendiente y sin rótulos de prueba, tampoco dentro de los datos de las fichas.")
    return 0


if __name__ == "__main__":
    sys.exit(revisar(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "tablero"))
