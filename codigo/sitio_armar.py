"""Arma la pagina rediseñada con los datos vivos de la casa.

**ESCRIBE FUERA DE LO QUE SE PUBLICA, Y NO ES UN DETALLE.** El flujo horario
copia `tablero/` entero a lo que sirve GitHub Pages. Esta pagina sale en
`sitio-nuevo/sitio.html`, que ninguna corrida copia: queda para mirar, y pasa a
publicarse el dia que la direccion lo ordene y alguien la mueva a `tablero/`.
Mientras tanto, correr este programa no cambia una sola linea de lo que el
publico ve.

De donde sale cada cosa, que es todo el porte:

  LOS DATOS VIVOS los da `sitio_datos.py`, de `tablero.py`, `prospectiva.py`,
  `zonas.py` y los expedientes de alerta. Diecisiete claves que cambian solas.

  LAS PIEZAS DE DISEÑO salen de `sitio-nuevo/piezas.json` -mapa, banderas, los
  tres logos, las preguntas frecuentes y la ficha de la fuente de corredores-.
  Siete claves que entrego el frente de diseño y que este programa NO toca ni
  recalcula.

  EL METODO ERA LA OCTAVA Y DEJO DE SERLO el 29/12/2026. Era un bloque de HTML
  congelado, y adentro viajaban cifras que `metodo.py` recalcula en cada
  corrida: medido ese dia, la copia y la pagina viva coincidian en el 94,9 % y
  diferian en la fecha de generacion. Ahora `sitio_datos.py` se la pide a
  `metodo.py`, que es de donde sale tambien `metodo.html`.

El prototipo hacia otra cosa: leia las paginas YA ARMADAS para sacar de ahi los
textos. Eso en produccion haria que la pagina dependiera de su propia salida
anterior, y un error de maquetado se copiaria a si mismo sin que nadie pueda
decir de donde salio un numero.

Uso:  python sitio_armar.py
"""
import json
import re
import sys
from pathlib import Path

import sitio_datos

RAIZ = Path(__file__).resolve().parent
S = RAIZ / "sitio-nuevo"
SALIDA = S / "sitio.html"

# El orden importa: el motor primero, la geometria despues, y recien ahi la
# aplicacion, que cuenta con las dos cosas ya cargadas.
GUION = ("app.js", "vistas.js", "escena3d.js", "puntos.js", "vivo.js", "eco.js")


def _leer(nombre):
    f = S / nombre
    if not f.exists():
        sys.exit(f"Falta {f.relative_to(RAIZ)}. Las piezas de diseño se traen "
                 f"antes de armar: sin ellas la pagina saldria muda y no se "
                 f"inventan.")
    return f.read_text(encoding="utf-8")


PIEZAS_SUELTAS = RAIZ / "tablero" / "piezas"
EXTENSION = {"image/svg+xml": "svg", "image/png": "png",
             "image/jpeg": "jpg", "image/webp": "webp"}


def _piezas_a_archivos(datos):
    """**LAS IMAGENES TAMPOCO VIAJAN DENTRO DE LA PAGINA.**

    Las 33 banderas y los dos logos venian como `data:` en el bloque de datos:
    236 KB en el HTML, 146 de ellos comprimidos, en cada visita y sin que el
    navegador pudiera guardarlos. Medido el 30/12/2026.

    Acá se escriben en `tablero/piezas/` y el `data:` se reemplaza por la ruta.
    **El programa de la pagina no cambia ni una linea**: donde decia
    `<img src=${S.banderas[iso]}>` ahora hay una ruta en vez de un `data:`.

    El mapa NO entra: es geometria, no una imagen, y es dato de la medicion.
    """
    import base64, hashlib
    PIEZAS_SUELTAS.mkdir(parents=True, exist_ok=True)
    cuenta = [0, 0]

    def _una(valor, pista):
        if not isinstance(valor, str) or not valor.startswith("data:"):
            return valor
        cabeza, _, carga = valor.partition("base64,")
        if not carga:
            return valor
        tipo = cabeza[5:].split(";")[0]
        if tipo not in EXTENSION:
            return valor
        crudo = base64.b64decode(carga)
        # El nombre lleva la huella del contenido: dos piezas iguales comparten
        # archivo, y una que cambie estrena nombre en vez de quedar servida de
        # un cache viejo.
        huella = hashlib.sha256(crudo).hexdigest()[:10]
        nombre = f"{pista}-{huella}.{EXTENSION[tipo]}"
        destino = PIEZAS_SUELTAS / nombre
        if not destino.is_file():
            destino.write_bytes(crudo)
        cuenta[0] += 1
        cuenta[1] += len(valor)
        return f"piezas/{nombre}"

    for clave in ("fusk_color", "fusk_blanco", "marca"):
        if clave in datos:
            datos[clave] = _una(datos[clave], clave.replace("_", "-"))
    if isinstance(datos.get("banderas"), dict):
        datos["banderas"] = {k: _una(v, f"bandera-{k.lower()}")
                             for k, v in datos["banderas"].items()}
    if cuenta[0]:
        print(f"  piezas: {cuenta[0]} imagenes a archivos propios · "
              f"{cuenta[1] / 1024:.0f} KB menos en el HTML")
    return datos


