# -*- coding: utf-8 -*-
"""El vocabulario del vigía: qué titular de un organismo se convierte en hecho.

**Esto es el instrumento, no una lista de palabras.** Decide qué se mide, y un
vocabulario mal escrito sesga la medición desde el primer día sin que el sesgo
se vea: se ve como «no pasó nada» o como «pasa todo el tiempo». Por eso la
dirección lo leyó y lo aprobó antes de que corriera, el 7/10/2026
(`revision/vocabulario-del-vigia-2026-10-07.md`).

**La decisión que ordena todo lo demás.** Una policía publica delitos porque ése
es su trabajo. Con «homicidio» adentro, el vigía dispararía todos los días y la
familia nacería siendo ruido.

    De un organismo oficial, la señal no es el hecho:
    es la respuesta institucional EXCEPCIONAL al hecho.

Un asesinato en Nassau es noticia policial. Un toque de queda en Nassau es una
decisión de autoridad, es rara, y cambia lo que se puede decir de ese Estado.

**El costo, declarado:** el vigía no ve la violencia corriente. Para eso están
ACLED y GDELT. El vigía ve cuándo el Estado hace algo al respecto.

**Por qué hay tres idiomas.** Hasta el 7/10/2026 el vocabulario estaba sólo en
español, y Guyana, Belice y Barbados publican en inglés: los tres estaban
vigilados, con línea de base tomada, y **ninguna palabra podía coincidir con lo
que publicaban**. Si Guyana anunciaba su fecha, el vigía la veía moverse y no la
declaraba. Eso explica parte del «cero hechos» de los primeros días.
"""

# Las palabras van sin tildes y en minúsculas: así se las compara. Los
# fragmentos cortados —«renunci», «resign»— son a propósito y cubren las
# variantes (renuncia, renunció, renuncian).

ELECTORAL = {
    "es": ("convocatoria", "convoca", "cronograma", "calendario electoral",
           "fecha de la eleccion", "fecha de las elecciones", "dia de la eleccion",
           "postergacion", "posterga", "aplazamiento", "aplaza", "suspension de",
           "segunda vuelta", "balotaje", "ballotage", "eleccion extraordinaria",
           "elecciones generales", "elecciones nacionales", "comicios",
           "inscripcion de candidat", "cierre de listas", "padron electoral"),
    "en": ("election date", "polling day", "general election", "by-election",
           "nomination day", "voter registration", "postpone", "writ of election",
           "electoral calendar", "runoff", "run-off", "election day"),
    "fr": ("date du scrutin", "jour du scrutin", "elections generales",
           "calendrier electoral", "inscription des electeurs", "second tour",
           "report du scrutin"),
}

# Rupturas de la normalidad institucional.
GOBERNABILIDAD = {
    "es": ("renunci", "dimision", "destitu", "remocion del", "mocion de censura",
           "voto de censura", "disolucion del congreso", "disolucion del parlamento",
           "juicio politico", "estado de sitio", "estado de excepcion",
           "cambio de gabinete", "nuevo gabinete", "huelga general", "paro general",
           "manifestacion", "protesta"),
    "en": ("resign", "step down", "removed from office", "ousted",
           "no-confidence", "no confidence", "dissolve parliament",
           "dissolution of parliament", "prorogation", "impeach",
           "state of emergency", "cabinet reshuffle", "sworn in as minister",
           "general strike", "industrial action", "demonstration",
           "protest march", "rally",
           # LA RESPUESTA INSTITUCIONAL A UNA CRISIS DE INTEGRIDAD. Autorizadas
           # el 18/12/2026. No son hechos -una detencion la ordena otro Estado-
           # sino actos del propio: su jefe de gobierno habla a la nacion, se
           # nombra una comision, se responde a sanciones extranjeras.
           #
           # POR QUE HICIERON FALTA. El 13/12/2026 el ex jefe de la Policia Real
           # de Bahamas fue detenido en Miami por narcotrafico, con mas de una
           # decena de policias y marinos imputados. El vigia mira la Oficina
           # del Primer Ministro y la policia de Bahamas, recibio los tres
           # comunicados oficiales y los descarto: el vocabulario de seguridad
           # son actos de excepcion -toque de queda, motin, cierre de frontera-
           # y ninguna de esas palabras entra en un comunicado asi.
           #
           # MEDIDAS ANTES DE ENTRAR, contra los 460 titulares que el vocabulario
           # ya habia descartado: pegan en 3 titulares, los 3 de Bahamas, con
           # CERO falsos positivos. `prueba_vocabulario.py` lo repite.
           #
           # "sanctions" a secas NO entra, y "sancion" en castellano tampoco:
           # sancionar una ley es promulgarla, y el calendario de Venezuela
           # lleva escrito "plazo de sancion de las leyes de Presupuesto". Esa
           # raiz marcaria como crisis el tramite ordinario de un parlamento.
           "national address", "independent commission", "visa restrictions",
           "treasury department sanctions"),
    "fr": ("demission", "demissionne", "destitu", "revocation",
           "motion de censure", "dissolution du parlement", "etat d'urgence",
           "remaniement", "greve generale", "manifestation"),
}

