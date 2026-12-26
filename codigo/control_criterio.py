# -*- coding: utf-8 -*-
"""Revisa el criterio de resolución ANTES de convocar al panel. No juzga.

**De dónde sale este programa.** El 17/11/2026 la casa corrió el ciclo completo
sobre dos alertas: cuatro analistas del panel ciego y dos dictámenes del décimo
hombre. **Las dos murieron, y ninguna por el juicio: las dos por el criterio.**

  `2026-11-10-HTI-G` — el hecho admitía actos de **dos Estados** y el criterio
  sólo enumeraba fuentes de uno. Un decreto salvadoreño del 30/9 ya enunciaba
  dos de los cuatro términos pedidos: un resolutor competente fallaba el juicio
  en diciembre **con un documento de septiembre**. La alerta nacía falsa.

  `2026-11-11-BLZ-S` — la fuente designada para el acto más vivo **no podía ver
  el acto dentro del plazo**: el listado del caso ante la Corte Internacional no
  registra nada posterior a junio de 2022. Un escrito presentado en la ventana
  se habría resuelto «ocurrió» **por rezago de la fuente, no por acierto**. Y
  contadas las siete aplicaciones del criterio, no había una sola falsificación.

Las dos fallas son **mecánicamente detectables antes de gastar un solo token de
panel**. Eso es lo que hace este programa.

**Lo que NO hace.** No juzga el hecho, no toca la banda, no decide si la alerta
sale. Dice si el criterio tiene uno de los defectos que la casa ya pagó. Un
criterio que pasa estos controles puede ser igual un mal criterio; uno que no
los pasa **ya se sabe** que va a romperse, y sale más barato saberlo antes.

Uso:
    python control_criterio.py                 revisa todos los borradores
    python control_criterio.py <ident>         revisa uno
    python control_criterio.py --con-red       además prueba las fuentes citadas
"""
import json
import re
import sys
import unicodedata
import http.client
import socket
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"
SALIDA = RAIZ / "datos" / "control-criterio.json"
UA = "FEMONOE-robot/0.1 (Fundacion Sherman Kent; +https://fundacionkent.org)"

PADRON = json.loads((RAIZ / "padron.json").read_text(encoding="utf-8"))["estados"]
SERIES = [f.stem for f in (RAIZ / "datos" / "series").glob("*.csv")]