TIPOGRAFIA = RAIZ / "tablero" / "tipografia"


def _tipografia_a_archivos(css):
    """**INTER DEJA DE VIAJAR DENTRO DE CADA PAGINA.**

    Hasta el 30/12/2026 los dos woff2 de Inter venian en base64 dentro de
    `fuentes.css` y de ahi al <style> de la portada: 282 KB de los 1.272 que
    pesaba la pagina, el 22 %, en el unico archivo que el navegador NO puede
    guardar aparte. Y base64 de un woff2 ya comprimido no se comprime: esos
    282 KB viajaban enteros en cada visita.

    Acá se decodifican a `tablero/tipografia/` y la regla pasa a nombrarlos
    por ruta relativa. El navegador los pide una vez y los guarda. Se publican
    solos: `publicar.yml` hace `cp -r tablero/. sitio/` y despues `git add -A`.

    NO se toca `sitio-nuevo/fuentes.css`, que es del frente de diseño. La
    conversion la hace el motor al armar, cada vez.
    """
    import base64
    TIPOGRAFIA.mkdir(parents=True, exist_ok=True)
    hallados = []

    def _guardar(m):
        crudo = base64.b64decode(m.group(2))
        nombre = f"inter-{len(hallados) + 1}.woff2"
        (TIPOGRAFIA / nombre).write_bytes(crudo)
        hallados.append((nombre, len(crudo)))
        return f"url(tipografia/{nombre})"

    css = re.sub(r"url\(data:(font|application)/[^;]+;base64,([^)]+)\)", _guardar, css)
    if not hallados:
        sys.exit("No se hallo ni un woff2 embebido en fuentes.css. Inter tiene "
                 "que estar: el manual de identidad manda.")
    for nombre, peso in hallados:
        print(f"  tipografia: {nombre} · {peso / 1024:.0f} KB, fuera del HTML")
    return css