# Medidas de excepción, no delitos.
SEGURIDAD = {
    # "estado de sitio" y sus pares, autorizados el 18/12/2026. Estaban en el
    # vocabulario de GOBERNABILIDAD y faltaban en este, que es el que la casa
    # declara como el de las medidas de excepcion. Guatemala declaro y amplio un
    # estado de sitio -a Escuintla y dos municipios de San Marcos-, lo publico, y
    # los dos titulares quedaron en la pila de descartes: Guatemala tiene
    # organismo de gobernabilidad y de seguridad, y si hubieran pasado por el
    # primero habrian coincidido, asi que los juzgo el que no tenia el termino.
    #
    # "ley marcial" y "martial law" NO entran: es otra figura juridica, no la
    # traduccion de esta, y ensancharla de paso seria meter sin medir lo que no
    # se autorizo.
    "es": ("estado de sitio", "toque de queda", "estado de emergencia",
           "despliegue militar",
           "fuerzas armadas en las calles", "motin",
           "amotinamiento", "fuga masiva", "masacre", 
           "aviso a la poblacion", "cierre de frontera"),
    "en": ("state of siege", "curfew", "state of emergency",
           "state of public emergency",
           "emergency powers", "defence force deployed", "troops deployed", "joint operation", "riot", "prison unrest",
           "mass escape", "prison break", "massacre", "mass casualty", "public safety advisory", "border closure",
           "border closed"),
    "fr": ("etat de siege", "couvre-feu", "etat d'urgence",
           "deploiement militaire", "mutinerie", "emeute", "evasion massive",
           "massacre", "alerte de securite", "fermeture de la frontiere"),
}

# Hoy ningún organismo del padrón es un regulador de telecomunicaciones. Queda
# escrito para el día que entre uno, y no se aplica a nadie mientras tanto.
ENTORNO = {
    "es": ("suspension del servicio", "bloqueo de", "restriccion de acceso",
           "corte de internet"),
    "en": ("service suspension", "service disruption", "blocked", "access restriction",
           "internet shutdown", "internet outage"),
    "fr": ("suspension du service", "blocage", "coupure d'internet"),
}

# Qué vocabulario le toca a cada organismo, según su `materia`, y a qué eje de
# FEMÓNOE va el hecho que produzca.
POR_MATERIA = {
    "electoral":      (ELECTORAL, "gobernabilidad"),
    "gobernabilidad": (GOBERNABILIDAD, "gobernabilidad"),
    "seguridad":      (SEGURIDAD, "seguridad"),
    "entorno":        (ENTORNO, "entorno informativo"),
}