def _plano(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _estados_nombrados(texto):
    """Qué Estados del padrón aparecen nombrados en un texto.

    Se busca por nombre y por gentilicio corto, no por ISO3: un hecho se escribe
    en castellano —«ni el Ejecutivo haitiano ni el Gobierno de El Salvador»— y
    buscar «HTI» ahí no encuentra nada.
    """
    plano = _plano(texto)
    hallados = set()
    for p in PADRON:
        nombres = [p["nombre"], p.get("nombre_en", "")]
        for n in nombres:
            if n and _plano(n) in plano:
                hallados.add(p["iso3"])
    return hallados


def _dominios(texto):
    return set(re.findall(r"\b([a-z0-9][a-z0-9\-]*(?:\.[a-z0-9\-]+)+)\b",
                          _plano(texto)))


# Extensiones que una URL o una cita de archivo trae al final. **Ninguna de
# estas es un dominio de primer nivel**, y por eso se filtran por extension; las
# que SI lo son -.py Paraguay, .md Moldavia, .sh Santa Elena- las salva
# `_parece_anfitrion`. `.htm` falto hasta el 23/12/2026 y por eso el control
# informaba `mpv1405.htm`, el nombre de archivo de una norma brasilena en el
# repositorio de Planalto, como una fuente que no responde: lo encontro el panel.
ARCHIVOS = (".json", ".csv", ".md", ".py", ".html", ".htm", ".pdf", ".xml",
            ".txt", ".php", ".asp", ".aspx", ".jsp", ".shtml", ".docx", ".xlsx")


SEGUNDO_NIVEL = {"com", "gov", "org", "net", "edu", "mil", "co", "ac", "gob", "web"}


def _parece_anfitrion(d):
    """Distingue `abc.com.py` de `control_criterio.py`, que terminan igual.

    **EL DEFECTO QUE ESTO REPARA, Y QUE FUE MIO.** El 21/12/2026 escribi
    `_canales` para sacar del control los numeros que un criterio escribe con
    punto —la hora «23.59», la Gaceta «6.859»—, y filtre por extension de
    archivo. Pero **`.py` no es solo la extension de Python: es el dominio de
    primer nivel del Paraguay.** El filtro borraba `abc.com.py`,
    `hoy.com.py`, `conatel.gov.py` y `copaco.com.py`, o sea TODOS los canales
    paraguayos, y un criterio del Paraguay que citara solo canales nacionales
    disparaba el hallazgo falso «no nombra ninguna fuente consultable» en el
    control que habilita al panel. Con `--con-red` esos canales ademas no se
    probaban nunca.

    Lo encontraron dos analistas del panel del 23/12/2026, cada uno por su
    cuenta y los dos con la reproduccion escrita. **Es exactamente la falla que
    yo habia ido a corregir esa misma manana** —informar como muerto un canal
    que esta vivo— cometida de nuevo dos horas despues y en el mismo archivo.
    La leccion no es sobre Paraguay: es que una lista de extensiones no sabe
    nada de dominios, y la colision estaba a la vista (`.md` es Moldavia y
    `.sh` es Santa Elena).

    **La regla.** Un anfitrion de verdad tiene tres etiquetas o mas
    —`abc.com.py`, `www.conatel.gov.py`— o lleva un segundo nivel de los que
    usan los Estados —`com`, `gov`, `org`...—. Un archivo tiene dos y su
    primera etiqueta no es ninguna de esas: `control_criterio.py`,
    `tecnicas.md`, `frescura.json`.

    **Lo que esta regla NO resuelve, y queda dicho:** un dominio paraguayo de
    dos etiquetas sin segundo nivel, del tipo `senatics.py`, se sigue leyendo
    como archivo. No aparece en ningun criterio vigente y se prefirio no
    ensanchar la regla hasta tener un caso real, porque ensancharla devuelve el
    ruido que `_canales` vino a sacar.
    """
    e = d.split(".")
    return len(e) >= 3 or (len(e) == 2 and e[0].lower() in SEGUNDO_NIVEL)


def _canales(texto):
    """Los dominios de un texto que de verdad son canales consultables.

    **Por qué no alcanza `_dominios`.** Extrae cualquier cosa con un punto, y un
    criterio está lleno de cosas con punto que no son sitios. Medido el
    21/12/2026 sobre el criterio de Venezuela, el control de fuente ciega
    informaba como fuentes que no responden a **«00.00», «23.59» y «6.859»**: la
    hora de apertura de la ventana, la de cierre, y el número de la Gaceta
    Oficial donde se publicó la ley. Tres hallazgos falsos que ahogaban al único
    verdadero, en un control que habilita el panel.

    Un canal tiene un dominio de primer nivel alfabético y ninguna etiqueta
    puramente numérica. Eso basta para separar un sitio de una hora.
    """
    fuera = set()
    for d in _dominios(texto):
        if "." not in d:
            continue
        if d.endswith(ARCHIVOS) and not _parece_anfitrion(d):
            continue
        etiquetas = d.split(".")
        tope = etiquetas[-1]
        if len(tope) < 2 or not tope.isalpha():
            continue
        if any(e.isdigit() for e in etiquetas):
            continue
        fuera.add(d)
    return fuera


def _responde(dominio, segundos=12):
    """Si el canal contesta, y de qué muere cuando no. Devuelve (código, nota).

    **Tres defectos de la versión anterior, los tres medidos el 21/12/2026** al
    contrastar este control contra canales leídos en vivo el día antes:

    1. **Probaba sólo con HEAD.** Muchos servidores rechazan el método o lo
       ignoran, y el control los daba por muertos.
    2. **Probaba sólo el dominio pelado, que es el que escriben los criterios.**
       `camara.gov.co` y `presidencia.gov.co` no resuelven sin `www.`; con el
       prefijo contestan 200 las dos. El control las informaba como fuentes que
       no responden, y por ese hallazgo falso una alerta podía quedar observada
       al nacer.
    3. **«No respondió» no dice nada.** No es lo mismo un dominio que no
       resuelve —que puede ser un error del propio criterio— que un servidor que
       corta la conexión o un certificado vencido, que son caídas del día.

    Un canal informado como mudo cuando está vivo es peor que no probar: manda a
    corregir un criterio que no tiene ese defecto.
    """
    motivo = None
    anfitriones = (dominio,) if dominio.startswith("www.") else (dominio, f"www.{dominio}")
    for anfitrion in anfitriones:
        for esquema in ("https://", "http://"):
            for metodo in ("HEAD", "GET"):
                try:
                    req = urllib.request.Request(esquema + anfitrion, method=metodo,
                                                 headers={"User-Agent": UA})
                    with urllib.request.urlopen(req, timeout=segundos) as r:
                        if metodo == "GET":
                            r.read(1024)        # que de verdad entregue algo
                        return r.status, ("con www" if anfitrion != dominio else "")
                except urllib.error.HTTPError as e:
                    return e.code, ("con www" if anfitrion != dominio else "")
                except urllib.error.URLError as e:
                    razon = str(getattr(e, "reason", e)).lower()
                    if "certificate" in razon:
                        motivo = "certificado vencido"
                    elif isinstance(getattr(e, "reason", None), socket.gaierror):
                        motivo = "el dominio no resuelve"
                    elif "timed out" in razon:
                        motivo = "tiempo agotado"
                    else:
                        motivo = motivo or "no conecta"
                except (http.client.HTTPException, socket.timeout):
                    motivo = "corta la conexión"
                except Exception:               # noqa: BLE001
                    motivo = motivo or "no conecta"
    return None, motivo or "no conecta"


# ── LOS CONTROLES ────────────────────────────────────────────────────────────

GACETA = ("diario oficial", "gaceta", "boletin oficial", "journal officiel",
          "moniteur", "official gazette", "registro oficial")
LEGISLATURA = ("asamblea", "congreso", "parlamento", "camara de diputados",
               "senado", "assemblee", "parliament", "house of representatives")


def c1_actor_sin_gaceta(a):
    """L-08 · Si el hecho admite actos de varios Estados, el criterio tiene que
    nombrar, PARA CADA UNO, su gaceta oficial o su órgano legislativo.

    **Por qué no alcanza con nombrar al Estado.** Pagada en `2026-11-10-HTI-G`:
    el criterio **sí** nombraba canales salvadoreños —la Presidencia y un
    ministerio— y aun así se rompió, porque el acto que lo resolvía era un
    **decreto legislativo publicado en el Diario Oficial**. Nombrar al Ejecutivo
    de un Estado y creer que se cubrió ese Estado es el error exacto: las leyes y
    los decretos no salen por la oficina de prensa.

    Se mira por cláusula: a qué Estado pertenece cada tramo del criterio y si
    ese tramo nombra su gaceta o su legislatura.
    """
    hecho = (a.get("juicio") or {}).get("hecho_anunciado") or ""
    criterio = a.get("criterio_de_resolucion") or ""
    actores = _estados_nombrados(hecho)
    if len(actores) < 2:
        return None
    nombre = {p["iso3"]: p["nombre"] for p in PADRON}
    sin_gaceta = []
    for iso in sorted(actores):
        # las cláusulas que hablan de este Estado
        tramos = [c for c in re.split(r"[;.]\s+", criterio)
                  if iso in _estados_nombrados(c)]
        texto = _plano(" ".join(tramos))
        if not any(g in texto for g in GACETA + LEGISLATURA):
            sin_gaceta.append(nombre.get(iso, iso))
    if not sin_gaceta:
        return None
    return ("El hecho admite actos de {} Estados y **no se pudo atribuir una "
            "gaceta oficial ni un órgano legislativo** a: {}. Nombrar al "
            "Ejecutivo no cubre a un Estado — las leyes y los decretos no salen "
            "por la oficina de prensa, y eso rompió la alerta de Haití del "
            "10/11/2026 (lección L-08). **Ojo con el falso positivo:** la "
            "atribución es por cláusula, así que una gaceta nombrada sin su país "
            "—«Le Moniteur, journal officiel de la République»— no se empareja. "
            "Verificar a mano y, si está, escribir el país al lado."
            .format(len(actores), ", ".join(sin_gaceta)))


def c6_sin_direccion_exacta(a):
    """El criterio tiene que nombrar **la página**, no sólo el organismo.

    Hallado el 17/11/2026 al construir este control: **ninguno** de los dos
    criterios del día traía una sola dirección completa. Decían «los comunicados
    de la Primature» o «el listado del expediente del caso», y eso obliga a quien
    resuelve a buscar y elegir, que es precisamente lo que el criterio existe
    para evitar — «tiene que poder aplicarlo alguien que no participó».

    Sin dirección exacta tampoco se puede comprobar nada de lo demás: no se sabe
    si la fuente responde, ni si está al día, ni si muestra el acto dentro del
    plazo.
    """
    criterio = a.get("criterio_de_resolucion") or ""
    if re.search(r"https?://", criterio):
        return None
    if not criterio:
        return None
    return ("El criterio nombra fuentes pero **ninguna dirección exacta**. Quien "
            "resuelve tiene que buscar y elegir, que es lo que el criterio vino a "
            "evitar; y sin dirección no se puede comprobar si la fuente responde "
            "ni si está al día.")


def c2_sin_ventana(a):
    """El criterio tiene que acotar el acto A LA VENTANA, o lo resuelve algo
    anterior.

    Pagada en `2026-11-10-HTI-G`: el criterio no exigía que el acto fuera nuevo
    ni bilateral, así que un decreto de septiembre lo satisfacía en diciembre.
    """
    criterio = _plano(a.get("criterio_de_resolucion") or "")
    if not criterio:
        return "No hay criterio de resolución escrito."
    anios = set(re.findall(r"\b(20\d\d)\b", criterio))
    tiene_fechas = len(re.findall(r"\b\d{1,2} de [a-z]+ de 20\d\d\b", criterio)) >= 2 \
        or len(re.findall(r"\b20\d\d-\d\d-\d\d\b", criterio)) >= 2
    acota = any(x in criterio for x in (
        "dentro de la ventana", "en la ventana", "entre el", "a partir del",
        "posterior al", "dictados o publicados"))
    if tiene_fechas or (anios and acota):
        return None
    return ("El criterio no acota el acto a la ventana: no trae dos fechas ni una "
            "fórmula que excluya lo anterior. Un acto previo al nacimiento de la "
            "alerta puede resolverla, y entonces nace falsa.")


def c3_no_puede_fallar(a):
    """Un criterio que no tiene con qué fallar no acredita nada.

    Pagada en `2026-11-11-BLZ-S`: siete aplicaciones del criterio entre tasa base
    y prueba retroactiva, **cero falsificaciones**, y el décimo hombre señaló que
    la banda correcta era un escalón más arriba — en la que la alerta no advierte
    nada. Es la misma lección que dio el criterio de Cloudflare, que «pasó» sobre
    cero casos.
    """
    pruebas = []
    for quien in ("indicadores", "contexto"):
        f = ALERTAS / f"{a['_ident']}-{quien}.json"
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("prueba_del_criterio"):
                pruebas.append(_plano(d["prueba_del_criterio"]))
    if not pruebas:
        return ("Ningún analista escribió la prueba del criterio corrida hacia "
                "atrás. Sin eso no se sabe si el criterio discrimina o se cumple "
                "siempre.")
    texto = " ".join(pruebas)
    # «0 de N», «ninguna», «cero» aplicadas al resultado: el criterio no falsifica
    sospechoso = re.search(r"\b0 de (\d+)\b", texto) or \
        re.search(r"\bcero (falsificacion|veces)", texto) or \
        re.search(r"\bninguna (fallo|falsifica)", texto)
    if sospechoso:
        return ("La prueba del criterio corrida hacia atrás **no lo falsifica "
                "nunca** ({}). Un criterio que se cumple siempre no mide: "
                "conviene estrechar el hecho o subir la banda, y si la banda "
                "correcta es «casi con certeza», la alerta no advierte nada."
                .format(sospechoso.group(0)))
    return None


def c4_sobre_la_propia_serie(a):
    """La dirección rechazó el molde el 13/10/2026 al descartar
    `2026-10-10-MEX-S`: «FEMÓNOE prediciendo su propia serie». Una plataforma de
    alerta temprana anuncia hechos del mundo, no el futuro de su propio contador.
    """
    hecho = _plano((a.get("juicio") or {}).get("hecho_anunciado") or "")
    if not hecho:
        return None
    if "datos/series" in hecho or any(_plano(s) in hecho for s in SERIES):
        return ("El hecho anunciado es sobre una serie propia de la plataforma. "
                "La dirección rechazó ese molde el 13/10/2026: un lector al que "
                "se le anuncia que un contador va a subir no recibió ninguna "
                "advertencia sobre la región.")
    return None


def c5_fuente_ciega(a, con_red):
    """La fuente designada tiene que poder MOSTRAR el acto dentro del plazo.

    Pagada en `2026-11-11-BLZ-S`: el listado del caso ante la Corte no registra
    nada posterior a junio de 2022, así que un escrito presentado en la ventana
    no se habría visto al vencer. La alerta se habría resuelto por rezago de la
    fuente y no por acierto.

    Sin red se limita a decir cuántas fuentes cita. Con `--con-red` las pide y
    marca la que no responde: **una fuente que no contesta hoy tampoco va a
    contestar el día de resolver**.
    """
    criterio = a.get("criterio_de_resolucion") or ""
    doms = _canales(criterio)
    if not doms:
        return ("El criterio no nombra ninguna fuente consultable. Sin fuente "
                "nombrada, resolver la alerta es una opinión.")
    if not con_red:
        return None
    mudas = []
    for d in sorted(doms):
        estado, nota = _responde(d)
        if estado is None:
            mudas.append(f"{d} ({nota})")
        elif estado >= 500:
            mudas.append(f"{d} (error {estado} del servidor)")
    if mudas:
        return ("Fuentes del criterio que no responden hoy: {}. Una fuente que "
                "no contesta ahora tampoco va a contestar el día de resolver, y "
                "la alerta se cerraría «sin evidencia» por un defecto que se "
                "podía ver al nacer.".format(", ".join(mudas)))
    return None


MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "setiembre", "octubre", "noviembre", "diciembre")