def armar():
    datos = sitio_datos.armar()
    piezas = json.loads(_leer("piezas.json"))
    repetidas = set(datos) & set(piezas)
    if repetidas:
        # Si una clave viniera de los dos lados no se sabria cual manda, y el
        # dia que difieran la pagina mostraria una cifra sin dueño.
        sys.exit(f"Estas claves vienen de los datos vivos Y de las piezas de "
                 f"diseño, y no puede ser: {sorted(repetidas)}")
    datos.update(piezas)
    datos = _piezas_a_archivos(datos)

    h = _leer("plantilla.html")
    h = h.replace("/*FUENTES*/", _tipografia_a_archivos(_leer("fuentes.css")))
    # `sin-medicion.css` va ultimo a proposito: pinta por encima de lo demas.
    h = h.replace("/*ESTILO*/", _leer("estilo.css") + _leer("vivo.css")
                  + _leer("sin-medicion.css"))
    js = [_leer("motor.js"), "const GEO3=" + _leer("geo.json") + ";"]
    js += [_leer(n) for n in GUION]
    h = h.replace("/*APP*/", "\n".join(js))
    # `</` dentro del JSON cerraria el <script> antes de tiempo.
    h = h.replace("/*DATOS*/", json.dumps(datos, ensure_ascii=False,
                                          separators=(",", ":")).replace("</", "<\\/"))
    # La huella del PNG viaja en la direccion: ver el comentario de la cabeza.
    import tablero as _t
    h = h.replace("@@tarjeta@@", _t.direccion_de_la_tarjeta())
    if "@@" in h:
        sys.exit("Quedo un hueco sin rellenar en la plantilla: " 
                 + h[h.index("@@"):h.index("@@") + 40])
    SALIDA.write_text(h, encoding="utf-8")

    # El control de color de la casa: nada fuera del manual de identidad.
    sys.path.insert(0, str(S))
    from paleta_manual import solo_manual
    SALIDA.write_text(solo_manual(SALIDA.read_text(encoding="utf-8")), encoding="utf-8")

    # **LA TIPOGRAFIA NO SE SALTEA, SE COMPRUEBA.** El frente de diseño llamaba
    # aca a `con_inter`, que mete Inter leyendo los woff2 de una carpeta de
    # OneDrive que en esta maquina no existe. Pero Inter YA viene embebida en
    # `fuentes.css`, que se extrajo de las muestras y pesa sus buenos 375 KB de
    # tipografia en base64: meterla otra vez solo duplicaria el peso. Lo que no
    # se puede es dar por sentado que esta. Si faltara, la pagina saldria con la
    # tipografia del navegador y eso el manual no lo permite, asi que se detiene.
    pagina = SALIDA.read_text(encoding="utf-8")
    if "@font-face" not in pagina or "Inter" not in pagina:
        sys.exit("La pagina quedo sin Inter. El manual de identidad manda y no "
                 "se publica con la tipografia del navegador.")
    # **DESDE QUE LA TIPOGRAFIA VIVE AFUERA, MIRAR EL HTML YA NO PRUEBA NADA.**
    # La regla @font-face sigue ahi aunque el archivo que nombra no exista, y
    # la pagina saldria con la tipografia del navegador sin que nadie lo note.
    # Asi que se comprueba cada archivo nombrado: que este y que pese.
    nombrados = re.findall(r"url\((tipografia/[^)]+)\)", pagina)
    if not nombrados:
        sys.exit("La pagina no nombra ni un archivo de tipografia.")
    for ruta in nombrados:
        # Contra `TIPOGRAFIA`, no contra la carpeta de `SALIDA`: `SALIDA` es el
        # intermedio en `sitio-nuevo/`, y la pagina que se publica vive en
        # `tablero/`. Medido el 30/12/2026, cuando este control freno la corrida
        # diciendo que faltaba un archivo que estaba.
        archivo = TIPOGRAFIA / ruta.split("/")[-1]
        if not archivo.is_file() or archivo.stat().st_size < 10_000:
            sys.exit(f"Falta o esta vacio {ruta}, que la pagina nombra. No se "
                     "publica con la tipografia del navegador.")
    # **Y LO MISMO CON LAS IMAGENES.** Desde que las banderas y los logos son
    # rutas y no `data:`, una que falte deja un hueco en la pagina sin que nada
    # falle: el armador termina en verde y el control de marcas no mira
    # imagenes. Se comprueban todas, una por una.
    cuadros = set(re.findall(r'"(piezas/[^"]+)"', pagina))
    faltan = [r for r in sorted(cuadros)
              if not (SALIDA.parent.parent / "tablero" / r).is_file()]
    if faltan:
        sys.exit(f"La pagina nombra {len(faltan)} imagen(es) que no estan: "
                 + ", ".join(faltan[:4]))
    print(f"  comprobadas: {len(nombrados)} tipografias y {len(cuadros)} "
          "imagenes, todas en su sitio")

    kb = SALIDA.stat().st_size // 1024
    print(f"{SALIDA.relative_to(RAIZ)}  {kb} KB")
    print(f"  datos vivos al {datos['ultimo']} · {len(datos['alertas'])} alertas · "
          f"{len(datos['padron'])} Estados")
    if datos.get("sin_medicion"):
        n = len(datos["sin_medicion"])
        print(f"  vacios declarados: {n} Estados con algun eje sin medicion")
    # **LA PORTADA QUE VIAJA AL SITIO.** Hasta el 29/12/2026 esta pagina se
    # armaba y no la copiaba nadie: quedaba para mirar. La direccion ordeno
    # publicarla ese dia, una vez resueltos los dos puntos que tenia -la
    # portada abriendo con un cero pelado y el marcador leyendose al reves- y
    # las 117 marcas de Markdown crudas que aparecieron al revisarla.
    #
    # Se escribe DENTRO de `tablero/`, que es lo unico que `publicar.yml`
    # copia al deposito del sitio. Por eso este paso va DESPUES de
    # `tablero.py` en los dos flujos que publican -la diaria y la horaria-:
    # `tablero.py` reescribe `index.html` con la portada vieja, y si corriera
    # al reves la pagina nueva duraria lo que tarda el paso siguiente.
    #
    # **LOS DOS FLUJOS, NO UNO.** La horaria tambien rearma y empuja el sitio,
    # seis veces al dia. Poner esto solo en la diaria haria que la portada
    # alternara entre la nueva y la vieja cada cuatro horas, y nadie lo veria
    # venir: las dos corridas terminan en verde.
    #
    # La portada vieja sigue existiendo en `tablero.py` y volver atras es
    # sacar este bloque. No se borra nada.
    portada = RAIZ / "tablero" / "index.html"
    if portada.parent.is_dir():
        portada.write_text(SALIDA.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"  publicada como {portada.relative_to(RAIZ).as_posix()}")
    else:
        # No se inventa la carpeta: si no esta, es que `tablero.py` no corrio,
        # y copiar a un arbol a medio armar esconderia ese problema.
        print("  SIN PUBLICAR: no existe tablero/. Falta correr tablero.py antes.")
    return SALIDA


if __name__ == "__main__":
    armar()