# LO QUE NUNCA ES UNA MEDIDA DE EXCEPCION, DIGA LO QUE DIGA EL TITULAR.
#
# Medido el 1/12/2026 sobre el PRIMER hecho que esta puerta produjo en su vida:
# «Policia despliega un fuerte operativo de seguridad en la previa de la final
# de la CONMEBOL Libertadores». Coincidio con «operativo de seguridad» y abrio
# un borrador de alerta sobre un partido de futbol.
#
# Se hicieron DOS cosas, y las dos hacen falta. Primero salieron del vocabulario
# los terminos de policia de rutina -«operativo de seguridad», «alerta de
# seguridad» y sus pares en ingles y frances-: no describen un acto de
# excepcion, describen el oficio cotidiano de una policia. Una crisis de verdad
# tambien se nombra con «estado de emergencia», «toque de queda» o «despliegue
# militar», que quedaron.
#
# Pero eso no alcanzaba, porque hasta un despliegue militar puede ser un
# desfile. Por eso esta guarda: si el titular ocurre en un contexto deportivo o
# ceremonial, no dispara aunque coincida. Es deliberadamente angosta -nombra
# ocasiones, no temas- para no tapar un hecho real que pase a proposito de un
# acto publico: una represion EN una marcha es un hecho, y «marcha» no esta aca.
EXCLUSIONES = (
    "libertadores", "sudamericana", "mundial", "copa america", "eliminatorias",
    "final de la copa", "superclasico", "clasico", "partido", "estadio",
    "futbol", "seleccion nacional", "hinchada", "parcial visitante",
    "maraton", "juegos olimpicos", "panamericanos",
    "desfile", "acto protocolar", "visita de estado", "visita oficial",
    "asuncion presidencial", "jura de", "cumbre", "carnaval", "procesion",
    "fiestas patrias", "aniversario patrio", "recital", "festival",
    # Las mismas ocasiones, en los otros dos idiomas en que publican los
    # organismos del padron. Perderse la guarda por el idioma seria repetir
    # el defecto que el cotejo multilingue vino a corregir.
    "world cup", "qualifier", "football", "soccer", "stadium", "derby",
    "cup final", "olympic", "marathon", "carnival", "parade", "state visit",
    "official visit", "summit", "inauguration ceremony", "concert",
    "coupe du monde", "stade", "finale de la coupe", "defile", "carnaval",
    "visite officielle", "visite d'etat", "sommet", "ceremonie")


def eje_de(materia):
    """A qué eje de la casa va lo que publique un organismo de esta materia."""
    return POR_MATERIA.get(materia, POR_MATERIA["electoral"])[1]


# LOS QUE SI PUEDEN SEGUIR: raices, no palabras.
#
# El cotejo es por SUBCADENA, y eso es deliberado para las raices -«renunci»
# tiene que agarrar «renuncia», «renuncio» y «renunciaron»-. Pero sobre una
# palabra completa la misma regla muerde: el 3/12/2026 «marcha de» coincidio
# dentro de «la marcha DEL programa de abasto de agua» -donde marcha significa
# avance- y abrio un borrador de alerta sobre una visita presidencial a una obra
# de agua. Es el segundo falso positivo de esta puerta en seis dias, y el primero
# por polisemia y no por tema.
#
# Asi que las raices se declaran, y todo lo demas exige terminar en palabra: sin
# esto «protesta» agarra «protestante», «gang» agarra «ganga» y «carte» agarra
# «cartera».
RAICES = frozenset({
    "renunci", "destitu", "convoca", "posterga", "aplaza", "suspension de",
    "inscripcion de candidat", "secuestr", "asesin", "homicid", "pandill",
    "violen", "desinformac", "desinforma", "carte", "narco", "censur",
    "resign", "postpone", "impeach", "demissionne",
})


def _coincide(palabra, plano):
    i = plano.find(palabra)
    if i < 0:
        return False
    if palabra in RAICES:
        return True
    fin = i + len(palabra)
    return fin >= len(plano) or not plano[fin].isalpha()


