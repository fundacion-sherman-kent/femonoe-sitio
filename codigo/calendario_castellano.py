# -*- coding: utf-8 -*-
"""El calendario, en castellano y con tildes, sin tocar el archivo publicado.

**QUE ARREGLA.** `calendario.json` se llena con lo que entregan Wikidata y
ElectionGuide, y lo que entregan viene en inglés: once cadenas, entre ellas los
nombres de cuatro elecciones y de seis cuerpos legislativos. Otras veintinueve
están en castellano pero sin una sola tilde, incluidas las citas
constitucionales. Nadie las traducía ni las acentuaba, de modo que la portada
anuncia "2027 Argentine general election" y cita la "Constitucion Politica de
Colombia, articulo 138".

**POR QUE NO SE CORRIGE EL ARCHIVO.** `calendario.json` lo lee también la
portada publicada. Cambiarlo ahí haría salir la corrección en la próxima corrida
horaria, sin que la dirección la haya visto. Así que la corrección vive acá y la
aplica el generador de la página nueva, que no se publica. El día que la
dirección lo ordene, la misma tabla sirve para el archivo.

**POR QUE ES UNA TABLA Y NO UN ALGORITMO.** Acentuar por regla automática
inventa. En castellano *adelanto* y *adelantó*, *verifico* y *verificó*,
*levanto* y *levantó* son palabras distintas: un corrector ciego habría escrito
"el analista verifico el plazo" donde el texto dice que no lo verificó. Cada
cadena de acá está escrita a mano, cotejada contra su entrada, y lo único que
cambia es la ortografía: ni una palabra se agrega ni se quita.

**UNA ACLARACION, PARA NO LLAMAR ERROR A LO QUE NO LO ES.** *Periodo* sin tilde
es correcto y está en el diccionario; *período* también. No se corrige una falta,
se unifica con la forma que el propio archivo ya usa en sus otras entradas.

**Y LO QUE PASA SI MAÑANA ENTRA UNA NUEVA.** La fuente sigue entregando en
inglés, de modo que una eleccion cargada el mes que viene volveria a entrar sin
traducir. Por eso `revisar` devuelve lo que no reconoce, y el generador lo canta
en vez de dejarlo pasar en silencio: un vacio que nadie ve es el que se publica.
"""
import re
import unicodedata

# Las once del inglés. Los cuerpos y la presidencia viajan dentro de `cuerpos`.
#
# **DOMINICAN NO ES LA REPUBLICA DOMINICANA.** La entrada lleva `iso=DMA`:
# es Dominica, cuyo parlamento se llama House of Assembly. Traducirla de
# memoria habria puesto una eleccion general en el pais equivocado.
INGLES = {
    "2026 Brazilian parliamentary election · Elecciones generales de Brasil de 2026":
        "Elecciones generales de Brasil de 2026",
    "2026 Dominican general election": "Elecciones generales de Dominica de 2026",
    "2026 Grenadian general election": "Elecciones generales de Granada de 2026",
    "2027 Argentine general election": "Elecciones generales de Argentina de 2027",
    "Haitian Chamber of Deputies": "Cámara de Diputados de Haití",
    "Brazilian Chamber of Deputies": "Cámara de Diputados de Brasil",
    "Brazilian Federal Senate": "Senado Federal de Brasil",
    "Brazilian Presidency": "Presidencia de Brasil",
    "Dominican House of Assembly": "Cámara de la Asamblea de Dominica",
    "Haitian Senate": "Senado de Haití",
    "Haitian Presidency": "Presidencia de Haití",
}