def _fechas_citadas(texto, anio_por_defecto=None, cerca_de=None):
    """Toda fecha que el texto nombre.

    **Con y sin año.** El fundamento de la alerta de Haití decía «15 de
    diciembre» a secas, sin el año, y la primera versión de esto lo perdía: el
    control no se disparaba sobre el caso que lo motivó. Una fecha sin año se
    resuelve al año que la vuelve posterior a la referencia, que es como la
    escribe cualquiera que habla del futuro inmediato.
    """
    plano = _plano(texto)
    salida = set()
    for m in re.finditer(r"(\d{1,2}) de ([a-z]+) de (20\d\d)", plano):
        dia, mes, anio = m.groups()
        if mes in MESES:
            n = MESES.index(mes) + 1
            if n >= 12:
                n = 12
            try:
                salida.add(date(int(anio), min(n, 12), int(dia)))
            except ValueError:
                pass
    for m in re.finditer(r"(20\d\d)-(\d\d)-(\d\d)", plano):
        try:
            salida.add(date(*map(int, m.groups())))
        except ValueError:
            pass
    if anio_por_defecto:
        for m in re.finditer(r"\b(\d{1,2}) de ([a-z]+)\b(?! de 20)", plano):
            dia, mes = m.groups()
            if mes not in MESES:
                continue
            n = MESES.index(mes) + 1
            n = 12 if n >= 12 else n
            candidatas = []
            for anio in (anio_por_defecto, anio_por_defecto + 1):
                try:
                    candidatas.append(date(anio, min(n, 12), int(dia)))
                except ValueError:
                    pass
            # **Con referencia se queda UNA, y no las dos.** Una fecha sin año
            # tiene dos lecturas posibles, y hasta el 9/12/2026 esto agregaba
            # las dos: asi el control termino avisando sobre fechas que nadie
            # escribio. En `2026-12-01-PAN-S` leyo "1 de diciembre" de un
            # titular de prensa del 1/12/2026 y nombro tambien el 1/12/2027,
            # trescientos sesenta y un dias despues, como fecha posterior al
            # vencimiento. Con el dia que el texto esta mirando al lado, se
            # elige la lectura mas cercana a ese dia, que es la que escribio
            # quien escribio. Sin referencia se conserva lo de antes, porque
            # quien no la pasa no tiene con que elegir.
            if cerca_de and candidatas:
                salida.add(min(candidatas, key=lambda f: abs((f - cerca_de).days)))
            else:
                salida.update(candidatas)
    return salida