# LOS ACTOS DE EXCEPCION, UN CONJUNTO COMUN · PREPARADO EL 18/12/2026, INERTE
#
# **Por que.** Hasta hoy los actos de excepcion estaban repartidos entre la
# lista de gobernabilidad y la de seguridad, y `menciona` consulta UNA sola
# segun la materia del organismo. Medidas las dos, cinco de siete vivian en una
# sola lista: "estado de emergencia", "toque de queda", "curfew" y "state of
# siege" solo en seguridad; "estado de excepcion" solo en gobernabilidad. O sea
# que un acto de excepcion se reconocia o no SEGUN QUIEN LO ANUNCIABA, que no
# tiene nada que ver con el acto.
#
# Lo que costo, en un solo dia de revision: los dos titulares del estado de
# sitio de Guatemala y la prorroga del estado de emergencia en Pataz, Peru,
# los tres en la pila de descartes. Agregar la palabra que falta tapa un caso
# por vez y deja el reparto intacto.
#
# **Que es.** Los actos de excepcion de una autoridad, que valen cualquiera sea
# el organismo que los publique. NO entran acá las protestas, las huelgas ni las
# manifestaciones -no son actos de autoridad- ni los motines, las fugas y las
# masacres -son hechos, no actos-. Esos siguen donde estaban.
#
# **ENCENDIDO el 18/12/2026 por orden de la direccion.** `menciona` lo consulta
# siempre, y `comun=False` queda solo para poder medir contra el reparto viejo:
# asi `prueba_comun.py` sigue sirviendo. Medido antes de encenderlo contra los
# 460 titulares descartados: recupera uno -la prorroga del estado de emergencia
# en Pataz y en provincias fronterizas de Loreto, Peru- y ningun falso positivo.
# Su valor es hacia adelante, no hacia atras: evita el proximo caso partido
# entre dos listas.
EXCEPCION = {
    "es": ("estado de sitio", "estado de emergencia", "estado de excepcion",
           "toque de queda", "despliegue militar", "fuerzas armadas en las calles",
           "cierre de frontera"),
    "en": ("state of siege", "state of emergency", "state of public emergency",
           "emergency powers", "curfew", "troops deployed", "defence force deployed",
           "border closure", "border closed"),
    "fr": ("etat de siege", "etat d'urgence", "couvre-feu", "deploiement militaire",
           "fermeture de la frontiere"),
}


def es_excepcion(palabra):
    """Si la palabra que coincidio es un acto de excepcion.

    Existe para que el EJE lo decida el acto y no el organismo: un toque de
    queda es del eje de seguridad lo anuncie el ministerio del interior o la
    autoridad electoral. Sin esto, el mismo hecho publicado por dos organismos
    de materias distintas cae en ejes distintos y **no se corrobora a si mismo**,
    que es el precio escondido del reparto viejo.
    """
    return any(palabra in raices for raices in EXCEPCION.values())


def menciona(titular, materia="electoral", idioma="es", comun=True):
    """La palabra del vocabulario que aparece en el titular, o None.

    Se busca **en el idioma del organismo y además en los otros dos**: un
    gobierno caribeño puede publicar un comunicado en español, y un organismo
    haitiano alterna francés y criollo. Perderse un hecho por el idioma en que
    vino escrito sería repetir el defecto que esto vino a corregir.
    """
    plano = _plano(titular)
    for fuera in EXCLUSIONES:
        if fuera in plano:
            return None
    tablas = [POR_MATERIA.get(materia, POR_MATERIA["electoral"])[0]]
    if comun:
        # El conjunto comun va PRIMERO: si un titular trae un acto de excepcion
        # y ademas una palabra de la materia, manda el acto.
        tablas.insert(0, EXCEPCION)
    for tabla in tablas:
        orden = [idioma] + [k for k in tabla if k != idioma]
        for lengua in orden:
            for palabra in tabla.get(lengua, ()):
                if _coincide(palabra, plano):
                    return palabra
    return None


def _plano(texto):
    import unicodedata
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")