# Las veintinueve sin tilde. Solo cambia la ortografia.
TILDES = {
    "eleccion": "elección",
    "periodo legislativo": "período legislativo",
    "vencimiento de norma de excepcion": "vencimiento de norma de excepción",
    "Camara de Representantes": "Cámara de Representantes",
    "Congreso de la Republica": "Congreso de la República",
    "Senado de la Republica": "Senado de la República",
    "Presidencia de la Republica": "Presidencia de la República",
    "Boletin Oficial de la Republica Argentina":
        "Boletín Oficial de la República Argentina",
    "Constitucion, art. 89": "Constitución, art. 89",
    "Constitucion, art. 104": "Constitución, art. 104",
    "Constitucion, art. 158": "Constitución, art. 158",
    "Constitucion Nacional, art. 63": "Constitución Nacional, art. 63",
    "Constitucion Nacional, art. 184": "Constitución Nacional, art. 184",
    "Acto Legislativo 02 de 2023, que reformo el articulo 138":
        "Acto Legislativo 02 de 2023, que reformó el artículo 138",
    "Reglamento del Congreso, art. 49 (no la Constitucion)":
        "Reglamento del Congreso, art. 49 (no la Constitución)",
    "Ley 606, arts. 4 y 8; la Constitucion no fija fechas":
        "Ley 606, arts. 4 y 8; la Constitución no fija fechas",
    "Constitucion art. 189; Ley Organica del Poder Legislativo art. 55":
        "Constitución art. 189; Ley Orgánica del Poder Legislativo art. 55",
    "Constitucion art. 116, reformado por Ley 9850 (La Gaceta 227, Alcance 240, 10/9/2020)":
        "Constitución art. 116, reformado por Ley 9850 (La Gaceta 227, Alcance 240, 10/9/2020)",
    "Ley Organica Constitucional 18.918, art. 6; la Constitucion, art. 55, remite a ella":
        "Ley Orgánica Constitucional 18.918, art. 6; la Constitución, art. 55, remite a ella",
    "Cierre del primer periodo de sesiones ordinarias del Congreso de la Republica":
        "Cierre del primer período de sesiones ordinarias del Congreso de la República",
    "Inicio del segundo periodo de sesiones ordinarias, con prohibicion de tramitar "
    "leyes estatutarias hasta el 15 de marzo":
        "Inicio del segundo período de sesiones ordinarias, con prohibición de tramitar "
        "leyes estatutarias hasta el 15 de marzo",
    "Se agota la vigencia de treinta dias del Decreto Gubernativo 8-2026, estado de "
    "sitio circunscripto a Zacapa e Izabal":
        "Se agota la vigencia de treinta días del Decreto Gubernativo 8-2026, estado de "
        "sitio circunscripto a Zacapa e Izabal",
    "Constitucion Politica de Colombia, articulo 138: el primer periodo corre del "
    "20 de julio al 16 de diciembre":
        "Constitución Política de Colombia, artículo 138: el primer período corre del "
        "20 de julio al 16 de diciembre",
    "Constitucion Politica, articulo 138, con la reforma del Acto Legislativo 02 de "
    "2023 (Diario Oficial 52.448 del 6/7/2023), que adelanto el inicio del segundo "
    "periodo del 16 de marzo al 16 de febrero":
        "Constitución Política, artículo 138, con la reforma del Acto Legislativo 02 de "
        "2023 (Diario Oficial 52.448 del 6/7/2023), que adelantó el inicio del segundo "
        "período del 16 de marzo al 16 de febrero",
    "Prensa guatemalteca y agencia estatal (Emisoras Unidas, 14 y 17/11/2026), con la "
    "ratificacion por el Decreto 29-2026 del Congreso del 17/11/2026":
        "Prensa guatemalteca y agencia estatal (Emisoras Unidas, 14 y 17/11/2026), con la "
        "ratificación por el Decreto 29-2026 del Congreso del 17/11/2026",
    "ENTRA POR EL PANEL DEL 1/12/2026. El calendario de la casa no tenia una sola "
    "entrada venezolana y el expediente afirmaba 'sin fechas institucionales en "
    "+-60 dias'.":
        "ENTRA POR EL PANEL DEL 1/12/2026. El calendario de la casa no tenía una sola "
        "entrada venezolana y el expediente afirmaba 'sin fechas institucionales en "
        "+-60 días'.",
    "ENTRA POR EL DICTAMEN DEL 1/12/2026. Es el nodo que ordenaba toda la alerta "
    "2026-11-25-COL-S y el expediente afirmaba 'sin fechas institucionales en +-60 "
    "dias'. Rotulada: la Oficina no la leyo en el Congreso mismo, la toma del texto "
    "constitucional citado por el disenso.":
        "ENTRA POR EL DICTAMEN DEL 1/12/2026. Es el nodo que ordenaba toda la alerta "
        "2026-11-25-COL-S y el expediente afirmaba 'sin fechas institucionales en +-60 "
        "días'. Rotulada: la Oficina no la leyó en el Congreso mismo, la toma del texto "
        "constitucional citado por el disenso.",
    "ROTULADA Y CON RESERVA EXPRESA DEL ANALISTA: no se verifico el plazo en norma ni "
    "hay cronograma publicado, y los proyectos no estan en linea. Entra igual porque "
    "una fecha sin confirmar sirve para mirar mejor, que nunca es el riesgo.":
        "ROTULADA Y CON RESERVA EXPRESA DEL ANALISTA: no se verificó el plazo en norma ni "
        "hay cronograma publicado, y los proyectos no están en línea. Entra igual porque "
        "una fecha sin confirmar sirve para mirar mejor, que nunca es el riesgo.",
    "ROTULADA Y CON UN VACIO DECLARADO POR EL PROPIO DISENSO: no se verifico si una "
    "reforma posterior levanto la prohibicion de tramitar estatutarias entre el 16/2 y "
    "el 15/3, y se hallo mencion de un proyecto de 2025 con esa finalidad sin "
    "establecer su suerte. Se carga porque es el nodo que da vuelta el calculo de la "
    "alerta COL-S -para una ley estatutaria, radicar en diciembre o en marzo deja la "
    "misma ventana util- y porque un nodo rotulado sirve para bajar el umbral del "
    "detector, que es para lo que el calendario existe.":
        "ROTULADA Y CON UN VACÍO DECLARADO POR EL PROPIO DISENSO: no se verificó si una "
        "reforma posterior levantó la prohibición de tramitar estatutarias entre el 16/2 y "
        "el 15/3, y se halló mención de un proyecto de 2025 con esa finalidad sin "
        "establecer su suerte. Se carga porque es el nodo que da vuelta el cálculo de la "
        "alerta COL-S -para una ley estatutaria, radicar en diciembre o en marzo deja la "
        "misma ventana útil- y porque un nodo rotulado sirve para bajar el umbral del "
        "detector, que es para lo que el calendario existe.",
    "ENTRA POR EL PANEL DEL 9/12/2026, Y ES UN TIPO DE NODO QUE EL CALENDARIO NO TENIA. "
    "Hasta hoy el archivo guardaba elecciones, periodos de sesiones, audiencias y plazos "
    "presupuestarios: todos nodos de agenda, que se sabe de antemano. Un decreto de "
    "excepcion con vigencia contada en dias es otra cosa -nace de golpe y vence solo-, y "
    "es **el unico plazo que obliga a un actor a decidir** dentro de la ventana de la "
    "alerta `2026-12-02-GTM-S`. Sin este nodo, el calendario de Guatemala mostraba el "
    "cierre de sesiones del 30/11 y la apertura del 14/1 y nada en el medio, justo donde "
    "esta la decision. ROTULADA Y CON EL VACIO A LA VISTA: el numero del decreto, su "
    "entrada en vigor el 15/11/2026 y los treinta dias de vigencia vienen de prensa y de "
    "la agencia estatal; **el texto del decreto en el Diario de Centro America no se "
    "abrio**, asi que el dia exacto del vencimiento es el 14 o el 15 de diciembre y se "
    "carga el 14, el primero de los dos. La imprecision no molesta para lo que el "
    "calendario hace -bajar el umbral del detector en la ventana- y si molestaria para "
    "sostener un juicio, donde no debe usarse sin leer el decreto. SE LIMPIA SOLA: es una "
    "fecha de un solo uso, no una regla anual. Cuando la alerta cierre, este nodo ya no "
    "significa nada y se borra de aca.":
        "ENTRA POR EL PANEL DEL 9/12/2026, Y ES UN TIPO DE NODO QUE EL CALENDARIO NO TENÍA. "
        "Hasta hoy el archivo guardaba elecciones, períodos de sesiones, audiencias y plazos "
        "presupuestarios: todos nodos de agenda, que se sabe de antemano. Un decreto de "
        "excepción con vigencia contada en días es otra cosa -nace de golpe y vence solo-, y "
        "es **el único plazo que obliga a un actor a decidir** dentro de la ventana de la "
        "alerta `2026-12-02-GTM-S`. Sin este nodo, el calendario de Guatemala mostraba el "
        "cierre de sesiones del 30/11 y la apertura del 14/1 y nada en el medio, justo donde "
        "está la decisión. ROTULADA Y CON EL VACÍO A LA VISTA: el número del decreto, su "
        "entrada en vigor el 15/11/2026 y los treinta días de vigencia vienen de prensa y de "
        "la agencia estatal; **el texto del decreto en el Diario de Centro América no se "
        "abrió**, así que el día exacto del vencimiento es el 14 o el 15 de diciembre y se "
        "carga el 14, el primero de los dos. La imprecisión no molesta para lo que el "
        "calendario hace -bajar el umbral del detector en la ventana- y sí molestaría para "
        "sostener un juicio, donde no debe usarse sin leer el decreto. SE LIMPIA SOLA: es una "
        "fecha de un solo uso, no una regla anual. Cuando la alerta cierre, este nodo ya no "
        "significa nada y se borra de acá.",
}