def c7_plazo_mas_corto_que_el_proceso(a):
    """El plazo tiene que abrazar el proceso que se mide, o lo resuelve el
    calendario y no el análisis.

    **Pagada en `2026-10-15-COL-G`, resuelta el 17/11/2026 como NO OCURRIÓ.** El
    hecho era un paro nacional convocado por la CUT o Fecode dentro de una
    ventana de 21 días. **La central lo convocó para siete días después del
    cierre.** Y lo peor: el fundamento **ya advertía** que la fecha más probable
    caía fuera del plazo. No se leyó mal a los actores — se los leyó bien y se
    fijó un plazo más corto que el proceso. Un paro nacional se convoca con
    semanas de anticipación; la ventana cerraba antes de que el calendario
    sindical pudiera expresarse.

    El mismo defecto en `2026-11-10-HTI-G`: el analista señaló que el nodo
    institucional más cargado del trimestre —la lista provisional de
    candidaturas— caía **28 días después del nacimiento** y el plazo máximo era
    21, y recomendó una alerta sucesora que lo abrazara.

    **Dos maneras de detectarlo, las dos mecánicas.** Una: el propio expediente
    nombra una fecha posterior al vencimiento. Otra: el calendario institucional
    tiene un nodo de ese Estado poco después de vencer.
    """
    j = a.get("juicio") or {}
    vence = j.get("vence")
    if not vence:
        return None
    try:
        vence = date.fromisoformat(vence)
    except ValueError:
        return None
    texto = " ".join(str(j.get(k) or "") for k in
                     ("hecho_anunciado", "fundamento")) + " " +         str(a.get("criterio_de_resolucion") or "")
    AVISA = ("fuera del plazo", "fuera de la ventana", "despues del cierre",
             "mas alla del plazo", "posterior al vencimiento", "excede el plazo",
             "fuera del periodo", "despues de que venza")
    dicho = [x for x in AVISA if x in _plano(texto)]
    # La referencia es el dia en que la alerta nacio: es el momento desde el
    # que habla todo el expediente. Usar `vence` seria peor que no tener
    # ninguna, porque empujaria cada fecha sin año al año siguiente.
    nacio = a.get("nace")
    nacio = date.fromisoformat(nacio) if nacio else None
    posteriores = sorted(f for f in _fechas_citadas(texto, vence.year, cerca_de=nacio)
                         if vence < f <= vence.replace(year=vence.year + 1))
    avisos = []
    if dicho:
        avisos.append("**el propio expediente lo dice con todas las letras** "
                      "(«{}»): un analista ya advirtió que el hecho cae fuera "
                      "del plazo, y el plazo se fijó igual".format(dicho[0]))
    if posteriores:
        avisos.append("el expediente nombra {} fecha(s) POSTERIORES al "
                      "vencimiento ({}): {}".format(
                          len(posteriores), vence,
                          ", ".join(str(f) for f in posteriores[:4])))
    # el calendario institucional, que desde el 17/11 ya tiene fechas cargadas
    try:
        cal = json.loads((RAIZ / "calendario.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cal = []
    cerca = [e for e in cal if e.get("iso3") == a.get("iso3")
             and e.get("fecha") and vence < date.fromisoformat(e["fecha"])
             <= vence + __import__("datetime").timedelta(days=45)]
    if cerca:
        avisos.append("el calendario institucional trae {} nodo(s) de este "
                      "Estado dentro de los 45 días POSTERIORES al vencimiento: "
                      "{}".format(len(cerca),
                                  "; ".join(f'{e["fecha"]} {e["titulo"][:60]}'
                                            for e in cerca[:3])))
    if not avisos:
        return None
    return ("**El plazo puede ser más corto que el proceso que se mide.** "
            + " Y ".join(avisos) + ". Si el hecho depende de un proceso con su "
            "propio tiempo de maduración, el plazo tiene que abrazarlo: si no, "
            "el juicio se resuelve por el calendario y no por el análisis. Es lo "
            "que pasó con la alerta de Colombia del 15/10/2026, cuyo fundamento "
            "ya advertía que la fecha caería fuera del plazo.")


CONTROLES = [
    ("actor sin gaceta", c1_actor_sin_gaceta),
    ("sin dirección exacta", c6_sin_direccion_exacta),
    ("sin ventana", c2_sin_ventana),
    ("no puede fallar", c3_no_puede_fallar),
    ("sobre la propia serie", c4_sobre_la_propia_serie),
    ("plazo más corto que el proceso", c7_plazo_mas_corto_que_el_proceso),
]


def revisar(ident, con_red=False):
    f = ALERTAS / f"{ident}.json"
    a = json.loads(f.read_text(encoding="utf-8"))
    a["_ident"] = ident
    hallazgos = []
    for nombre, control in CONTROLES:
        try:
            r = control(a)
        except Exception as e:  # noqa: BLE001
            r = f"el control no pudo correr ({type(e).__name__})"
        if r:
            hallazgos.append({"control": nombre, "que_dice": r})
    r = c5_fuente_ciega(a, con_red)
    if r:
        hallazgos.append({"control": "fuente ciega", "que_dice": r})
    return hallazgos


def main():
    con_red = "--con-red" in sys.argv
    pedidos = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not pedidos:
        pedidos = [f.stem for f in ALERTAS.glob("????-??-??-???-?.json")
                   if json.loads(f.read_text(encoding="utf-8")).get("estado")
                   in ("borrador", "curada")]
    if not pedidos:
        print("Control de criterio: no hay borradores que revisar.")
        return 0

    todo, con_hallazgo = {}, 0
    for ident in sorted(pedidos):
        h = revisar(ident, con_red)
        todo[ident] = h
        if h:
            con_hallazgo += 1
        print(f"  {ident}: {'LIMPIO' if not h else str(len(h)) + ' hallazgo(s)'}")
        for x in h:
            print(f"     · {x['control']}: {x['que_dice'][:150]}")

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps({
        "medido": date.today().isoformat(),
        "con_red": con_red,
        "_nota": ("Controles mecánicos del criterio de resolución, corridos ANTES "
                  "del panel. No juzgan el hecho: dicen si el criterio tiene uno "
                  "de los defectos que la casa ya pagó el 17/11/2026, cuando dos "
                  "alertas murieron en el disenso y ninguna por el juicio."),
        "revisadas": todo,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Control de criterio: {len(pedidos)} revisada(s) · {con_hallazgo} con hallazgos")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