TABLA = dict(INGLES)
TABLA.update(TILDES)

# Para avisar de lo que entre nuevo. Palabra funcional inglesa, no "General" ni
# "Nacional", que en castellano son nuestras.
_ING = re.compile(r"\b(of|the|Chamber|Deputies|election|Senate|Parliament|House)\b")
_PIDE_TILDE = re.compile(
    r"\b(Constitucion|Republica|articulo|eleccion|prorroga|excepcion|Politica|"
    r"Organica|ratificacion|prohibicion|Camara|Boletin|imprecision|decision|"
    r"sesion|numero|unico|vacio)\b")


def _sin_tildes(t):
    return not any(unicodedata.combining(c)
                   for c in unicodedata.normalize("NFD", t))


def castellano(valor):
    """Traduce y acentua una cadena. Lo que no esta en la tabla vuelve igual."""
    return TABLA.get(valor, valor)


def arreglar(o):
    """Recorre el calendario y devuelve una copia en castellano."""
    if isinstance(o, dict):
        return {k: arreglar(v) for k, v in o.items()}
    if isinstance(o, list):
        return [arreglar(v) for v in o]
    if isinstance(o, str):
        return castellano(o)
    return o


def revisar(o, pendientes=None):
    """Lo que quedaria en ingles o sin tilde DESPUES de aplicar la tabla.

    No corrige: avisa. La fuente externa sigue entregando en ingles, de modo que
    la eleccion que se cargue el mes que viene va a entrar sin traducir, y un
    hueco que nadie mira es el que termina publicado.
    """
    pendientes = [] if pendientes is None else pendientes
    if isinstance(o, dict):
        for v in o.values():
            revisar(v, pendientes)
    elif isinstance(o, list):
        for v in o:
            revisar(v, pendientes)
    elif isinstance(o, str) and len(o) > 3:
        if _ING.search(o):
            pendientes.append(("ingles", o))
        elif _PIDE_TILDE.search(o) and _sin_tildes(o):
            pendientes.append(("sin tilde", o))
    return pendientes
